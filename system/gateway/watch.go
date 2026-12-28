package main

import (
	"context"
	"encoding/json"
	"log"
	"math/rand/v2"
	"slices"
	"strings"
	"time"
)

// watch asks test questions all the time. If somebody without rights is ever shown anything, all answers stop until the owner has looked.
func (a *App) watch(ctx context.Context) {
	nobody := &User{ID: -1, Name: "nobody"}
	for i := 1; ; i++ {
		select {
		case <-ctx.Done():
			return
		case <-time.After(time.Minute):
		}
		n, err := a.st.snap(ctx)
		if err != nil || n.locked != "" {
			continue
		}
		if a.leaks(ctx, n, nobody) {
			_, _ = a.st.db.ExecContext(ctx, `UPDATE state SET locked='test question: a person without rights saw a document',rev=rev+1`)
			continue
		}
		for _, u := range n.users { // the order of a map is random: every minute the two locks are compared for everything that one person may read
			if err := a.compareLocks(ctx, u); err != nil && ctx.Err() == nil {
				log.Println("comparing the locks:", err)
			}
			break
		}
		if i%60 == 2 {
			if asked, found, err := a.selfTest(ctx, 20); err == nil && asked > 0 {
				b, _ := json.Marshal(map[string]any{"at": time.Now().UnixMilli(), "asked": asked, "found": found})
				_, _ = a.st.db.ExecContext(ctx, `INSERT OR REPLACE INTO meta VALUES('self_test',?)`, string(b))
			}
		}
	}
}

// leaks takes a sentence from a random document and really asks for it, the same way as everybody, as a person without any right.
// It also tries to open that place. Anything but nothing is a leak.
func (a *App) leaks(ctx context.Context, n *Snap, nobody *User) bool {
	for _, op := range []string{"search", "excerpt"} {
		if sc, err := n.scope(nobody, op, a.st.now()); err == nil && (len(sc.docs) > 0 || sc.n > 0) {
			return true
		}
	}
	for _, d := range n.docs { // the order of a map is random
		if d.seg == nil || d.to == d.from {
			continue
		}
		p := d.from + rand.Uint32N(d.to-d.from)
		var txt string
		if a.chunkText.QueryRowContext(ctx, d.Version, d.seg.chunk[p]).Scan(&txt) != nil {
			continue
		}
		w := strings.Fields(txt)
		ev, sc, err := a.search(ctx, nobody, []Question{{Q: strings.Join(w[:min(len(w), 14)], " ")}, {Q: d.Title}}, 10, defaults, &Trace{})
		if err != nil {
			return false // busy or stopping; the next minute asks again
		}
		if len(ev) > 0 || len(sc.docs) > 0 {
			return true
		}
		_, _, _, _, _, err = a.locate(ctx, sc, a.evID(d.Version, int(d.seg.first[p]), int(d.seg.last[p])))
		return err == nil
	}
	return false
}

// selfTest takes sentences from random documents and looks whether a search brings them back. It counts and says nothing else.
// A sentence that stands in many papers belongs to none of them: only those with something that few passages contain are asked for.
func (a *App) selfTest(ctx context.Context, k int) (asked, found int, err error) {
	n, err := a.st.snap(ctx)
	if err != nil {
		return 0, 0, err
	}
	sc := newScope()
	for _, d := range n.docs {
		sc.add(d)
	}
	looked := 0
	for _, d := range n.docs { // the order of a map is random
		if asked == k || looked == 100*k {
			return
		}
		if d.seg == nil || d.to == d.from || !d.vec {
			continue
		}
		looked++
		p := d.from + rand.Uint32N(d.to-d.from)
		var txt string
		if err = a.chunkText.QueryRowContext(ctx, d.Version, d.seg.chunk[p]).Scan(&txt); err != nil {
			return
		}
		w := strings.Fields(txt)
		if len(w) < 5 {
			continue
		}
		from := rand.IntN(max(1, len(w)-14))
		q := strings.Join(w[from:min(len(w), from+14)], " ")
		if !slices.ContainsFunc(tokens(q), func(t token) bool { n := sc.seen(t.t); return len([]rune(t.t)) >= 3 && n > 0 && n <= 5 }) {
			continue
		}
		H, e := a.find(ctx, sc, Question{Q: q}, 10, defaults, &Trace{})
		if e != nil {
			return asked, found, e
		}
		asked++
		if slices.ContainsFunc(H[:min(10, len(H))], func(h Hit) bool { // the same sentence may stand in several documents
			var t string
			return h.text() == d.seg.same[p] || a.chunkText.QueryRowContext(ctx, h.doc.Version, h.doc.seg.chunk[h.p]).Scan(&t) == nil && strings.Contains(t, q)
		}) {
			found++
		}
	}
	return
}
