package main

import (
	"context"
	"encoding/json"
	"math/rand/v2"
	"os"
	"slices"
	"testing"
	"time"
)

// TestBench shows where the time of a question goes on a large library. It runs only with KG_BENCH=folder of the database and KG_QUESTIONS=file with a list of questions.
func TestBench(t *testing.T) {
	dir := os.Getenv("KG_BENCH")
	if dir == "" {
		t.Skip()
	}
	db, err := openDB(dir+"/kg.db", 8)
	must(t, err)
	a := newTest(t, db)
	a.st.dir, a.st.writes, a.st.program = dir+"/bench", true, 1
	var u User
	must(t, db.QueryRow(`SELECT id,name FROM users ORDER BY id LIMIT 1`).Scan(&u.ID, &u.Name))
	b := time.Now()
	sc := scopeOf(t, a, &u)
	t.Log("start", time.Since(b), "passages", sc.n, "blocks", len(sc.bits))
	var Q []string
	f, err := os.ReadFile(os.Getenv("KG_QUESTIONS"))
	must(t, err)
	must(t, json.Unmarshal(f, &Q))
	r := rand.New(rand.NewPCG(1, 1))
	var T [4]time.Duration
	lap := func(i int) { T[i] += time.Since(b); b = time.Now() }
	for _, q := range Q {
		v := make([]float32, dim)
		for i := range v {
			v[i] = float32(r.NormFloat64() / 20)
		}
		b = time.Now()
		w, _, _ := sc.codes(tokens(normText(q)), &Trace{})
		lap(0)
		w = sc.mend(w)
		lap(1)
		sc.literal(w, 60)
		lap(2)
		sc.near(v, a.mean, 60, 3000)
		lap(3)
	}
	for i, n := range []string{"codes", "mend", "literal", "near"} {
		t.Log(n, (T[i] / time.Duration(len(Q))).Round(10*time.Microsecond))
	}
}

// TestBenchTotals does the same for a total over all tables with the same columns, and for the table of contents. KG_BENCH=folder of the database.
func TestBenchTotals(t *testing.T) {
	dir := os.Getenv("KG_BENCH")
	if dir == "" {
		t.Skip()
	}
	db, err := openDB(dir+"/kg.db", 8)
	must(t, err)
	a := newTest(t, db)
	var u User
	var h []byte
	must(t, db.QueryRow(`SELECT id,name,token_hash FROM users WHERE id=(SELECT sid FROM grants WHERE stype='u' GROUP BY sid ORDER BY COUNT(*) DESC LIMIT 1)`).Scan(&u.ID, &u.Name, &h))
	copy(u.hash[:], h)
	sc, find := pair(t, a, &u)
	ctx := context.WithValue(context.WithValue(context.Background(), ctxKey{}, &u), findKey{}, find)
	var doc int
	var cols string
	must(t, db.QueryRow(`SELECT v.doc,t.cols FROM tabs t JOIN versions v ON v.id=t.version AND v.state='active' GROUP BY t.sig ORDER BY COUNT(*) DESC LIMIT 1`).Scan(&doc, &cols))
	var c []string
	must(t, json.Unmarshal([]byte(cols), &c))
	n, nTotals := 40, 40
	b := time.Now()
	for range nTotals {
		_, err := a.table(ctx, sc, sc.docs[doc], TableIn{Document: sc.docs[doc].Handle, Op: "sum", Column: c[3], All: true})
		must(t, err)
	}
	t.Log("total", time.Since(b)/time.Duration(n))
	o, err := a.table(ctx, sc, sc.docs[doc], TableIn{Document: sc.docs[doc].Handle, Op: "sum", Column: c[3], All: true})
	must(t, err)
	b = time.Now()
	for range nTotals {
		must(t, a.second(ctx, &u, []string{"excerpt"}, slices.Clone(o.used), nil))
	}
	t.Log("second lock", len(o.used), time.Since(b)/time.Duration(n))
	ids := []int{}
	for id := range o.looked {
		ids = append(ids, id)
	}
	b = time.Now()
	for range nTotals {
		_, _, _, err := a.kin(ctx, sc, ids)
		must(t, err)
	}
	t.Log("kin", time.Since(b)/time.Duration(n))
	b = time.Now()
	for range 15 {
		sc.atlas.a = nil
		_, err := a.mapOf(ctx, &u, sc, find)
		must(t, err)
	}
	t.Log("map", len(sc.docs), time.Since(b)/15)
}
