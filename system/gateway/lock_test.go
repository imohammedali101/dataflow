package main

import (
	"context"
	"fmt"
	"math/rand/v2"
	"testing"
	"time"
)

// Both locks are asked about every person, document and operation, in hundreds of random worlds. They must always say the same.
func TestTwoLocksAgree(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	r := rand.New(rand.NewPCG(5, 6))
	const docs, users, groups = 16, 5, 3
	for i := 1; i <= docs; i++ {
		addDoc(t, db, i, 1+i%3, fmt.Sprint("d", i), []string{fmt.Sprint("text ", i)}, r)
	}
	ex := func(q string, x ...any) { _, err := db.Exec(q, x...); must(t, err) }
	ex(`PRAGMA synchronous=OFF`)
	U := []*User{}
	for i := 1; i <= users; i++ {
		u := &User{ID: i, hash: [32]byte{byte(i)}}
		ex(`INSERT INTO users(id,name,token_hash) VALUES(?,?,?)`, i, fmt.Sprint("u", i), u.hash[:])
		U = append(U, u)
	}
	a := newTest(t, db)
	ctx := context.Background()
	end := func() any { // never, long ago, or far away
		return []any{nil, nil, int64(1000), time.Now().Add(time.Hour).UnixMilli()}[r.IntN(4)]
	}
	op := func() string { return []string{"*", "*", "search", "excerpt", "open"}[r.IntN(5)] }
	seen, asked := 0, 0
	for round := range 250 {
		for range 1 + r.IntN(3) {
			switch r.IntN(12) {
			case 0, 1, 2:
				ex(`INSERT INTO grants(stype,sid,otype,oid,op,effect,expires) VALUES('u',?,'c',?,?,?,?)`, 1+r.IntN(users), 1+r.IntN(3), op(), r.IntN(5)/1&1|r.IntN(2), end())
			case 3, 4:
				ex(`INSERT INTO grants(stype,sid,otype,oid,op,effect,expires) VALUES(?,?,'d',?,?,?,?)`, []string{"u", "g"}[r.IntN(2)], 1+r.IntN(3), 1+r.IntN(docs), op(), r.IntN(3)/2^1, end())
			case 5:
				ex(`INSERT INTO grants(stype,sid,otype,oid,op,effect,expires) VALUES('g',?,'c',?,?,?,?)`, 1+r.IntN(groups), 1+r.IntN(3), op(), r.IntN(4)/3^1, end())
			case 6:
				ex(`INSERT OR REPLACE INTO members VALUES(?,?,?)`, 1+r.IntN(groups), 1+r.IntN(users), end())
			case 7:
				ex(`DELETE FROM grants WHERE id IN(SELECT id FROM grants ORDER BY random() LIMIT 4)`)
				ex(`DELETE FROM members WHERE grp=? AND usr=?`, 1+r.IntN(groups), 1+r.IntN(users))
			case 8:
				ex(`UPDATE docs SET restricted=? WHERE id=?`, r.IntN(2), 1+r.IntN(docs))
			case 9:
				ex(`UPDATE docs SET deleted=? WHERE id=?`, r.IntN(4)/3, 1+r.IntN(docs))
			case 10:
				p := 1 + r.IntN(docs/2)
				ex(`INSERT OR REPLACE INTO sections(doc,name,child,spec,seq) VALUES(?,'S',?,'{}',?)`, p, p+docs/2, []any{nil, "[]", "[]"}[r.IntN(3)])
				if r.IntN(2) == 0 {
					ex(`DELETE FROM sections WHERE doc=?`, p)
				}
			case 11:
				ex(`UPDATE users SET disabled=?,token_expires=? WHERE id=?`, r.IntN(5)/4, end(), 1+r.IntN(users))
			}
		}
		for _, u := range U {
			for _, op := range []string{"search", "excerpt"} {
				n, err := a.st.snap(ctx)
				must(t, err)
				sc, err := n.scope(u, op, a.st.now())
				must(t, err)
				for i := 1; i <= docs; i++ {
					h := fmt.Sprintf("h%05d", i)
					for _, id := range []string{"", a.evID(int64(1)<<40+int64(i), 0, 0)} {
						D, V := []string{h}, "[]"
						if id != "" {
							v, _, _, _ := a.openID(id)
							D, V = nil, fmt.Sprintf("[%d]", v)
						}
						d := "[]"
						if D != nil {
							d = `["` + h + `"]`
						}
						var rev, seq int64
						var bad int
						must(t, a.lock2.QueryRow(u.ID, u.hash[:], a.st.now(), d, V, `["`+op+`"]`).Scan(&rev, &seq, &bad))
						asked++
						if one := sc.byH[h] != nil; one != (bad == 0) {
							t.Fatalf("round %d, user %d, %s, document %d: first lock %v, second lock %v", round, u.ID, op, i, one, bad == 0)
						} else if one {
							seen++
						}
					}
				}
			}
		}
	}
	if seen < asked/20 || seen > asked*19/20 {
		t.Fatalf("a poor test: %d of %d were readable", seen, asked)
	}
}

// If the first lock had a mistake, nothing may leave, and all answers must stop. A right that is taken away at this very moment is no mistake.
func TestSecondLockStopsEverything(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	u := setup(t, db, 5, true)
	u.hash = [32]byte{7}
	_, err := db.Exec(`UPDATE users SET token_hash=? WHERE id=1`, u.hash[:])
	must(t, err)
	a := newTest(t, db)
	ctx, both := context.Background(), []string{"search", "excerpt"}
	good, bad := a.evID(int64(1)<<40+2, 0, 0), a.evID(int64(1)<<40+3, 0, 0)
	must(t, a.second(ctx, u, both, []string{"h00002", "h00004"}, []string{good}))
	must(t, a.second(ctx, u, both, nil, []string{good})) // an answer that names no document: checking a quotation
	must(t, a.second(ctx, u, both, []string{"h00002"}, nil))
	for _, x := range [][2][]string{{{"h00002", "h00003"}, nil}, {nil, {good, bad}}, {nil, {"aaaaaaaaaaaaaaaaaaaaaaaaaa"}}, {{"nonsense"}, nil}} {
		if err := a.second(ctx, u, both, x[0], x[1]); err != errAgain { // the first lock says no as well
			t.Fatalf("%v: %v", x, err)
		}
	}
	must(t, a.compareLocks(ctx, u))
	n, err := a.st.snap(ctx)
	must(t, err)
	d := *n.docs[3]
	d.Collection = 1 // the mistake: the first lock believes that a hidden document is an open one
	n.docs[3] = &d
	n.scopes.Clear()
	if err := a.compareLocks(ctx, u); err != errLocked {
		t.Fatal("the mistake was not noticed:", err)
	}
	if n, err = a.st.snap(ctx); err != nil || n.locked == "" {
		t.Fatal("answers go on")
	}
	if err := a.second(ctx, u, both, []string{"h00002"}, nil); err == nil {
		t.Fatal("the second lock lets answers out although the system is locked")
	}
}
