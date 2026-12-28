package main

import (
	"database/sql"
	"slices"
	"strings"
	"testing"
)

// What the third review found, and what must not come back.

func TestFacts(t *testing.T) {
	t.Parallel()
	has := facts("Report 1987 pump EQ-7", "It took place on 2026-03-31 at machine EQ-1003, version 7.12.44, for 12-15 people. Paid on 4 May 2025. Price 640, share 12,50.")
	for w, want := range map[string]bool{"31": false, "1003": false, "44": false, "1987": false, "50": false, "eq-1003": true, "eq-7": true, "2026": true, "2026-03-31": true, "03-31": true, "2025-05-04": true, "05-04": true, "15": true, "640": true, "2025": true} {
		if (has[w] > 0) != want {
			t.Errorf("%s: %v", w, has[w])
		}
	}
	for a, b := range map[string]string{"on March 31, 2026 we": "2026-03-31", "৩১ মার্চ ২০২৬": "2026-03-31", "5 june": "06-05", "may 500": "may 500", "the 45 may": "45 may"} {
		if got := isoDays(a); !strings.Contains(got, b) {
			t.Errorf("%q: %q", a, got)
		}
	}
	for s, want := range map[string]int{"was -$250 now": 1, "was minus 250": 1, "was $-250": 1, "was (250)": 0, "was $250": 0, "list - 250": 0} {
		if got := signed(minusOnly, s)["250"]; got != want {
			t.Errorf("%q: %d", s, got)
		}
	}
}

func TestQuotationMarks(t *testing.T) {
	t.Parallel()
	for s, want := range map[string]string{"He said ‘the company’s profit was large’ today": "the company’s profit was large", "Es „ist ein großer Gewinn“ hier": "ist ein großer Gewinn", "said 'the shop's profit was large' to": "the shop's profit was large",
		"it doesn't matter and the dogs' tails": "", "a 5\" pipe and a 7\" pipe": "", `says "very large profits"`: "very large profits"} {
		got := ""
		if m := quoted.FindStringSubmatch(s); m != nil {
			got = strings.Join(m[1:], "")
		}
		if got != want {
			t.Errorf("%q: %q", s, got)
		}
	}
}

func TestSpellings(t *testing.T) {
	t.Parallel()
	for a, b := range map[string]string{"10kg": "10 kg", "১০কেজি": "10 কেজি", "1,200kg": "1200 kg", "EQ\u20101777": "EQ-1777", "\ufb01nance o\ufb03ce": "finance office", "invest\u200bment": "investment", "１２": "12"} {
		if x, y := terms(a), terms(b); !slices.Equal(x, y) {
			t.Errorf("%q %q: %v %v", a, b, x, y)
		}
	}
	for _, s := range []string{"a12", "12b34", "covid19", "eq-1003", "2x4y"} { // still codes
		if tokens(s)[0].kind != kCode {
			t.Error(s, tokens(s))
		}
	}
}

func TestTotals(t *testing.T) {
	t.Parallel()
	for s, want := range map[string]bool{"total amount": true, "total 2026": true, "মোট টাকা": true, "মোট": true, "grand total": true, "sum of all": true, "site total": true, "totally new": false, "summer": false, "মোটর": false, "dhaka": false} {
		if looksLikeTotal.MatchString(normText(s)) != want {
			t.Error(s)
		}
	}
	if asked("−500") == nil || !numbered([]string{"Site", "2023", "2024"}) || numbered([]string{"Dhaka", "2000"}) {
		t.Error("numbers")
	}
}

func TestShortcutsChangeNothing(t *testing.T) {
	L := []string{"", " ", "a", "a ", " a", "a  b", "a b", "a\tb", "Total", "sub-total: 5", "worker 17", "SUM of all", "মোট", "x\x02y", "ﬁ", "a\u200bb", "~", "\x7f", "Grand  Total", "summary", "tot al", "net totals"}
	for i := 0; i < 128; i++ {
		L = append(L, "a"+string(rune(i))+"b", string(rune(i)), string(rune(i))+"b")
	}
	for _, s := range L {
		o, _, _ := normMap(s)
		if normText(s) != string(o) {
			t.Fatalf("%q: %q instead of %q", s, normText(s), string(o))
		}
		if looksLikeTotal.MatchString(strings.ToLower(string(o))) && !maybeTotal(s) {
			t.Fatalf("%q is overlooked", s)
		}
	}
}

// What the fourth review found.
func TestDaysAreDays(t *testing.T) {
	for s, want := range map[string]string{"The room seats 20 marketing people.": "", "10 novels and 3 separate prizes": "", "12 junior desks": "", "At most 5 may enter": "", "৫ মেয়ে": "", "The fee of USD 1,200.25 may be charged": "",
		"Rule EQ-12 May only": "", "on 20 March.": "03-20", "10 November and 3 September": "11-10 09-03", "on 5 May.": "05-05", "৫ মে": "05-05", "5 may 2026": "2026-05-05", "10-12 March": "03-12", "March 12.5 million": "", "20 marketing and 21 March, 4 junior": "03-21", "Sept 4": "09-04"} {
		var got []string
		for _, x := range tokens(isoDays(s)) {
			if x.kind == kCode && len(x.t) >= 5 && x.t[0] < 'a' {
				got = append(got, x.t)
			}
		}
		if g := strings.Join(got, " "); g != want {
			t.Errorf("%q: %q instead of %q (%s)", s, g, want, isoDays(s))
		}
	}
	if s := "a 20 marketing b 5 may enter"; isoDays(s) != s {
		t.Errorf("changed: %q", isoDays(s))
	}
}
func TestCrossedOutAndRaised(t *testing.T) {
	const s = "The price is ~~900~~700 taka per crate. Emission of CO₂ was 12 m² and 10⁶ units, see Rule¹."
	for q, want := range map[string]bool{"price is 700 taka": true, "900": false, "price is ~~900~~700": true, "Emission of CO2 was 12 m2 and": true, "CO₂ was 12 m²": true, "106 units": false, "10⁶ units": true} {
		if k, x := findQuote(s, q); (k != "not_found") != want || k != "not_found" && !strings.Contains(s, x) {
			t.Errorf("%q: %s %q", q, k, x)
		}
	}
	if f := facts("", valid(s)); f["900"] > 0 || f["700"] == 0 || f["106"] > 0 {
		t.Error(f)
	}
}

// A name of a section that is used again, and a second section of the same document: nobody sees any part until all of it has been cut.
func TestSectionsHideEachOther(t *testing.T) {
	t.Parallel()
	db, dir := testDB(t)
	setup(t, db, 3, false)
	_, err := db.Exec(`INSERT INTO imports(collection,path,root,sha,step) VALUES(1,'report 1.txt','r','s','active'); INSERT INTO users(id,name) VALUES(9,'bob')`)
	must(t, err)
	iso := func(name string) {
		t.Helper()
		c := Change{Do: "isolate", Doc: "h00002", DocKey: "report 1.txt", Title: "report 1.txt", Coll: "c1"}
		must(t, isolate(db, &c, name, []string{"pages", "1"}, func() error { return change(db, dir+"/rights.log", c) }))
	}
	iso("Pay")
	_, err = db.Exec(`INSERT INTO versions(id,doc,n,sha,state) SELECT 77,id,1,'s','active' FROM docs WHERE doc_key LIKE '§%/Pay'; UPDATE docs SET active_version=77 WHERE doc_key LIKE '§%/Pay'; UPDATE sections SET seq='[]'; UPDATE imports SET step='active'`)
	must(t, err)
	var kid string
	must(t, db.QueryRow(`SELECT handle FROM docs WHERE doc_key LIKE '§%/Pay'`).Scan(&kid))
	must(t, change(db, dir+"/rights.log", Change{Do: "allow", User: "bob", Doc: kid, Op: "*"}))
	a := newTest(t, db)
	sees := func() bool { return scopeOf(t, a, &User{ID: 9}).byH[kid] != nil }
	if !sees() {
		t.Fatal("the right does not work")
	}
	iso("Other")
	if sees() {
		t.Fatal("a section stays open while another one of its document has not been cut out")
	}
	_, err = db.Exec(`UPDATE sections SET seq='[]'; UPDATE imports SET step='active'`)
	must(t, err)
	if !sees() {
		t.Fatal("it does not come back")
	}
	must(t, change(db, dir+"/rights.log", Change{Do: "rejoin", Doc: "h00002", Name: "Pay"}))
	iso("Pay")
	var state string
	var now sql.NullInt64
	must(t, db.QueryRow(`SELECT state,(SELECT active_version FROM docs WHERE handle=?) FROM versions WHERE id=77`, kid).Scan(&state, &now))
	if state != "sealed" || now.Valid {
		t.Fatal("the old text under this name can still be opened", state, now)
	}
}
