package main

import (
	"context"
	"fmt"
	"math/rand/v2"
	"slices"
	"strings"
	"testing"
)

// What the fifth independent review found.

func reader(t *testing.T, a *App, u *User) (context.Context, *Scope, *Scope) {
	t.Helper()
	sc, find := pair(t, a, u)
	return context.WithValue(context.WithValue(context.Background(), ctxKey{}, u), findKey{}, find), sc, find
}

const mayAll = `INSERT INTO users(id,name,token_hash) VALUES(1,'a',zeroblob(32)); INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',1,'c',1,'*',1)`

// Every page of the table of contents is short, and all pages together name everything exactly once, however long the names are.
func TestContentsPages(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	r := rand.New(rand.NewPCG(1, 2))
	ex := func(q string, a ...any) { _, err := db.Exec(q, a...); must(t, err) }
	ex(mayAll)
	want, folders, colls := map[string]bool{}, map[string]bool{}, map[string]bool{"library": true}
	for i := 1; i <= 400; i++ {
		title := fmt.Sprintf("%s-%s.txt", strings.Repeat("দীর্ঘ নাম ", i%12), strings.Map(func(r rune) rune { return r - '0' + 'a' }, fmt.Sprint(i)))
		c, dir := 1, fmt.Sprintf("folder %c%c-%s", 'a'+i%26, 'a'+i%7, strings.Repeat("বাংলা", i%9))
		if i > 300 {
			c, dir = i, "x"
			name := fmt.Sprintf("collection %d %s", i, strings.Repeat("ঘ", 40))
			ex(`INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',1,'c',?,'*',1)`, i)
			colls[name] = true
		} else {
			want[title], folders[dir] = true, true
		}
		addDoc(t, db, i, c, title, []string{"x"}, r)
		if i > 300 {
			ex(`UPDATE collections SET name=? WHERE id=?`, fmt.Sprintf("collection %d %s", i, strings.Repeat("ঘ", 40)), i)
		}
		ex(`UPDATE docs SET doc_key='D:/x/'||?||'/'||? WHERE id=?`, dir, title, i)
		ex(`INSERT INTO imports(collection,path,root,step) VALUES(?,'D:/x/'||?||'/'||?,'D:/x','active')`, c, dir, title)
	}
	ex(`UPDATE collections SET name='library' WHERE id=1`)
	a := newTest(t, db)
	ctx, sc, find := reader(t, a, &User{ID: 1})
	walk := func(in ContentsIn) (items, dirs, places []string, pages int) {
		for {
			o, err := a.contents(ctx, sc, find, in)
			must(t, err)
			if n := len(asJSON(t, o)); n > 8000 {
				t.Errorf("%+v: %d bytes", in, n)
			}
			for _, x := range o.Items {
				items = append(items, x.Title)
			}
			for _, x := range o.Folders {
				dirs = append(dirs, x.Name)
			}
			for _, x := range o.Collections {
				places = append(places, x.Name)
			}
			if pages++; o.Next == "" || pages > 200 {
				return
			}
			in.After = o.Next
		}
	}
	once := func(what string, got []string, want map[string]bool) {
		t.Helper()
		if len(got) != len(want) || slices.ContainsFunc(got, func(x string) bool { return !want[x] }) || len(slices.Compact(slices.Sorted(slices.Values(got)))) != len(got) {
			t.Errorf("%s: %d named, %d there", what, len(got), len(want))
		}
	}
	items, dirs, _, n := walk(ContentsIn{In: "library"})
	once("documents", items, want)
	once("folders", dirs, folders)
	_, _, places, _ := walk(ContentsIn{})
	once("collections", places, colls)
	if n < 3 {
		t.Error(n, "pages")
	}
	if _, err := a.contents(ctx, sc, find, ContentsIn{After: "nonsense"}); err == nil {
		t.Error("a senseless place to go on is accepted")
	}
}

// Headings and tables of a long document go on side by side.
func TestOutlinePages(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	var T []string
	for i := range 500 {
		T = append(T, fmt.Sprint("part ", i, strings.Repeat(" long heading", i%12)))
	}
	addDoc(t, db, 1, 1, "book.docx", T, rand.New(rand.NewPCG(1, 2)))
	_, err := db.Exec(mayAll + `; UPDATE spans SET kind='heading' WHERE i%2=0`)
	must(t, err)
	for i := range 90 {
		_, err := db.Exec(`INSERT INTO tabs VALUES(?,?,?,?,?)`, int64(1)<<40+1, i, fmt.Sprint("table ", i), asJSON(t, []string{strings.Repeat("খরচ", 30), "Cost", strings.Repeat("z", 90)}), fmt.Sprint(i))
		must(t, err)
	}
	_, err = db.Exec(`INSERT INTO cells VALUES((1<<40)+1,3,0,'{"s":[1,2]}'),((1<<40)+1,3,1,'{"s":[1,2,3]}')`)
	must(t, err)
	a := newTest(t, db)
	ctx, sc, find := reader(t, a, &User{ID: 1})
	in, heads, tabs, pages := ContentsIn{Document: "h00001"}, 0, 0, 0
	for {
		o, err := a.contents(ctx, sc, find, in)
		must(t, err)
		if n := len(asJSON(t, o)); n > 8000 {
			t.Error(n, "bytes")
		}
		for _, h := range o.Outline.Headings {
			if !strings.HasPrefix(h.Text, fmt.Sprint("part ", 2*heads)) {
				t.Fatal(h.Text, heads)
			}
			if _, f, l, ok := a.openID(h.ID); !ok || f != 2*heads || l != f+1 {
				t.Fatal(f, l, ok)
			}
			heads++
		}
		for _, x := range o.Outline.Tables {
			if x.Table != tabs || x.Table == 3 && x.Rows != 2003 {
				t.Fatal(asJSON(t, x))
			}
			tabs++
		}
		if pages++; o.Next == "" || pages > 100 {
			break
		}
		in.After = o.Next
	}
	if heads != 250 || tabs != 90 {
		t.Error(heads, tabs, pages)
	}
}

// The name of a collection may hold a slash, and two may differ only in capital letters.
func TestContentsFindsTheRightCollection(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	r := rand.New(rand.NewPCG(1, 2))
	for i, title := range []string{"one", "two", "three", "four", "five"} {
		addDoc(t, db, i+1, i+1, title, []string{"x"}, r)
	}
	_, err := db.Exec(mayAll + `; UPDATE collections SET name='Office' WHERE id=1; UPDATE collections SET name='office' WHERE id=2; UPDATE collections SET name='office/Law' WHERE id=3; UPDATE collections SET name='sec` + "\u202e" + `ret' WHERE id=4; INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',1,'c',2,'*',1),('u',1,'c',3,'*',1),('u',1,'c',4,'*',1),('u',1,'d',5,'*',1)`)
	must(t, err)
	a := newTest(t, db)
	ctx, sc, find := reader(t, a, &User{ID: 1})
	for in, want := range map[string]string{"Office": "one", "office": "two", "office/Law": "three", "OFFICE/LAW": "three", "secret": "four", "(single documents)": "five", "nothing": "", "office/none": ""} {
		o, err := a.contents(ctx, sc, find, ContentsIn{In: in})
		must(t, err)
		got := ""
		for _, x := range o.Items {
			got += x.Title
		}
		if got != want {
			t.Errorf("%s: %q", in, got)
		}
	}
	if w := a.welcome(ctx); strings.ContainsRune(w, 0x202e) {
		t.Error("a sign that turns the text around is passed on")
	}
}

// Numbers written .5, 75- and (5%) are what they are.
func TestSignsAndPoints(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	addDoc(t, db, 1, 1, "d", []string{"The rate is .5 percent.", "Item: Hose | Change: 75-\nItem: Pump | Change: (5%)", "It fell by 5 points.", "Rooms 12-15 are closed."}, rand.New(rand.NewPCG(1, 2)))
	_, err := db.Exec(mayAll)
	must(t, err)
	a := newTest(t, db)
	ctx, sc, _ := reader(t, a, &User{ID: 1})
	for _, c := range []struct {
		span     int
		draft    string
		problems int
	}{{0, "The rate is 0.5 percent.", 0}, {0, "The rate is .5 percent.", 0}, {0, "The rate is 5 percent.", 1}, {1, "It changed by -75.", 0}, {1, "It changed by 75.", 1}, {1, "It changed by -5.", 0}, {2, "It fell by 5.", 0}, {2, "It fell by .5.", 1}, {3, "Room 12 is closed.", 0}} {
		o, err := a.check(ctx, sc, CheckIn{Answer: c.draft, IDs: []string{a.evID(1<<40+1, c.span, c.span)}})
		must(t, err)
		if o.Problems != c.problems {
			t.Errorf("%s: %s", c.draft, asJSON(t, o))
		}
	}
}

// A number that stays in the text, but is now said of another thing, is outdated.
func TestNumberOfAnotherThing(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	addDoc(t, db, 1, 1, "prices", []string{"Item: hose green | Price: 530\nItem: pump big | Price: 900"}, rand.New(rand.NewPCG(1, 2)))
	_, err := db.Exec(mayAll)
	must(t, err)
	newVersion(t, db, 1, "Item: hose green | Price: 560\nItem: pump big | Price: 530")
	a := newTest(t, db)
	ctx, sc, _ := reader(t, a, &User{ID: 1})
	o, err := a.check(ctx, sc, CheckIn{Answer: "The hose costs 530.", IDs: []string{a.evID(1<<40+1, 0, 0)}})
	must(t, err)
	if o.Claims[0].Status != "outdated" {
		t.Fatal(asJSON(t, o))
	}
}

// Another file can be the newer version; and a file that was only read once more is not newer.
func TestNewerFile(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	r := rand.New(rand.NewPCG(1, 2))
	addDoc(t, db, 1, 1, "contract v1.docx", []string{"The total price is 500 taka for all pumps."}, r)
	addDoc(t, db, 2, 1, "contract v2.docx", []string{"The total price is 650 taka for all pumps."}, r)
	addDoc(t, db, 3, 1, "letter.docx", []string{"The meeting is in room 4711 today."}, r)
	_, err := db.Exec(mayAll + `; INSERT INTO links VALUES(2,1,0,0,'version_of',.9,'{"newer":"this","replaces":true,"because":"version number in the name"}')`)
	must(t, err)
	newVersion(t, db, 3, "The meeting is in room 4711 today.")
	_, err = db.Exec(`UPDATE versions SET sha='same' WHERE doc=3`)
	must(t, err)
	a := newTest(t, db)
	u := &User{ID: 1}
	ctx, sc, _ := reader(t, a, u)
	id := a.evID(1<<40+1, 0, 0)
	in := CheckIn{Answer: "The price is 500 taka.", IDs: []string{id}}
	o, err := a.check(ctx, sc, in)
	must(t, err)
	if o.Claims[0].Status != "outdated" || len(o.Outdated) != 1 || o.Outdated[0].Doc != "h00002" || !strings.Contains(o.Outdated[0].Text, "650") {
		t.Fatal(asJSON(t, o))
	}
	if docs, _ := o.shown(); !slices.Contains(docs, "h00002") {
		t.Error("the second lock does not hear of the newer file")
	}
	o, err = a.check(ctx, sc, CheckIn{Answer: "It is in room 4711.", IDs: []string{a.evID(1<<40+3, 0, 0)}})
	must(t, err)
	if o.Problems != 0 || len(o.Outdated) != 0 {
		t.Error(asJSON(t, o))
	}
	// somebody who may not find the newer file learns nothing about it
	_, err = db.Exec(`INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',1,'d',2,'search',0)`)
	must(t, err)
	ctx, sc, _ = reader(t, a, u)
	o, err = a.check(ctx, sc, in)
	must(t, err)
	if o.Problems != 0 || len(o.Outdated) != 0 {
		t.Error(asJSON(t, o))
	}
}

// A calculation over all files with the same columns is no proof any more when another such file has come in.
func TestCalculationWithANewFile(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	r := rand.New(rand.NewPCG(1, 2))
	add := func(i, coll int) {
		addDoc(t, db, i, coll, fmt.Sprint("d", i), []string{fmt.Sprint("x", i)}, r)
		addTable(t, db, i, fmt.Sprint(i), `{"s":[0],"c":[["a"],["1200"],["2"]],"n":[null,[""],null]}`)
		_, err := db.Exec(`UPDATE docs SET title=title WHERE id=?`, i)
		must(t, err)
	}
	add(1, 1)
	add(2, 1)
	_, err := db.Exec(mayAll)
	must(t, err)
	a := newTest(t, db)
	ctx, sc, _ := reader(t, a, &User{ID: 1})
	o, err := a.table(ctx, sc, sc.byH["h00001"], TableIn{Op: "sum", Column: "Cost", All: true})
	must(t, err)
	id := a.calcs.keep(1, o)
	ask := func() *CheckOut {
		ctx, sc, _ := reader(t, a, &User{ID: 1})
		c, err := a.check(ctx, sc, CheckIn{Answer: "In total 2,400 taka.", IDs: []string{id}})
		must(t, err)
		return c
	}
	add(3, 2) // one that this person may not see
	if c := ask(); c.Problems != 0 || len(c.Outdated) != 0 {
		t.Fatal(asJSON(t, c))
	}
	add(4, 1)
	if c := ask(); c.Problems != 1 || c.Claims[0].Status != "outdated" {
		t.Fatal(asJSON(t, c))
	}
}

// A table and its translation are one table.
func TestTranslatedTableCountsOnce(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	r := rand.New(rand.NewPCG(1, 2))
	for i, c := range []string{`{"s":[0,1],"c":[["pump","hose"],["100","200"],["x","y"]],"n":[null,["",""],null]}`, `{"s":[0,1],"c":[["পাম্প","হোস"],["১০০","২০০"],["ক","খ"]],"n":[null,["100","200"],null]}`, `{"s":[0,1],"c":[["পাম্প","হোস"],["১০০","৩০০"],["ক","খ"]],"n":[null,["100","300"],null]}`} {
		addDoc(t, db, i+1, 1, fmt.Sprint("d", i+1), []string{fmt.Sprint("x", i)}, r)
		addTable(t, db, i+1, fmt.Sprint(i), c)
	}
	_, err := db.Exec(mayAll + `; INSERT INTO links VALUES(2,1,0,0,'translation_of',.9,'{}'); INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',1,'d',3,'*',0)`)
	must(t, err)
	a := newTest(t, db)
	ctx, sc, _ := reader(t, a, &User{ID: 1})
	o, err := a.table(ctx, sc, sc.byH["h00002"], TableIn{Op: "sum", Column: "Cost", All: true})
	must(t, err)
	if o.Value != "300" || o.Total != 1 || !strings.Contains(o.Note, "translation") {
		t.Error(asJSON(t, o))
	}
	_, err = db.Exec(`DELETE FROM grants WHERE oid=3; INSERT INTO links VALUES(3,1,0,0,'translation_of',.9,'{}')`)
	must(t, err)
	ctx, sc, _ = reader(t, a, &User{ID: 1})
	o, err = a.table(ctx, sc, sc.byH["h00001"], TableIn{Op: "sum", Column: "Cost", All: true})
	must(t, err)
	if o.Value != "700" || o.Total != 2 || !strings.Contains(o.Note, "counted twice") {
		t.Error(asJSON(t, o))
	}
}

// A version that was closed is not counted: its number would tell that there was one. Reading a file once more makes no version.
func TestVersionNumbers(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	r := rand.New(rand.NewPCG(1, 2))
	addDoc(t, db, 1, 1, "a", []string{"x"}, r)
	_, err := db.Exec(mayAll + `; UPDATE versions SET created=1000*86400000,sha='s1',state='sealed' WHERE doc=1;
		INSERT INTO versions(id,doc,n,sha,state,created) VALUES(71,1,2,'s1','superseded',1001*86400000),(72,1,3,'s1','superseded',1002*86400000),(73,1,4,'s2','superseded',1003*86400000),(74,1,5,'s2','active',1004*86400000);
		INSERT INTO spans VALUES(74,0,1,'text','native',NULL,'x','{}',0); INSERT INTO chunks VALUES(74,0,0,0,'x','0000000000000000'); UPDATE docs SET active_version=74 WHERE id=1`)
	must(t, err)
	a := newTest(t, db)
	ctx, sc, find := reader(t, a, &User{ID: 1})
	o, err := a.contents(ctx, sc, find, ContentsIn{Document: "h00001"})
	must(t, err)
	V := o.Outline.Versions
	if d := sc.byH["h00001"]; d.N != 2 || day(d.Added) != day(1003*86400000) || len(V) != 2 || V[0].Version != 2 || !V[0].Current || V[0].Added != day(1003*86400000) || V[1].Added != day(1000*86400000) || V[1].Current {
		t.Error(d.N, day(d.Added), asJSON(t, V))
	}
}

func TestIsoDaysTakesNoLonger(t *testing.T) {
	s := strings.Repeat("5 may enter ", 20000)
	if got := isoDays(s + "31 March 2026"); !strings.HasSuffix(got, " 2026-03-31 ") || !strings.HasPrefix(got, "5 may enter 5 may") {
		t.Error(cut(got, 60))
	}
}
