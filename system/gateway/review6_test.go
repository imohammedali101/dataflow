package main

import (
	"fmt"
	"slices"
	"strings"
	"testing"
	"time"

	"math/rand/v2"
)

// What the sixth independent review found.

func one() *rand.Rand { return rand.New(rand.NewPCG(1, 2)) }

// What may be found but not read, or the other way round, is not named in a list.
func TestListNamesOnlyWhatMayBeRead(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	for i, n := range []string{"open", "only found", "only read"} {
		addDoc(t, db, i+1, i+1, n, []string{"x"}, one())
	}
	_, err := db.Exec(mayAll + `; INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',1,'c',2,'search',1),('u',1,'c',3,'excerpt',1)`)
	must(t, err)
	a := newTest(t, db)
	ctx, sc, _ := reader(t, a, &User{ID: 1})
	if o := listDocs(found(ctx, sc), ""); o.Total != 1 || len(o.Documents) != 1 || o.Documents[0].Title != "open" {
		t.Error(asJSON(t, o))
	}
}

// Is a number still said of the same thing?
func TestStays(t *testing.T) {
	t.Parallel()
	for _, x := range []struct{ title, old, new, draft, want string }{
		{"Contract CT-7788.docx", "The rent of the hall is 500 taka per month.", "The rent of the hall is 500 taka per month, paid early.", "Under contract CT-7788 the rent is 500 taka.", "supported"},
		{"a", "Payment is due on 31 March 2026 at the office.", "Payment is due on 31 March 2026 at the main office.", "Payment is due on 31 March.", "supported"},
		{"a", "Payment is due on 5 March 2026 at the office.", "Payment is due on 5 March 2026 at the main office.", "It is due in 2026.", "supported"},
		{"a", "The rent is 500 taka per month.", "The monthly rent is 500 taka. The deposit is 900 taka per month of notice.", "The rent is 500.", "supported"},
		{"a", "The total price for all pumps is 500 taka.", "Total price for all pumps:\n500 taka", "The price is 500.", "supported"},
		{"a", "মাসিক ভাড়া ৫০০ টাকা।", "মাসিক ভাড়া ৫০০ টাকা, জামানত ৯০০ টাকা।", "ভাড়া ৫০০ টাকা।", "supported"},
		{"a", "hose | 530 | 480", "hose | 530 | 490", "The hose costs 530.", "supported"},
		{"a", "hose | 530 | 480", "hose | 480 | 530", "The hose costs 530.", "outdated"},
		{"a", "Item: hose | Price: 530 | Stock: 480", "Item: hose | Price: 480 | Stock: 530", "The hose costs 530.", "outdated"},
		{"a", "The hose costs 530.", "The hose costs 480, the pump 530.", "The hose costs 530.", "outdated"},
		{"a", "মাসিক ভাড়া ৫০০ টাকা।", "মাসিক ভাড়া ৯০০ টাকা, জামানত ৫০০ টাকা।", "ভাড়া ৫০০ টাকা।", "outdated"},
		{"a", "The rent is 500 taka for 12 months.", "The rent is 500 taka for 24 months.", "It runs 12 months.", "outdated"},
	} {
		db, _ := testDB(t)
		addDoc(t, db, 1, 1, x.title, []string{x.old}, one())
		_, err := db.Exec(mayAll)
		must(t, err)
		newVersion(t, db, 1, "A first line that says something else, also with the number 7.", x.new)
		a := newTest(t, db)
		ctx, sc, _ := reader(t, a, &User{ID: 1})
		o, err := a.check(ctx, sc, CheckIn{Answer: x.draft, IDs: []string{a.evID(1<<40+1, 0, 0)}})
		must(t, err)
		if slices.ContainsFunc(o.Claims, func(c Claim) bool { return c.Status != x.want }) || len(o.Claims) == 0 {
			t.Errorf("%s -> %s: %s", x.old, x.new, asJSON(t, o.Claims))
		}
	}
}

// A citation of a whole chapter is compared with the whole new version.
func TestChapterStays(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	T := []string{"Rules of the hall", "The rent of the hall is 500 taka.", "Delivery takes place within 30 days of signature by both.", "The deposit amounts to 900 taka and stays with the owner."}
	addDoc(t, db, 1, 1, "a", T, one())
	_, err := db.Exec(mayAll)
	must(t, err)
	newVersion(t, db, 1, append(T, "Annex: a new line.")...)
	a := newTest(t, db)
	ctx, sc, _ := reader(t, a, &User{ID: 1})
	o, err := a.check(ctx, sc, CheckIn{Answer: `The rent is 500, delivery within 30 days, deposit 900. "Delivery takes place within 30 days"`, IDs: []string{a.evID(1<<40+1, 0, 3)}})
	must(t, err)
	if o.Problems != 0 || len(o.Claims) != 4 {
		t.Error(asJSON(t, o))
	}
}

// Numbers in a sentence of the draft, and signs of the source.
func TestSignsAgain(t *testing.T) {
	t.Parallel()
	for _, x := range []struct {
		text, draft string
		problems    int
	}{
		{"The discount is 5% for all.", "There is a discount (5%) for all.", 0}, {"The contract was signed in 2024.", "The contract (2024) is signed.", 0},
		{"Item: A | Loss: (500)", "There was a loss (500).", 0}, {"Significant with p<.05 here.", "Significant, p < 0.05.", 0}, {"Significant with p<.05 here.", "It has 5 rooms.", 1},
		{"The value is ≤.5 here.", "The value is 0.5.", 0}, {"The value is ~.5 here.", "The value is 5.", 1}, {"Item: A | Change: 75–", "It changed by -75.", 0}, {"Item: A | Change: 75–", "It changed by 75.", 1},
		{"Item: A | Change: Tk 75-", "It changed by 75.", 1}, {"The rent is 500 taka", "Rent - 500 taka", 0}, {"The balance is -500 taka", "The balance is 500 taka", 1}, {"The balance is 500 taka", "The balance is -500 taka", 1},
	} {
		db, _ := testDB(t)
		addDoc(t, db, 1, 1, "d", []string{x.text}, one())
		_, err := db.Exec(mayAll)
		must(t, err)
		a := newTest(t, db)
		ctx, sc, _ := reader(t, a, &User{ID: 1})
		o, err := a.check(ctx, sc, CheckIn{Answer: x.draft, IDs: []string{a.evID(1<<40+1, 0, 0)}})
		must(t, err)
		if o.Problems != x.problems {
			t.Errorf("%s => %s: %s", x.text, x.draft, asJSON(t, o.Claims))
		}
	}
}

// The newest version counts, whatever came last. A later paper of the same name does not make an earlier one wrong.
func TestSuccessor(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	for i, x := range [][2]string{{"rules v1", "500"}, {"rules v2", "500"}, {"rules v3", "650"}, {"receipt 2025-01-05", "500"}, {"receipt 2025-02-05", "600"}} {
		addDoc(t, db, i+1, 1, x[0], []string{"The sum of this paper is " + x[1] + " taka."}, one())
	}
	const w = `'{"newer":"this","replaces":true,"because":"version number in the name"}'`
	_, err := db.Exec(mayAll + `; INSERT INTO links VALUES(2,1,0,0,'version_of',.9,` + w + `),(3,1,0,0,'version_of',.9,` + w + `),(3,2,0,0,'version_of',.9,` + w + `),(5,4,0,0,'version_of',.9,'{"newer":"this","because":"date in the name"}');
		UPDATE versions SET created=1000 WHERE doc=3; UPDATE versions SET created=2000 WHERE doc=1; UPDATE versions SET created=3000 WHERE doc=2`)
	must(t, err)
	a := newTest(t, db)
	ctx, sc, _ := reader(t, a, &User{ID: 1})
	for d, want := range map[int64]string{1: "outdated", 2: "outdated", 3: "supported", 4: "supported"} {
		draft := "The sum is 500 taka."
		if d == 3 {
			draft = "The sum is 650 taka."
		}
		o, err := a.check(ctx, sc, CheckIn{Answer: draft, IDs: []string{a.evID(1<<40+d, 0, 0)}})
		must(t, err)
		if o.Claims[0].Status != want || d < 3 && (len(o.Outdated) != 1 || o.Outdated[0].Doc != "h00003") || d == 4 && (len(o.Outdated) != 0 || len(o.Later) != 1 || o.Later[0].Doc != "h00005") {
			t.Error(d, asJSON(t, o))
		}
		if n := o.others(); len(n) != len(o.Outdated)+len(o.Later) {
			t.Error("the second lock does not hear of", len(o.Outdated)+len(o.Later)-len(n), "files")
		}
	}
}

// Every answer names the documents to the second lock that it names to the person, and those must be findable too.
func TestSecondLockHearsEverything(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	cells := `{"s":[0,1],"c":[["a","b"],["100","200"],["x","y"]],"n":[null,["",""],null]}`
	for i := 1; i <= 2; i++ {
		addDoc(t, db, i, 1, fmt.Sprint("d", i), []string{fmt.Sprint("x", i)}, one())
		addTable(t, db, i, fmt.Sprint(i), cells)
	}
	_, err := db.Exec(mayAll + `; INSERT INTO links VALUES(2,1,0,0,'changed_copy',.95,'{}')`)
	must(t, err)
	a := newTest(t, db)
	u := &User{ID: 1}
	ctx, sc, _ := reader(t, a, u)
	o, err := a.table(ctx, sc, sc.byH["h00001"], TableIn{Op: "sum", Column: "Cost", All: true})
	must(t, err)
	if d, _ := o.shown(); o.Total != 1 || !slices.Contains(d, "h00002") || !slices.Contains(o.others(), "h00002") {
		t.Error(d, asJSON(t, o))
	}
	_, err = db.Exec(`INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',1,'d',2,'search',0)`)
	must(t, err)
	for _, x := range []shows{FetchOut{Evidence: Evidence{ID: a.evID(1<<40+1, 0, 0), Document: "h00001"}, Newer: &Newer{Doc: "h00002"}}, RelOut{[]Rel{{Document: "h00002"}}, "h00001"}, QuoteOut{docs: []string{"h00002"}}, CheckOut{near: []string{"h00002"}}, *o} {
		if a.leaves(ctx, u, []string{"excerpt"}, x) == nil {
			t.Errorf("%T leaves", x)
		}
	}
	if err := a.leaves(ctx, u, []string{"excerpt"}, RelOut{of: "h00002"}); err != nil {
		t.Error("what was asked for need only be readable:", err)
	}
}

// Two days are two tables, also when nothing else differs; and a calculation with a file that may only be read is still a proof.
func TestTotalsOfTwoDays(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	cells := `{"s":[0,1],"c":[["a","b"],["100","200"],["x","y"]],"n":[null,["",""],null]}`
	for i := 1; i <= 2; i++ {
		addDoc(t, db, i, 1, fmt.Sprint("d", i), []string{fmt.Sprint("x", i)}, one())
		addTable(t, db, i, fmt.Sprint(i), cells)
	}
	_, err := db.Exec(`INSERT INTO users(id,name,token_hash) VALUES(1,'a',zeroblob(32)); INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',1,'c',1,'excerpt',1),('u',1,'d',2,'search',1); INSERT INTO links VALUES(2,1,0,0,'changed_copy',.95,'{"other_day":true}')`)
	must(t, err)
	a := newTest(t, db)
	ctx, sc, _ := reader(t, a, &User{ID: 1})
	o, err := a.table(ctx, sc, sc.byH["h00001"], TableIn{Op: "sum", Column: "Cost", All: true})
	must(t, err)
	if o.Value != "600" || !strings.Contains(o.Note, "counted twice") {
		t.Error(asJSON(t, o))
	}
	c, err := a.check(ctx, sc, CheckIn{Answer: "In total 600.", IDs: []string{a.calcs.keep(1, o)}})
	if err != nil || c.Problems != 0 {
		t.Error(asJSON(t, c), err)
	}
}

// 67 folders filled the page to the last letter, and the first document behind them stopped the program.
func TestContentsWhenThePageIsFull(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	_, err := db.Exec(mayAll)
	must(t, err)
	add := func(i int, dir string) {
		title := fmt.Sprintf("file %c%c.txt", 'a'+i%26, 'a'+i/26)
		addDoc(t, db, i, 1, title, []string{"x"}, one())
		_, err := db.Exec(`UPDATE docs SET doc_key='D:/x/'||?||? WHERE id=?`, dir, title, i)
		must(t, err)
		_, err = db.Exec(`INSERT INTO imports(collection,path,root,step) VALUES(1,'D:/x/'||?||?,'D:/x','active')`, dir, title)
		must(t, err)
	}
	add(1, "")
	for n := 2; n <= 90; n++ {
		add(n, fmt.Sprintf("folder %03d/", n))
		if n < 60 {
			continue
		}
		a := newTest(t, db)
		ctx, sc, find := reader(t, a, &User{ID: 1})
		in, dirs, items := ContentsIn{In: "c1"}, 0, map[string]bool{}
		for {
			o, err := a.contents(ctx, sc, find, in)
			must(t, err)
			dirs += len(o.Folders)
			for _, x := range o.Items {
				items[x.Document] = true
			}
			if in.After = o.Next; o.Next == "" {
				break
			}
		}
		if dirs != n-1 || len(items) != n {
			t.Error(n, dirs, len(items))
		}
	}
}

// Two folders that differ only in capital letters; a chapter that is longer than one citation; the day of a version behind a closed one.
func TestContentsSmallThings(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	T := []string{"Chapter one"}
	for range 10 {
		T = append(T, strings.Repeat("abcdefghi ", 100))
	}
	addDoc(t, db, 1, 1, "one.txt", T, one())
	addDoc(t, db, 2, 1, "two.txt", []string{"x"}, one())
	_, err := db.Exec(mayAll + `; UPDATE spans SET kind='heading' WHERE i=0; UPDATE docs SET doc_key='D:/x/Rent/one.txt' WHERE id=1; UPDATE docs SET doc_key='E:/y/rent/two.txt' WHERE id=2;
		INSERT INTO imports(collection,path,root,step) VALUES(1,'D:/x/Rent/one.txt','D:/x','active'),(1,'E:/y/rent/two.txt','E:/y','active');
		UPDATE versions SET created=1000*86400000,sha='s1',state='superseded' WHERE doc=2; INSERT INTO versions(id,doc,n,sha,state,created) VALUES(71,2,2,'s2','sealed',1001*86400000),(72,2,3,'s1','active',1002*86400000);
		INSERT INTO spans VALUES(72,0,1,'text','native',NULL,'x','{}',0); INSERT INTO chunks VALUES(72,0,0,0,'x','0000000000000000'); UPDATE docs SET active_version=72 WHERE id=2`)
	must(t, err)
	a := newTest(t, db)
	ctx, sc, find := reader(t, a, &User{ID: 1})
	for in, want := range map[string]int{"c1/Rent": 1, "c1/rent": 1, "c1/RENT": 2} {
		if o, err := a.contents(ctx, sc, find, ContentsIn{In: in}); err != nil || o.Documents != want {
			t.Error(in, o.Documents, err)
		}
	}
	o, err := a.contents(ctx, sc, find, ContentsIn{Document: "h00001"})
	must(t, err)
	if !o.Outline.Headings[0].More {
		t.Error("nothing says that the chapter goes on")
	}
	if d := sc.byH["h00002"]; d.N != 1 || day(d.Added) != day(1000*86400000) {
		t.Error(d.N, day(d.Added), "tell of a closed version")
	}
}

// The time of an answer must not tell how many closed documents are connected with an open one.
func TestHiddenLinksCostNothing(t *testing.T) {
	db, _ := testDB(t)
	addDoc(t, db, 1, 1, "Contract CT-1.docx", []string{"The rent is 500 taka."}, one())
	_, err := db.Exec(mayAll + `; WITH RECURSIVE n(i) AS(SELECT 10 UNION ALL SELECT i+1 FROM n WHERE i<1009) INSERT INTO links SELECT i,1,0,0,'references',.98,'{"code":"CT-1","direction":"this document cites the other"}' FROM n`)
	must(t, err)
	a := newTest(t, db)
	ctx, sc, _ := reader(t, a, &User{ID: 1})
	best := time.Hour
	for range 50 {
		s := time.Now()
		L, err := a.links(ctx, sc, 1)
		must(t, err)
		if len(L) != 0 {
			t.Fatal(len(L))
		}
		best = min(best, time.Since(s))
	}
	if t.Log(best); best > 2*time.Millisecond {
		t.Error("1000 closed connections take", best)
	}
}
