package main

import (
	"context"
	"fmt"
	"math/rand/v2"
	"slices"
	"strings"
	"testing"
)

// E29: a real AI cited the number of a calculation, the id of a document and the name of a collection. Nobody can open those. check_answer is its last step before the answer, so it says there what to cite.
func TestSaysWhatToCite(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	r := rand.New(rand.NewPCG(1, 2))
	for i := 1; i <= 5; i++ {
		addDoc(t, db, i, 1, fmt.Sprint("d", i), []string{"x"}, r)
		addTable(t, db, i, fmt.Sprint(i), fmt.Sprintf(`{"s":[0],"c":[["a%d"],["1200"],["2"]],"n":[null,[""],null]}`, i))
	}
	_, err := db.Exec(`INSERT INTO users(id,name,token_hash) VALUES(1,'a',zeroblob(32)); INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',1,'c',1,'*',1),('u',1,'d',5,'*',0)`)
	must(t, err)
	a := newTest(t, db)
	u := &User{ID: 1}
	ask := func(ids ...string) *CheckOut {
		c, err := a.check(context.WithValue(context.Background(), ctxKey{}, u), scopeOf(t, a, u), CheckIn{Answer: "In total 4,800 taka.", IDs: ids})
		must(t, err)
		return c
	}
	sc := scopeOf(t, a, u)
	for _, group := range []string{"", "Item"} {
		o, err := a.table(context.Background(), sc, sc.byH["h00001"], TableIn{Op: "sum", Column: "Cost", All: true, GroupBy: group})
		must(t, err)
		c := ask(a.calcs.keep(1, o))
		if len(c.Instead) == 0 || len(c.Instead) > 3 || !strings.Contains(c.Note, "cite_instead") {
			t.Fatal(group, asJSON(t, c))
		}
		for _, id := range c.Instead {
			if d, _, _, _, _, err := a.locate(context.Background(), sc, id); err != nil || d == nil || !slices.Contains(c.from, id) {
				t.Error("cannot be opened, or the second lock does not see it", id, err)
			}
		}
	}
	// a document, a hidden one, an invented one, a collection: one and the same hint
	want := ""
	for _, id := range []string{"h00001", "h00005", "h99999", "office", strings.Repeat("a", 26)} {
		c := ask(id)
		if want == "" {
			want = c.Note
		}
		if c.Note != want || len(c.Instead) > 0 || len(c.Unknown) != 1 || !strings.Contains(c.Note, "evidence_id") {
			t.Error(id, asJSON(t, c))
		}
	}
	// a file of the calculation has changed: calculate again, do not cite the old rows
	o, err := a.table(context.Background(), sc, sc.byH["h00001"], TableIn{Op: "sum", Column: "Cost", All: true})
	must(t, err)
	id := a.calcs.keep(1, o)
	_, err = db.Exec(`INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',1,'d',2,'*',0)`)
	must(t, err)
	if c := ask(id); len(c.Instead) > 0 || len(c.from) > 0 || len(c.Unknown) != 1 {
		t.Error("names rows of a file that was closed", asJSON(t, c))
	}
}
