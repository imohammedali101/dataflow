package main

import (
	"context"
	"encoding/json"
	"errors"
	"log"
	"slices"
)

// The second lock. The first one works in memory: it cuts out what a person may read, and everything is made from that. This one knows nothing
// about it. Just before an answer leaves, it asks the database, with rules written down a second time in another language, whether this person
// may really read each document and each citation in it. If the two disagree, one of them has a mistake: nothing is sent, and all answers stop.

// shows is what every answer must be able to say about itself: which documents it names, and which citations it was made from.
type shows interface {
	shown() (docs, ids []string)
}

func (o SearchOut) shown() (docs, ids []string) {
	for _, e := range o.Results {
		d, i := e.shown()
		docs, ids = append(docs, d...), append(ids, i...)
	}
	return
}
func (e Evidence) shown() (docs, ids []string) {
	docs = append(docs, e.Document)
	for _, x := range e.AlsoIn {
		docs = append(docs, x.Document)
	}
	for _, x := range e.Links {
		docs = append(docs, x.Document)
	}
	return docs, []string{e.ID}
}
func (o FetchOut) shown() ([]string, []string) {
	d, i := o.Evidence.shown()
	if o.Newer != nil && o.Newer.ID != "" {
		i = append(i, o.Newer.ID)
	}
	if o.Newer != nil && o.Newer.Doc != "" {
		d = append(d, o.Newer.Doc)
	}
	return d, i
}
func (o QuoteOut) shown() ([]string, []string) { return o.docs, o.from }

// others are the documents in an answer that the person did not name in the question. They must be findable as well, not only readable.
func (o FetchOut) others() []string {
	if o.Newer != nil && o.Newer.Doc != "" {
		return []string{o.Newer.Doc}
	}
	return nil
}
func (o QuoteOut) others() []string { return o.docs }
func (o CheckOut) others() []string { return o.near }
func (o RelOut) others() (docs []string) {
	for _, x := range o.Related {
		docs = append(docs, x.Document)
	}
	return
}
func (o TableOut) others() (docs []string) {
	for _, x := range slices.Concat(o.used, o.named) {
		if x != o.of {
			docs = append(docs, x)
		}
	}
	return
}

func (o CheckOut) shown() ([]string, []string) { return o.docs, o.from }
func (o RelOut) shown() (docs, ids []string) {
	docs = append(docs, o.of)
	for _, x := range o.Related {
		docs = append(docs, x.Document)
	}
	return
}
func (o ListOut) shown() (docs, ids []string) {
	for _, x := range o.Documents {
		docs = append(docs, x.Document)
	}
	return
}
func (o TableOut) shown() (docs, ids []string) {
	docs = slices.Concat(o.used, o.named) // all that were counted, not only those that are named
	for _, x := range o.Groups {
		if x.Evidence != "" {
			ids = append(ids, x.Evidence)
		}
	}
	return docs, append(ids, o.Evidence...)
}

// An answer that depends only on some documents says so: then a change of any other document is no reason to begin anew.
func (o TableOut) needs() map[int]int64 { return o.looked }
func (s *Scope) holds(want map[int]int64) bool {
	for id, v := range want {
		if d := s.docs[id]; d == nil || d.Version != v {
			return false
		}
	}
	return true
}

const secondLock = `
WITH me AS (SELECT id FROM users WHERE id=?1 AND token_hash IS ?2 AND NOT disabled AND (COALESCE(token_expires,0)=0 OR token_expires>?3)),
r AS MATERIALIZED (SELECT otype,oid,op,effect FROM grants WHERE (COALESCE(expires,0)=0 OR expires>?3)
	AND (stype='u' AND sid IN(SELECT id FROM me) OR stype='g' AND sid IN(SELECT grp FROM members WHERE usr IN(SELECT id FROM me) AND (COALESCE(expires,0)=0 OR expires>?3)))),
want AS (SELECT d.id AS doc,j.value AS what FROM json_each(?4) j LEFT JOIN docs d ON d.handle=j.value
	UNION ALL SELECT v.doc,j.value FROM json_each(?5) j LEFT JOIN versions v ON v.id=j.value AND v.state IN('active','superseded'))
SELECT (SELECT rev FROM state),(SELECT COALESCE(MAX(seq),0) FROM changes),(SELECT COUNT(*) FROM want w,json_each(?6) o WHERE NOT EXISTS(
	SELECT 1 FROM docs d WHERE d.id=w.doc AND NOT d.deleted AND (SELECT locked FROM state) IS NULL
	AND NOT EXISTS(SELECT 1 FROM sections x WHERE x.doc=d.id AND x.seq IS NULL)
	AND NOT EXISTS(SELECT 1 FROM sections me JOIN sections x ON x.doc=me.doc AND x.seq IS NULL WHERE me.child=d.id)
	AND NOT EXISTS(SELECT 1 FROM sections x JOIN docs p ON p.id=x.doc WHERE x.child=d.id AND p.deleted)
	AND NOT EXISTS(SELECT 1 FROM r WHERE effect=0 AND op IN('*',o.value) AND (otype='d' AND oid=d.id OR otype='c' AND oid=d.collection))
	AND EXISTS(SELECT 1 FROM r WHERE effect=1 AND op IN('*',o.value) AND (otype='d' AND oid=d.id OR otype='c' AND oid=d.collection AND NOT d.restricted))))`

var errAgain = errors.New("rights changed at this moment") // the work is done anew

// leaves lets both locks look at everything in an answer.
func (a *App) leaves(ctx context.Context, u *User, ops []string, out shows) error {
	docs, ids := out.shown()
	if err := a.second(ctx, u, ops, docs, ids); err != nil {
		return err
	}
	if x, ok := out.(interface{ others() []string }); ok {
		return a.second(ctx, u, []string{"search", "excerpt"}, x.others(), nil)
	}
	return nil
}

// second is the second lock. nil: everything may leave. errAgain: something was taken away just now, and the first lock says so too.
func (a *App) second(ctx context.Context, u *User, ops, docs, ids []string) error {
	slices.Sort(docs)
	docs = slices.Compact(docs)
	slices.Sort(ids)
	ids = slices.Compact(ids)
	if len(docs)+len(ids) == 0 {
		return nil
	}
	vers := make([]int64, len(ids))
	for i, x := range ids {
		vers[i], _, _, _ = a.openID(x) // an id that cannot be opened is version 0, which does not exist
	}
	slices.Sort(vers)
	vers = slices.Compact(vers)
	jd, _ := json.Marshal(append([]string{}, docs...)) // an empty list, never null: null would count as a document that nobody may read
	jv, _ := json.Marshal(vers)
	jo, _ := json.Marshal(append([]string{}, ops...))
	for range 5 {
		now := a.st.now()
		var rev, seq int64
		var bad int
		if err := a.lock2.QueryRowContext(ctx, u.ID, u.hash[:], now, string(jd), string(jv), string(jo)).Scan(&rev, &seq, &bad); err != nil {
			return err
		}
		if bad == 0 {
			return nil
		}
		n, err := a.st.snap(ctx)
		if err != nil {
			return err
		}
		for _, op := range ops {
			sc, err := n.scope(u, op, now)
			if err != nil {
				return err
			}
			for _, h := range docs {
				if sc.byH[h] == nil {
					return errAgain
				}
			}
			for _, x := range ids {
				if _, _, _, _, _, err := a.locate(ctx, sc, x); err == errDenied {
					return errAgain
				} else if err != nil {
					return err
				}
			}
		}
		if n.rev != rev || n.seq != seq {
			continue // the two looked at different moments
		}
		log.Println("the two locks disagree: all answers stop")
		_, _ = a.st.db.ExecContext(context.WithoutCancel(ctx), `UPDATE state SET locked='the two locks disagree about who may read a document',rev=rev+1`)
		return errLocked
	}
	return errAgain
}

// compareLocks lets the second lock look at everything that the first one would let one person read.
func (a *App) compareLocks(ctx context.Context, u *User) error {
	for _, op := range []string{"search", "excerpt"} {
		n, err := a.st.snap(ctx)
		if err != nil {
			return err
		}
		sc, err := n.scope(u, op, a.st.now())
		if err != nil {
			return err
		}
		docs := make([]string, 0, len(sc.byH))
		for h := range sc.byH {
			docs = append(docs, h)
		}
		if err := a.second(ctx, u, []string{op}, docs, nil); err != nil && err != errAgain {
			return err
		}
	}
	return nil
}
