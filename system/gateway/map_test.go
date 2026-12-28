package main

import (
	"context"
	"database/sql"
	"encoding/json"
	"errors"
	"fmt"
	"math/big"
	"math/rand/v2"
	"slices"
	"strings"
	"testing"
)

func pair(t *testing.T, a *App, u *User) (sc, find *Scope) {
	t.Helper()
	n, err := a.st.snap(context.Background())
	must(t, err)
	sc, err = n.scope(u, "excerpt", a.st.now())
	must(t, err)
	find, err = n.scope(u, "search", a.st.now())
	must(t, err)
	return
}
func asJSON(t *testing.T, v any) string {
	t.Helper()
	b, err := json.Marshal(v)
	must(t, err)
	return string(b)
}

// Whatever is asked of the table of contents: documents that a person may not see leave no trace, not even in a number.
func TestContentsHideEverythingClosed(t *testing.T) {
	t.Parallel()
	got := [2][]string{}
	for i, hidden := range []bool{false, true} {
		db, _ := testDB(t)
		u := setup(t, db, 12, hidden)
		for d := 2; d <= 24; d += 2 {
			addTable(t, db, d, fmt.Sprint(d), `{"s":[0],"c":[["a"],["1"],["2"]],"n":[null,[""],null]}`)
		}
		if hidden {
			for d := 3; d <= 25; d += 2 { // the same columns as the open ones, and one that sits in the open collection
				addTable(t, db, d, fmt.Sprint(d), `{"s":[0],"c":[["a"],["1"],["2"]],"n":[null,[""],null]}`)
			}
			_, err := db.Exec(`UPDATE docs SET collection=1,restricted=1,title='report 99.txt' WHERE id=5; UPDATE docs SET collection=1 WHERE id=7; INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',1,'d',7,'search',0);
				UPDATE docs SET collection=1 WHERE id=9; INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',1,'d',9,'excerpt',0);
				INSERT INTO links VALUES(2,3,0,0,'version_of',.9,'{}'),(4,2,0,0,'duplicate',.9,'{}'),(5,2,0,0,'duplicate',.9,'{}')`)
			must(t, err)
		} else {
			_, err := db.Exec(`INSERT INTO links VALUES(4,2,0,0,'duplicate',.9,'{}')`)
			must(t, err)
		}
		_, err := db.Exec(`UPDATE users SET token_hash=zeroblob(32) WHERE id=1`)
		must(t, err)
		a := newTest(t, db)
		sc, find := pair(t, a, u)
		ctx := context.WithValue(context.WithValue(context.Background(), ctxKey{}, u), findKey{}, find)
		for _, in := range []ContentsIn{{}, {In: "c1"}, {In: "c2"}, {Series: "report #.txt"}, {Series: "secret #.txt"}, {Name: "secret"}, {Name: "99"}, {Since: "2020-01-01"}, {Document: "h00002"}, {Document: "h00004"}} {
			o, err := a.contents(ctx, sc, find, in)
			must(t, err)
			o.AsOf = ""
			got[i] = append(got[i], asJSON(t, o))
		}
		for _, d := range []string{"h00003", "h00005", "h00007", "h00009", "nothing"} {
			if _, err := a.contents(ctx, sc, find, ContentsIn{Document: d}); !errors.Is(err, errDenied) {
				t.Errorf("%s: %v", d, err)
			}
		}
		w := a.welcome(ctx)
		w = w[strings.Index(w, "documents"):]
		if len(a.welcome(ctx)) > 2000 {
			t.Error("the text at connecting is too long")
		}
		got[i] = append(got[i], w)
	}
	for i := range got[0] {
		if got[0][i] != got[1][i] {
			t.Errorf("answer %d differs:\n%s\n%s", i, got[0][i], got[1][i])
		}
	}
	if !strings.Contains(got[0][0], `"documents":12`) {
		t.Error(got[0][0])
	}
}

// Somebody who was given one document only learns neither its collection nor its folder.
func TestContentsOfASharedDocument(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	r := rand.New(rand.NewPCG(1, 2))
	addDoc(t, db, 1, 1, "a.txt", []string{"x"}, r)
	addDoc(t, db, 2, 1, "b.txt", []string{"y"}, r)
	_, err := db.Exec(`UPDATE collections SET name='takeover' WHERE id=1; INSERT INTO users(id,name,token_hash) VALUES(1,'a',zeroblob(32)); INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',1,'d',1,'*',1);
		UPDATE docs SET doc_key='D:/x/redundancies/a.txt' WHERE id=1; INSERT INTO imports(collection,path,root,step) VALUES(1,'D:/x/redundancies/a.txt','D:/x','active')`)
	must(t, err)
	a := newTest(t, db)
	u := &User{ID: 1}
	sc, find := pair(t, a, u)
	ctx := context.WithValue(context.Background(), ctxKey{}, u)
	for _, in := range []ContentsIn{{}, {Name: "a"}, {Document: "h00001"}, {In: "takeover"}} {
		o, err := a.contents(ctx, sc, find, in)
		must(t, err)
		if s := asJSON(t, o); strings.Contains(s, "takeover") || strings.Contains(s, "redundancies") || in.In == "" && o.Documents != 1 || in.In != "" && o.Documents != 0 {
			t.Errorf("%+v: %s", in, s)
		}
	}
	if w := a.welcome(ctx); strings.Contains(w, "takeover") || strings.Contains(w, "redundancies") || !strings.Contains(w, "1 documents") {
		t.Error(w)
	}
}

// The headings of a document are a tree, and the citation of a heading opens what stands below it.
func TestOutline(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	addDoc(t, db, 1, 1, "book.docx", []string{"Works", "one", "Safety", "wear a helmet", "Leave", "twenty days", "more"}, rand.New(rand.NewPCG(1, 2)))
	_, err := db.Exec(`INSERT INTO users(id,name,token_hash) VALUES(1,'a',zeroblob(32)); INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',1,'c',1,'*',1);
		UPDATE spans SET kind='heading',loc='{"paragraph":1,"level":'||CASE i WHEN 0 THEN 1 ELSE 2 END||'}' WHERE i IN(0,2,4)`)
	must(t, err)
	a := newTest(t, db)
	u := &User{ID: 1}
	sc, find := pair(t, a, u)
	ctx := context.WithValue(context.Background(), ctxKey{}, u)
	o, err := a.contents(ctx, sc, find, ContentsIn{Document: "h00001"})
	must(t, err)
	H := o.Outline.Headings
	if len(H) != 3 || H[0].Level != 1 || H[1].Level != 2 || H[2].Text != "Leave" {
		t.Fatal(asJSON(t, o))
	}
	v, f, l, ok := a.openID(H[2].ID)
	if !ok || v != 1<<40+1 || f != 4 || l != 6 {
		t.Fatal(v, f, l, ok)
	}
	e, err := a.evidence(ctx, sc.byH["h00001"], v, 1, f, l)
	must(t, err)
	if e.Text != "Leave\ntwenty days\nmore" || strings.Contains(asJSON(t, e), "level") {
		t.Fatal(asJSON(t, e))
	}
}

// Many tables calculated side by side give exactly what one after the other gives, and what counting by hand gives.
func TestManyTablesTogether(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	r := rand.New(rand.NewPCG(5, 6))
	const files = 150
	sum, most, rows := new(big.Rat), new(big.Rat), 0
	by := map[string]*big.Rat{}
	for i := 1; i <= files; i++ {
		addDoc(t, db, i, 1, fmt.Sprintf("d%03d", i), []string{fmt.Sprint("x", i)}, r)
		n := 1 + r.IntN(30)
		var s []int
		var item, cost, day []string
		for j := range n {
			c := fmt.Sprintf("%d.%02d", r.IntN(100000), r.IntN(100))
			k := string(rune('a' + r.IntN(6)))
			s, item, cost, day = append(s, j), append(item, k), append(cost, c), append(day, "2026-01-05")
			v, _ := new(big.Rat).SetString(c)
			sum.Add(sum, v)
			if by[k] == nil {
				by[k] = new(big.Rat)
			}
			by[k].Add(by[k], v)
			if v.Cmp(most) > 0 {
				most = v
			}
			rows++
		}
		none := make([]string, n)
		addTable(t, db, i, fmt.Sprint("s", i), asJSON(t, map[string]any{"s": s, "c": []any{item, cost, day}, "n": []any{nil, none, nil}}))
	}
	_, err := db.Exec(`INSERT INTO users(id,name,token_hash) VALUES(1,'a',zeroblob(32)); INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',1,'c',1,'*',1)`)
	must(t, err)
	a := newTest(t, db)
	sc := scopeOf(t, a, &User{ID: 1})
	ask := func(in TableIn) *TableOut {
		t.Helper()
		in.All = true
		o, err := a.table(context.Background(), sc, sc.byH["h00001"], in)
		must(t, err)
		return o
	}
	same := func(got string, want *big.Rat) bool { v := num(got); return v != nil && v.Cmp(want) == 0 }
	o := ask(TableIn{Op: "sum", Column: "Cost"})
	if !same(o.Value, sum) || o.RowsUsed != rows || o.Total != files || len(o.Files) != 10 || len(o.looked) != files {
		t.Fatal(o.Value, sum.FloatString(2), o.RowsUsed, rows, o.Total, len(o.Files), len(o.looked))
	}
	if o := ask(TableIn{Op: "max", Column: "Cost"}); !same(o.Value, most) || len(o.Evidence) == 0 {
		t.Error("max", o.Value, most.FloatString(2))
	}
	if o := ask(TableIn{Op: "count"}); o.Value != fmt.Sprint(rows) {
		t.Error("count", o.Value, rows)
	}
	g := ask(TableIn{Op: "sum", Column: "Cost", GroupBy: "Item"})
	if len(g.Groups) != len(by) {
		t.Error(len(g.Groups))
	}
	for _, x := range g.Groups {
		if !same(x.Value, by[x.Name]) {
			t.Error(x.Name, x.Value)
		}
	}
	first := ""
	for range 5 { // the same answer every time, also the citations
		o := ask(TableIn{Op: "min", Column: "Cost", Filters: []Filter{{"Item", "ne", "a"}}})
		o.Calc = ""
		if s := asJSON(t, o); first == "" {
			first = s
		} else if s != first {
			t.Error(first, s)
		}
	}
	seen := map[string]bool{}
	for from := 0; from < files; from += 10 {
		in := TableIn{Op: "sum", Column: "Cost", FilesFrom: from}
		for _, f := range ask(in).Files {
			seen[f.Document] = true
		}
	}
	if len(seen) != files {
		t.Error("pages name", len(seen), "files")
	}
}

// (50) counts as minus 50, and the answer says so.
func TestBelowZeroIsSaid(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	addDoc(t, db, 1, 1, "d", []string{"x"}, rand.New(rand.NewPCG(1, 2)))
	addTable(t, db, 1, "a", `{"s":[0,1,2],"c":[["a","b","c"],["1,200","(50)","75-"],["x","x","x"]],"n":[null,["1200","-50","-75"],null]}`)
	_, err := db.Exec(`INSERT INTO users(id,name,token_hash) VALUES(1,'a',x'00'); INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',1,'c',1,'*',1)`)
	must(t, err)
	a := newTest(t, db)
	sc := scopeOf(t, a, &User{ID: 1})
	o, err := a.table(context.Background(), sc, sc.byH["h00001"], TableIn{Op: "sum", Column: "Cost"})
	must(t, err)
	if o.Value != "1075" || !strings.Contains(o.Note, "2 amounts are written like (50)") {
		t.Fatal(o.Value, o.Note)
	}
}

// newVersion makes an addDoc document say something else.
func newVersion(t *testing.T, db *sql.DB, id int, texts ...string) {
	t.Helper()
	v, old := int64(2)<<40+int64(id), int64(1)<<40+int64(id)
	ex := func(q string, a ...any) { _, err := db.Exec(q, a...); must(t, err) }
	ex(`INSERT INTO versions(id,doc,n,sha,state,lang) VALUES(?,?,2,'new','active','xx')`, v, id)
	for i, x := range texts {
		ex(`INSERT INTO spans VALUES(?,?,1,'text','native',NULL,?,'{"line":1}',0)`, v, i, x)
		ex(`INSERT INTO chunks VALUES(?,?,?,?,?,?)`, v, i, i, i, x, fmt.Sprintf("%016d", i))
	}
	ex(`UPDATE versions SET state='superseded' WHERE id=?`, old)
	ex(`UPDATE docs SET active_version=?,vec_ready=NULL WHERE id=?`, v, id)
}

// Who relies on an old version is told so, with what the document says now.
func TestOutdated(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	r := rand.New(rand.NewPCG(1, 2))
	addDoc(t, db, 1, 1, "contract.docx", []string{"The total price is 500 taka for all pumps.", "Delivery takes place within 30 days of signature."}, r)
	_, err := db.Exec(`INSERT INTO users(id,name,token_hash) VALUES(1,'a',zeroblob(32)); INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',1,'c',1,'*',1)`)
	must(t, err)
	newVersion(t, db, 1, "Preface that is new.", "The total price is 650 taka for all pumps.", "Delivery takes place within 30 days of signature.")
	a := newTest(t, db)
	sc := scopeOf(t, a, &User{ID: 1})
	old := a.evID(1<<40+1, 0, 0)
	o, err := a.check(context.Background(), sc, CheckIn{Answer: "The price is 500 taka.", IDs: []string{old}})
	must(t, err)
	if o.Problems != 1 || o.Claims[0].Status != "outdated" || len(o.Outdated) != 1 || !strings.Contains(o.Outdated[0].Text, "650") || o.Outdated[0].Version != 2 {
		t.Fatal(asJSON(t, o))
	}
	if _, f, l, ok := a.openID(o.Outdated[0].ID); !ok || f != 1 || l != 1 {
		t.Fatal(f, l, ok)
	}
	o, err = a.check(context.Background(), sc, CheckIn{Answer: "Delivery within 30 days.", IDs: []string{a.evID(1<<40+1, 1, 1)}}) // still true
	must(t, err)
	if o.Problems != 0 || len(o.Outdated) != 1 {
		t.Fatal(asJSON(t, o))
	}
}

// A calculation proves its values in check_answer: for the person who made it, and only as long as they may read all its files.
func TestCalculationsAsProof(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	r := rand.New(rand.NewPCG(1, 2))
	for i := 1; i <= 2; i++ {
		addDoc(t, db, i, 1, fmt.Sprint("d", i), []string{"x"}, r)
		addTable(t, db, i, fmt.Sprint(i), `{"s":[0],"c":[["a"],["1200"],["2"]],"n":[null,[""],null]}`)
	}
	_, err := db.Exec(`INSERT INTO users(id,name,token_hash) VALUES(1,'a',zeroblob(32)),(2,'b',x'01'); INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',1,'c',1,'*',1),('u',2,'c',1,'*',1)`)
	must(t, err)
	a := newTest(t, db)
	u := &User{ID: 1}
	sc := scopeOf(t, a, u)
	o, err := a.table(context.Background(), sc, sc.byH["h00001"], TableIn{Op: "sum", Column: "Cost", All: true})
	must(t, err)
	id := a.calcs.keep(1, o)
	ask := func(u *User) (int, int) {
		c, err := a.check(context.WithValue(context.Background(), ctxKey{}, u), scopeOf(t, a, u), CheckIn{Answer: "In total 2,400 taka.", IDs: []string{id}})
		must(t, err)
		return c.Problems, len(c.Unknown)
	}
	if p, n := ask(u); p != 0 || n != 0 {
		t.Fatal(p, n)
	}
	if p, n := ask(&User{ID: 2}); p != 1 || n != 1 {
		t.Fatal("somebody else's calculation counts", p, n)
	}
	_, err = db.Exec(`INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',1,'d',2,'*',0)`)
	must(t, err)
	if p, n := ask(u); p != 1 || n != 1 {
		t.Fatal("a calculation outlives the right to its files", p, n)
	}
}

func TestPlacesJoined(t *testing.T) {
	t.Parallel()
	var W []map[string]any
	must(t, json.Unmarshal([]byte(`[{"line":14,"record":13},{"line":15,"record":14},{"line":16,"record":15},{"line":20,"record":19},{"page":2,"paragraph":1},{"page":2,"paragraph":2},{"page":3,"paragraph":3}]`), &W))
	if s := asJSON(t, joined(W)); s != `[{"line":14,"record":13,"to":20},{"page":2,"paragraph":1,"to":2},{"page":3,"paragraph":3}]` {
		t.Error(s)
	}
}

// The number of tables that a total could cover counts only what this person may both find and read.
func TestCountable(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	r := rand.New(rand.NewPCG(1, 2))
	for i := 1; i <= 6; i++ {
		addDoc(t, db, i, 1+i/6, fmt.Sprint("d", i), []string{"x"}, r)
		addTable(t, db, i, fmt.Sprint(i), `{"s":[0],"c":[["a"],["1"],["2"]],"n":[null,[""],null]}`)
	}
	_, err := db.Exec(`INSERT INTO users(id,name,token_hash) VALUES(1,'a',zeroblob(32)); INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',1,'c',1,'*',1),('u',1,'d',2,'search',0),('u',1,'d',3,'excerpt',0)`)
	must(t, err)
	a := newTest(t, db)
	sc, find := pair(t, a, &User{ID: 1})
	sc = joint(sc, find)
	s, err := a.countable(context.Background(), sc, []Evidence{{Document: "h00001", rows: true}})
	must(t, err)
	if !strings.Contains(s, " 3 documents have") {
		t.Error(s)
	}
	if s, err = a.countable(context.Background(), sc, []Evidence{{Document: "h00001"}}); s != "" || err != nil {
		t.Error(s, err)
	}
}

// One entry for each other document, the most important first; what is newer is told from the side of the reader.
func TestConnectionsSayWhichIsNewer(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	u := setup(t, db, 4, true)
	_, err := db.Exec(`INSERT INTO links VALUES(4,2,0,0,'version_of',.9,'{"newer":"this","because":"date in the name"}'),(4,2,0,0,'changed_value',.8,'{"this":"650","other":"500"}'),
		(2,6,0,0,'references',.9,'{"code":"FIN-1","direction":"this document cites the other"}'),(8,2,0,0,'references',.9,'{"code":"X-1","direction":"this document cites the other"}'),(2,3,0,0,'version_of',.9,'{"newer":"other"}')`)
	must(t, err)
	a := newTest(t, db)
	sc := scopeOf(t, a, u)
	ev := []Evidence{{Document: "h00002"}}
	must(t, a.connections(context.Background(), sc, ev))
	L := ev[0].Links
	if len(L) != 2 || L[0].Document != "h00004" || L[0].Type != "changed_value" || L[0].Why["newer"] != "other" || L[0].Why["this"] != "500" || L[1].Document != "h00006" || L[1].Type != "references" {
		t.Fatal(asJSON(t, L))
	}
	if slices.ContainsFunc(L, func(r Rel) bool { return r.Document == "h00003" || r.Document == "h00008" }) {
		t.Error("a hidden document, or one that only cites this one, is named")
	}
}

// While new files come in, the table of contents is given at once. When something is taken away in that moment, it is made anew.
func TestContentsWhileFilesComeIn(t *testing.T) {
	t.Parallel()
	for name, c := range map[string]struct {
		sql  string
		runs int
		in   ContentsIn
	}{
		"a new version":           {"", 1, ContentsIn{}},
		"a new version, headings": {"", 2, ContentsIn{Document: "h00004"}},
		"the old one was closed":  {`UPDATE versions SET state='sealed' WHERE id=(1<<40)+4`, 2, ContentsIn{}},
		"no longer to be found":   {`INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',1,'d',6,'search',0)`, 2, ContentsIn{}},
		"no longer to be read":    {`INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',1,'d',6,'excerpt',0)`, 2, ContentsIn{}},
		"deleted":                 {`UPDATE docs SET deleted=1 WHERE id=6`, 2, ContentsIn{}},
	} {
		db, _ := testDB(t)
		u := setup(t, db, 5, false)
		_, err := db.Exec(`UPDATE users SET token_hash=zeroblob(32) WHERE id=1`)
		must(t, err)
		a := newTest(t, db)
		runs := 0
		ctx := context.WithValue(context.Background(), ctxKey{}, u)
		o, _, err := settled(ctx, a, u, "excerpt", func(ctx context.Context, sc *Scope) (ContentsOut, any, error) {
			find, _ := ctx.Value(findKey{}).(*Scope)
			o, err := a.contents(ctx, sc, find, c.in)
			if runs++; runs == 1 {
				newVersion(t, db, 4, "new text")
				if c.sql != "" {
					_, err := db.Exec(c.sql)
					must(t, err)
				}
			}
			return o, nil, err
		})
		must(t, err)
		want := 5
		if strings.Contains(c.sql, "6") {
			want = 4
		}
		if c.in.Document != "" {
			want = 1
		}
		if runs != c.runs || o.Documents != want {
			t.Errorf("%s: %d runs, %d documents", name, runs, o.Documents)
		}
	}
}
