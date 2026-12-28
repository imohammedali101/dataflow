package main

import (
	"context"
	"database/sql"
	_ "embed"
	"encoding/json"
	"errors"
	"fmt"
	"hash/crc32"
	"log"
	"maps"
	"slices"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	_ "modernc.org/sqlite"
)

//go:embed schema.sql
var schema string

// openDB opens the one database file. Every commit is flushed to disk before it counts.
func openDB(path string, conns int) (*sql.DB, error) {
	db, err := sql.Open("sqlite", "file:"+path+"?_pragma=busy_timeout(30000)&_pragma=journal_mode(WAL)&_pragma=synchronous(FULL)&_pragma=foreign_keys(0)&_pragma=cache_size(-4000)&_pragma=mmap_size(4294967296)&_txlock=immediate")
	if err != nil {
		return nil, err
	}
	db.SetMaxOpenConns(conns)
	db.SetMaxIdleConns(conns)
	return db, db.Ping()
}

type Doc struct {
	ID, N, Collection   int
	Version             int64
	Handle, Title, Lang string
	Restricted          bool
	seg                 *Segment // where this version's passages are in memory
	from, to            uint32
	vec                 bool     // vectors have arrived
	mid                 []int8   // middle of its passages, to find similar documents
	low, series         string   // the title in small letters; the title without its numbers
	Kind, Folder        string   // docx, pdf ...; its folder inside the one that the owner added
	Added               int64    // when this content came
	sigs                []string // for every table: a sum over its columns, to find tables with the same ones
}
type grant struct {
	doc     bool
	oid     int
	op      string
	allow   bool
	expires int64
}

// Snap is one consistent picture of rights, documents and index. A request uses one Snap from start to end.
type Snap struct {
	rev, seq int64
	locked   string
	docs     map[int]*Doc // active, not deleted
	users    map[[32]byte]*User
	groups   map[int][]member
	grants   map[subject][]grant
	segs     []*Segment
	todo     map[int]*Doc // new versions whose passages are not in memory yet; until they are, the version before stays
	scopes   sync.Map
	glossary [][2]string // the owner's own pairs of words, Bangla and English
}
type member struct {
	grp     int
	expires int64
}
type subject struct {
	group bool
	id    int
}
type Store struct {
	db    *sql.DB
	cur   atomic.Pointer[Snap]
	mu    sync.Mutex
	clock atomic.Int64
	probe *sql.Stmt
	model int
	ready atomic.Bool

	dir     string // where finished blocks of the index are kept; empty: nowhere
	lazy    bool   // passages of new documents are brought in beside the answers, not before them
	writes  bool   // only the running service writes and removes them
	program uint64
	least   uint32 // passages: smaller blocks are made again quickly
}

// now never runs backwards, also across restarts, so turning the clock back cannot revive an expired right.
func (s *Store) now() int64 {
	t := time.Now().UnixMilli()
	for {
		o := s.clock.Load()
		if t <= o {
			return o
		}
		if s.clock.CompareAndSwap(o, t) {
			return t
		}
	}
}

func newStore(db *sql.DB, model int) (*Store, error) {
	if _, err := ensureSchema(db); err != nil {
		return nil, err
	}
	s := &Store{db: db, model: model, least: 2048} // the size from which compact leaves a block alone until there are eight of them; a larger limit would keep up to eight blocks in memory
	var c int64
	if err := db.QueryRow(`SELECT clock FROM state`).Scan(&c); err != nil {
		return nil, err
	}
	s.clock.Store(c)
	var err error
	if s.probe, err = db.Prepare(`SELECT rev,(SELECT COALESCE(MAX(seq),0) FROM changes) FROM state`); err != nil {
		return nil, err
	}
	s.cur.Store(&Snap{rev: -1, seq: -1, docs: map[int]*Doc{}})
	return s, nil
}

// snap returns a picture that is at least as new as the moment of the call. If the database cannot answer, nobody gets anything.
func (s *Store) snap(ctx context.Context) (*Snap, error) {
	var rev, seq int64
	if err := s.probe.QueryRowContext(ctx).Scan(&rev, &seq); err != nil {
		return nil, err
	}
	if c := s.cur.Load(); c.rev == rev && c.seq == seq {
		return c, nil
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	if c := s.cur.Load(); c.rev >= rev && c.seq >= seq {
		return c, nil
	}
	old := s.cur.Load()
	n, err := s.load(context.WithoutCancel(ctx), old)
	if err != nil {
		return nil, err
	}
	s.cur.Store(n)
	s.retire(old.segs, n.segs)
	return n, nil
}

func (s *Store) load(ctx context.Context, old *Snap) (*Snap, error) {
	tx, err := s.db.BeginTx(ctx, &sql.TxOptions{ReadOnly: true})
	if err != nil {
		return nil, err
	}
	defer tx.Rollback()
	n := &Snap{docs: maps.Clone(old.docs), segs: old.segs, todo: old.todo}
	var lk sql.NullString
	if err := tx.QueryRow(`SELECT rev,(SELECT COALESCE(MAX(seq),0) FROM changes),locked FROM state`).Scan(&n.rev, &n.seq, &lk); err != nil {
		return nil, err
	}
	n.locked = lk.String
	if n.rev != old.rev {
		if err := n.loadRights(tx); err != nil {
			return nil, err
		}
	} else {
		n.users, n.groups, n.grants, n.glossary = old.users, old.groups, old.grants, old.glossary
	}
	if n.seq != old.seq {
		if n.todo = maps.Clone(old.todo); n.todo == nil {
			n.todo = map[int]*Doc{}
		}
		where, args := ``, []any{}
		if old.seq >= 0 {
			where, args = ` WHERE d.id IN(SELECT doc FROM changes WHERE seq>? AND seq<=?)`, []any{old.seq, n.seq}
			rows, err := tx.Query(`SELECT DISTINCT doc FROM changes WHERE seq>? AND seq<=?`, args...)
			if err != nil {
				return nil, err
			}
			for rows.Next() {
				var id int
				if err := rows.Scan(&id); err != nil {
					return nil, err
				}
				delete(n.docs, id) // put back below if it is still active
				delete(n.todo, id)
			}
			if err := rows.Close(); err != nil {
				return nil, err
			}
		}
		rows, err := tx.Query(`SELECT d.id,d.handle,d.title,d.collection,d.restricted,v.id,`+shownN+`,COALESCE(v.lang,''),COALESCE(d.vec_ready=v.id,0),COALESCE(v.meta->>'format',''),`+cameAt+`,d.doc_key,COALESCE((SELECT root FROM imports WHERE collection=d.collection AND path=d.doc_key),'') FROM docs d JOIN versions v ON v.id=d.active_version AND v.state='active' AND NOT EXISTS(SELECT 1 FROM sections x WHERE (x.doc=d.id OR x.doc IN(SELECT doc FROM sections WHERE child=d.id)) AND x.seq IS NULL) AND NOT EXISTS(SELECT 1 FROM sections x JOIN docs p ON p.id=x.doc WHERE x.child=d.id AND p.deleted)`+where+map[bool]string{true: " WHERE", false: " AND"}[where == ""]+` NOT d.deleted ORDER BY d.id`, args...)
		if err != nil {
			return nil, err
		}
		var fresh []*Doc
		for rows.Next() {
			d := &Doc{}
			var key, root string
			if err := rows.Scan(&d.ID, &d.Handle, &d.Title, &d.Collection, &d.Restricted, &d.Version, &d.N, &d.Lang, &d.vec, &d.Kind, &d.Added, &key, &root); err != nil {
				return nil, err
			}
			d.Folder, d.low, d.series = folderOf(key, root), strings.ToLower(d.Title), seriesOf(d.Title)
			if o := old.docs[d.ID]; o != nil && o.Version == d.Version && o.vec == d.vec && o.Title == d.Title {
				d.seg, d.from, d.to, d.mid, d.sigs = o.seg, o.from, o.to, o.mid, o.sigs // only rights changed
			} else {
				fresh = append(fresh, d)
			}
			n.docs[d.ID] = d
		}
		if err := errors.Join(rows.Err(), rows.Close()); err != nil {
			return nil, err
		}
		if err := tables(tx, fresh); err != nil {
			return nil, err
		}
		if old.seq < 0 {
			n.segs, fresh = s.adopt(fresh)
		}
		if s.lazy && old.seq >= 0 { // rights count from this moment; the text follows
			for _, d := range fresh {
				n.todo[d.ID] = d
				delete(n.docs, d.ID)
				if o := old.docs[d.ID]; o != nil {
					state := "active"
					if o.Version != d.Version {
						if err := tx.QueryRow(`SELECT state FROM versions WHERE id=?`, o.Version).Scan(&state); err != nil {
							return nil, err
						}
					}
					if state == "active" || state == "superseded" { // never one that has been closed
						k := *o
						k.Restricted, k.Collection = d.Restricted, d.Collection
						n.docs[d.ID] = &k
					}
				}
			}
			n.segs = tidy(slices.Clone(n.segs), n.docs)
			return n, nil
		}
		segs, err := s.buildSegments(ctx, tx, fresh)
		if err != nil {
			return nil, fmt.Errorf("index: %w", err)
		}
		n.segs = tidy(append(append([]*Segment{}, n.segs...), segs...), n.docs)
	}
	return n, nil
}

// shownN is the number of a version v as people see it. Versions that were closed, because they held a section that is now isolated, are not counted, otherwise
// the number would tell that there was something. A file that was only read once more keeps its number.
const shownN = `CASE WHEN v.n=1 THEN 1 ELSE (SELECT COUNT(*) FROM versions x WHERE x.doc=v.doc AND x.n<=v.n AND x.state IN('active','superseded') AND x.sha IS NOT (SELECT y.sha FROM versions y WHERE y.doc=x.doc AND y.n<x.n AND y.state IN('active','superseded') ORDER BY y.n DESC LIMIT 1)) END`

// cameAt is the moment at which the content of v came. Reading a file once more, or cutting a section out of it, is no change of the file.
const cameAt = `CASE WHEN v.n=1 THEN v.created ELSE (SELECT MIN(x.created) FROM versions x WHERE x.doc=v.doc AND x.n<=v.n AND x.sha=v.sha AND x.n>COALESCE((SELECT MAX(y.n) FROM versions y WHERE y.doc=v.doc AND y.n<v.n AND y.sha<>v.sha AND y.state IN('active','superseded')),0)) END`

// tables notes which columns the tables of new documents have.
func tables(tx *sql.Tx, D []*Doc) error {
	at, vers := map[int64]*Doc{}, make([]int64, len(D))
	for i, d := range D {
		at[d.Version], vers[i], d.sigs = d, d.Version, nil
	}
	if len(D) == 0 {
		return nil
	}
	q, _ := json.Marshal(vers)
	rows, err := tx.Query(`SELECT t.version,t.sig FROM json_each(?) j CROSS JOIN tabs t ON t.version=j.value ORDER BY t.version,t.t`, string(q))
	if err != nil {
		return err
	}
	kept := map[string]string{} // hundreds of files with the same columns need the sum only once
	for rows.Next() {
		var v int64
		var b sql.RawBytes
		if err := rows.Scan(&v, &b); err != nil {
			return err
		}
		s, ok := kept[string(b)]
		if !ok {
			s = string(b)
			kept[s] = s
		}
		at[v].sigs = append(at[v].sigs, s)
	}
	return errors.Join(rows.Err(), rows.Close())
}

// bring takes the passages of new documents into memory. Answers go on meanwhile.
func (s *Store) bring(ctx context.Context) error {
	c := s.cur.Load()
	if len(c.todo) == 0 {
		return nil
	}
	var D []*Doc
	want := map[int]*Doc{}
	for id, d := range c.todo {
		if len(D) == 500 {
			break
		}
		k := *d
		D, want[id] = append(D, &k), d
	}
	slices.SortFunc(D, func(a, b *Doc) int { return a.ID - b.ID })
	tx, err := s.db.BeginTx(ctx, &sql.TxOptions{ReadOnly: true})
	if err != nil {
		return err
	}
	defer tx.Rollback()
	segs, err := s.buildSegments(ctx, tx, D)
	if err != nil {
		return err
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	c = s.cur.Load()
	docs, todo := maps.Clone(c.docs), maps.Clone(c.todo)
	for _, d := range D {
		if t, w := todo[d.ID], want[d.ID]; t != nil && t.Version == w.Version && t.vec == w.vec && t.Title == w.Title { // nothing newer has come; its rights may have changed
			k := *t
			k.seg, k.from, k.to, k.mid, k.vec = d.seg, d.from, d.to, d.mid, d.vec
			docs[d.ID] = &k
			delete(todo, d.ID)
		}
	}
	x := c.with(docs, append(slices.Clone(c.segs), segs...))
	x.todo = todo
	s.cur.Store(x)
	s.retire(append(segs, c.segs...), x.segs)
	return nil
}

// with is the same picture with other passages in memory.
func (n *Snap) with(docs map[int]*Doc, segs []*Segment) *Snap {
	return &Snap{rev: n.rev, seq: n.seq, locked: n.locked, docs: docs, users: n.users, groups: n.groups, grants: n.grants, glossary: n.glossary, todo: n.todo, segs: tidy(segs, docs)}
}

// ownWords gives the other-language side of every pair whose one side stands in the question.
func (n *Snap) ownWords(q string) (out []string) {
	l := " " + strings.ToLower(q) + " "
	for _, p := range n.glossary {
		for i := range p {
			if strings.Contains(l, p[i]) && !strings.Contains(l, p[1-i]) {
				out = append(out, p[1-i])
			}
		}
	}
	return
}

func (n *Snap) loadRights(tx *sql.Tx) error {
	g, err := tx.Query(`SELECT a,b FROM glossary ORDER BY a,b`)
	if err != nil {
		return err
	}
	for g.Next() {
		var p [2]string
		if err := g.Scan(&p[0], &p[1]); err != nil {
			return err
		}
		n.glossary = append(n.glossary, p)
	}
	if err := errors.Join(g.Err(), g.Close()); err != nil {
		return err
	}
	n.users, n.groups, n.grants = map[[32]byte]*User{}, map[int][]member{}, map[subject][]grant{}
	rows, err := tx.Query(`SELECT id,name,token_hash,is_admin,COALESCE(token_expires,0) FROM users WHERE NOT disabled AND token_hash IS NOT NULL`)
	if err != nil {
		return err
	}
	for rows.Next() {
		u := &User{}
		var h []byte
		if err := rows.Scan(&u.ID, &u.Name, &h, &u.Admin, &u.expires); err != nil {
			return err
		}
		if len(h) == 32 {
			u.hash = [32]byte(h)
			n.users[u.hash] = u
		}
	}
	if err := errors.Join(rows.Err(), rows.Close()); err != nil {
		return err
	}
	if rows, err = tx.Query(`SELECT usr,grp,COALESCE(expires,0) FROM members`); err != nil {
		return err
	}
	for rows.Next() {
		var u int
		var m member
		if err := rows.Scan(&u, &m.grp, &m.expires); err != nil {
			return err
		}
		n.groups[u] = append(n.groups[u], m)
	}
	if err := errors.Join(rows.Err(), rows.Close()); err != nil {
		return err
	}
	if rows, err = tx.Query(`SELECT stype='g',sid,otype='d',oid,op,effect,COALESCE(expires,0) FROM grants`); err != nil {
		return err
	}
	for rows.Next() {
		var s subject
		var g grant
		if err := rows.Scan(&s.group, &s.id, &g.doc, &g.oid, &g.op, &g.allow, &g.expires); err != nil {
			return err
		}
		n.grants[s] = append(n.grants[s], g)
	}
	return errors.Join(rows.Err(), rows.Close())
}

// follow keeps the picture fresh between requests, so that a request seldom has to wait for new documents.
func (s *Store) follow(ctx context.Context) {
	go func() {
		for ctx.Err() == nil {
			if err := s.bring(ctx); err != nil && ctx.Err() == nil {
				log.Println("index:", err)
				time.Sleep(time.Second)
			}
			time.Sleep(100 * time.Millisecond)
		}
	}()
	for n := 0; ; n++ {
		if _, err := s.snap(ctx); err != nil {
			log.Println("refresh:", err)
		} else {
			s.ready.Store(true)
		}
		if n%240 == 0 { // once a minute
			_, _ = s.db.ExecContext(ctx, `UPDATE state SET clock=MAX(clock,?)`, s.now())
			_, _ = s.db.ExecContext(ctx, `DELETE FROM changes WHERE seq<(SELECT MAX(seq) FROM changes)-200000`)
		}
		select {
		case <-ctx.Done():
			return
		case <-time.After(250 * time.Millisecond):
		}
	}
}

// ensureSchema creates what is missing. It writes only when the schema has changed, because writing would have to wait for a running import.
func ensureSchema(db *sql.DB) (int, error) {
	k, have := int(crc32.ChecksumIEEE([]byte(schema))&0x7fffffff), 0
	if err := db.QueryRow(`PRAGMA user_version`).Scan(&have); err != nil || have == k {
		return have, err
	}
	var old bool
	if err := db.QueryRow(`SELECT COUNT(*)>0 AND SUM(name='why')=0 FROM pragma_table_info('docs')`).Scan(&old); err != nil {
		return 0, err
	}
	if old { // a copy that was made before this column existed
		if _, err := db.Exec(`ALTER TABLE docs ADD COLUMN why TEXT`); err != nil {
			return 0, err
		}
	}
	if _, err := db.Exec(schema); err != nil {
		return 0, err
	}
	_, err := db.Exec(fmt.Sprintf(`PRAGMA user_version=%d`, k))
	return k, err
}
