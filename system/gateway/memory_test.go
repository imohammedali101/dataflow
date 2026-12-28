package main

import (
	"fmt"
	"math/rand/v2"
	"testing"
)

// In eight hours of new files, 5,845 passages stayed in memory, because joined blocks were a little too small for a file and too large to be joined again soon.
func TestNewPassagesLeaveMemory(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	u := setup(t, db, 10, true)
	a := newTest(t, db)
	a.st.dir, a.st.writes, a.st.program = t.TempDir(), true, 1
	r := rand.New(rand.NewPCG(5, 5))
	inMemory := func() (n, all uint32) {
		for _, g := range a.st.cur.Load().segs {
			if all += g.n; g.file == "" {
				n += g.n
			}
		}
		return
	}
	const each = 120
	for i := range 60 {
		p := make([]string, each)
		for k := range p {
			p[k] = text(r)
		}
		addDoc(t, db, 1000+i, 1, fmt.Sprintf("new %d", i), p, r)
		scopeOf(t, a, u)
		a.st.compact()
		if n, all := inMemory(); n > 2048+8*each {
			t.Fatalf("after %d documents %d of %d passages are still in memory", i+1, n, all)
		}
	}
	if n, all := inMemory(); all < 60*each || n == all {
		t.Fatal("nothing was put into a file", n, all)
	}
}
