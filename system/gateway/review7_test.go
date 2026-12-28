package main

import (
	"context"
	"database/sql"
	"encoding/json"
	"fmt"
	"maps"
	"math/rand/v2"
	"net/http"
	"regexp"
	"slices"
	"strings"
	"testing"
	"time"

	"github.com/modelcontextprotocol/go-sdk/mcp"
)

// What the seventh independent review found. Most of these tests are the reviewer's own.

type vcase struct {
	name     string
	old, new []string // new nil: only one version
	draft    string
	want     string // status of the first claim
}

func r7verdict(t *testing.T, title string, old, new []string, draft string) *CheckOut {
	db, _ := testDB(t)
	addDoc(t, db, 1, 1, title, old, one())
	_, err := db.Exec(mayAll)
	must(t, err)
	if new != nil {
		newVersion(t, db, 1, new...)
	}
	a := newTest(t, db)
	ctx, sc, _ := reader(t, a, &User{ID: 1})
	o, err := a.check(ctx, sc, CheckIn{Answer: draft, IDs: []string{a.evID(1<<40+1, 0, len(old)-1)}})
	must(t, err)
	return o
}
func r7run(t *testing.T, C []vcase) {
	for _, x := range C {
		o := r7verdict(t, "paper.docx", x.old, x.new, x.draft)
		var got []string
		bad := len(o.Claims) == 0 && x.want != "none"
		for _, c := range o.Claims {
			got = append(got, c.Text+"="+c.Status)
			bad = bad || c.Status != x.want
		}
		m := "ok   "
		if bad {
			m = "WRONG"
			t.Fail()
		}
		t.Logf("%s %-34s draft %q -> %v (want %s)", m, x.name, x.draft, got, x.want)
	}
}
func s(x ...string) []string { return x }

// a number that the old text says of two things, one of which has changed
func TestR7TwiceTheSameNumber(t *testing.T) {
	t.Parallel()
	r7run(t, []vcase{
		{"control once", s("Delivery takes place within 30 days."), s("Delivery takes place within 45 days."), "Delivery takes place within 30 days.", "outdated"},
		{"30 days twice, one paragraph", s("Payment is due within 30 days. Delivery takes place within 30 days."), s("Payment is due within 30 days. Delivery takes place within 45 days."), "Delivery takes place within 30 days.", "outdated"},
		{"30 days twice, two paragraphs", s("Payment is due within 30 days of the invoice.", "Delivery takes place within 30 days of signature."), s("Payment is due within 30 days of the invoice.", "Delivery takes place within 45 days of signature."), "Delivery takes place within 30 days.", "outdated"},
		{"rent and deposit", s("The monthly rent is 5,000 taka. The deposit is 5,000 taka."), s("The monthly rent is 6,500 taka. The deposit is 5,000 taka."), "The monthly rent is 5,000 taka.", "outdated"},
		{"bangla rent and deposit", s("মাসিক ভাড়া ৫,০০০ টাকা। জামানত ৫,০০০ টাকা।"), s("মাসিক ভাড়া ৬,৫০০ টাকা। জামানত ৫,০০০ টাকা।"), "মাসিক ভাড়া ৫,০০০ টাকা।", "outdated"},
		{"price list, two items cost 530", s("Item | Price", "hose | 530", "belt | 530", "pump | 900"), s("Item | Price", "hose | 560", "belt | 530", "pump | 900"), "The hose costs 530.", "outdated"},
		{"price list, unchanged item", s("Item | Price", "hose | 530", "belt | 530", "pump | 900"), s("Item | Price", "hose | 560", "belt | 530", "pump | 900"), "The belt costs 530.", "supported"},
	})
}

func TestR7Outdated(t *testing.T) {
	t.Parallel()
	r7run(t, []vcase{
		{"months become weeks", s("The notice period is 3 months."), s("The notice period is 3 weeks."), "The notice period is 3 months.", "outdated"},
		{"taka become dollars", s("The price is 500 taka."), s("The price is 500 USD."), "The price is 500 taka.", "outdated"},
	})
}

func TestR7StaysTrue(t *testing.T) {
	t.Parallel()
	r7run(t, []vcase{
		{"a serial column put in front", s("Item | Price | Stock", "hose | 530 | 40", "pump | 900 | 12"), s("SL | Item | Price | Stock", "1 | hose | 530 | 40", "2 | pump | 900 | 12"), "40 hoses are in stock.", "supported"},
		{"a column put between", s("Item | Price | Stock", "hose | 530 | 40", "pump | 900 | 12"), s("Item | VAT | Price | Stock", "hose | 15 | 530 | 40", "pump | 15 | 900 | 12"), "The hose costs 530.", "supported"},
		{"two columns change places", s("Item | Stock | Price", "hose | 40 | 530", "pump | 12 | 900"), s("Item | Price | Stock", "hose | 530 | 40", "pump | 900 | 12"), "The hose costs 530.", "supported"},
		{"other cells of the row change", s("Item | Price | Stock | Day", "hose | 530 | 40 | 2026-01-05", "belt | 210 | 40 | 2026-01-05"), s("Item | Price | Stock | Day", "hose | 530 | 35 | 2026-01-09", "belt | 210 | 40 | 2026-01-05"), "The hose costs 530.", "supported"},
		{"control: row the same, one added", s("Item | Price | Stock | Day", "hose | 530 | 40 | 2026-01-05", "belt | 210 | 40 | 2026-01-05"), s("Item | Price | Stock | Day", "clip | 20 | 7 | 2026-01-09", "hose | 530 | 40 | 2026-01-05", "belt | 210 | 40 | 2026-01-05"), "The hose costs 530.", "supported"},
		{"lines broken elsewhere", s("The rent of the hall is 500 taka per month payable in advance.", "The deposit for the hall is 900 taka payable in advance by the tenant."), s("The rent of the hall is", "500 taka per month payable in advance.", "The deposit for the hall is 900 taka payable in advance by the tenant."), "The rent is 500 taka.", "supported"},
		{"two sentences become one", s("The rent is 500 taka per month. The deposit is 900 taka."), s("The tenant pays a rent of 500 taka per month and a deposit of 900 taka."), "The rent is 500 taka, the deposit 900 taka.", "supported"},
		{"table becomes sentence", s("Item | Price", "hose | 530", "pump | 900"), s("The hose costs 530 taka.", "The pump costs 900 taka."), "The hose costs 530.", "supported"},
	})
}

func TestR7OrdinaryWritings(t *testing.T) {
	t.Parallel()
	r7run(t, []vcase{
		{"control words", s("The lease ends on 31 March 2026."), nil, "The lease ends on 31 March 2026.", "supported"},
		{"31/03/2026", s("The lease ends on 31/03/2026."), nil, "The lease ends on 31 March 2026.", "supported"},
		{"31.03.2026", s("The lease ends on 31.03.2026."), nil, "The lease ends on 31 March 2026.", "supported"},
		{"bangla digits 31/03/2026", s("চুক্তি ৩১/০৩/২০২৬ তারিখে শেষ হয়।"), nil, "The contract ends on 31 March 2026.", "supported"},
		{"31-Mar-2026", s("Invoice | 31-Mar-2026 | paid"), nil, "It was paid on 31 March 2026.", "supported"},
		{"bangla ordinal", s("চুক্তি ৩১শে মার্চ ২০২৬ তারিখে শেষ হয়।"), nil, "চুক্তি ৩১ মার্চ ২০২৬ তারিখে শেষ হয়।", "supported"},
		{"bangla month to english", s("চুক্তি ৩১ মার্চ ২০২৬ তারিখে শেষ হয়।"), nil, "The contract ends on 31 March 2026.", "supported"},
		{"iso source, slashes draft", s("Day | 2026-03-31"), nil, "The day is 31/03/2026.", "supported"},
		{"Tk 500", s("The fee is Tk 500 only."), nil, "The fee is 500 taka.", "supported"},
		{"Tk.500", s("The fee is Tk.500/- only."), nil, "The fee is 500 taka.", "supported"},
		{"Tk.1,250", s("The fee is Tk.1,250/- only."), nil, "The fee is 1,250 taka.", "supported"},
		{"Tk.1,250 is not 250", s("The fee is Tk.1,250/- only."), nil, "The fee is 250 taka.", "not_found"},
		{"Tk.12,500 draft same writing", s("The fee is Tk. 12,500 only."), nil, "The fee is Tk.12,500.", "supported"},
		{"BDT1,250", s("The fee is BDT1,250 only."), nil, "The fee is 1,250 taka.", "supported"},
		{"USD1,250 is not 250", s("The fee is USD1,250 only."), nil, "The fee is 250 dollars.", "not_found"},
		{"Rs.500", s("The fee is Rs.500 only."), nil, "The fee is 500 rupees.", "supported"},
		{"10 to 15 days", s("It takes 10 to 15 days."), nil, "It takes 10-15 days.", "supported"},
		{"10-15 days", s("It takes 10-15 days."), nil, "It takes 10 to 15 days.", "supported"},
		{"footnote marks", s("The rent is 500 taka."), nil, "The rent is 500 taka [1].", "supported"},
		{"quoted file name", s("The rent is 500 taka."), nil, `The rent is 500 taka. (Source: “paper.docx”)`, "supported"},
		{"5 lakh", s("The loan is 5 lakh taka."), nil, "The loan is 500,000 taka.", "supported"},
		{"200/-", s("Fee: 200/- per head"), nil, "The fee is 200 taka.", "supported"},
	})
}

func TestR7OldVersionOfReplacedFile(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	addDoc(t, db, 1, 1, "contract v1.docx", []string{"The total price is 500 taka for all pumps."}, one())
	addDoc(t, db, 2, 1, "contract v2.docx", []string{"The total price is 650 taka for all pumps."}, one())
	_, err := db.Exec(mayAll + `; INSERT INTO links VALUES(2,1,0,0,'version_of',.9,'{"newer":"this","replaces":true,"because":"version number in the name"}')`)
	must(t, err)
	newVersion(t, db, 1, "Preface.", "The total price is 500 taka for all pumps.")
	a := newTest(t, db)
	ctx, sc, _ := reader(t, a, &User{ID: 1})
	for name, id := range map[string]string{"its present version": a.evID(2<<40+1, 1, 1), "its older version  ": a.evID(1<<40+1, 0, 0)} {
		o, err := a.check(ctx, sc, CheckIn{Answer: "The price is 500 taka.", IDs: []string{id}})
		must(t, err)
		t.Log("citing", name, "->", o.Claims[0].Status, "problems", o.Problems, "newer named:", func() (n []string) {
			for _, x := range o.Outdated {
				n = append(n, x.Title+"|"+x.Note)
			}
			return
		}())
		if o.Claims[0].Status != "outdated" {
			t.Errorf("citing %s: %s", name, o.Claims[0].Status)
		}
	}
}

type r7call func(name string, args map[string]any) (out string, bytes int, took time.Duration)

func r7client(t *testing.T, a *App, u *User) r7call {
	t.Helper()
	a.lim.rate = 100000
	ctx := context.WithValue(context.Background(), ctxKey{}, u)
	x, y := mcp.NewInMemoryTransports()
	_, err := a.server().Connect(ctx, x, nil)
	must(t, err)
	c, err := mcp.NewClient(&mcp.Implementation{Name: "t", Version: "1"}, nil).Connect(ctx, y, nil)
	must(t, err)
	t.Cleanup(func() { c.Close() })
	return func(name string, args map[string]any) (string, int, time.Duration) {
		s := time.Now()
		r, err := c.CallTool(ctx, &mcp.CallToolParams{Name: name, Arguments: args})
		d := time.Since(s)
		if err != nil {
			return "ERR " + err.Error(), 0, d
		}
		b, _ := json.Marshal(r)
		p := ""
		if len(r.Content) > 0 {
			if q, ok := r.Content[0].(*mcp.TextContent); ok {
				p = q.Text
			}
		}
		return p, len(b), d
	}
}
func r7exec(t *testing.T, db *sql.DB, q string, a ...any) {
	t.Helper()
	_, err := db.Exec(q, a...)
	must(t, err)
}

func TestR7TimeOfClosedLinks(t *testing.T) {
	var A []r7call
	N := []int{0, 1000}
	var IDs []string
	for _, n := range N {
		db, _ := testDB(t)
		var T []string
		for i := range 60 {
			T = append(T, fmt.Sprintf("Clause %d: the seller brings %d pumps.", i, 100+i))
		}
		addDoc(t, db, 1, 1, "Contract CT-1.docx", T, one())
		r7exec(t, db, mayAll+`; INSERT INTO collections(id,name) VALUES(9,'closed')`)
		if n > 0 {
			r7exec(t, db, `WITH RECURSIVE n(i) AS(SELECT 10 UNION ALL SELECT i+1 FROM n WHERE i<?) INSERT INTO docs(id,handle,collection,title,doc_key,active_version) SELECT i,'x'||i,9,'closed','k'||i,NULL FROM n`, n+9)
			r7exec(t, db, `WITH RECURSIVE n(i) AS(SELECT 10 UNION ALL SELECT i+1 FROM n WHERE i<?) INSERT INTO links SELECT i,1,0,0,'references',.98,'{"code":"CT-1","direction":"this document cites the other"}' FROM n`, n+9)
		}
		a := newTest(t, db)
		if IDs == nil {
			for i := range 60 {
				IDs = append(IDs, a.evID(1<<40+1, i, i))
			}
		}
		A = append(A, r7client(t, a, &User{ID: 1}))
	}
	took := make([][]time.Duration, len(N))
	var same string
	for r := range 60 {
		for k, f := range A {
			o, _, d := f("check_answer", map[string]any{"answer": "The seller brings 100 pumps.", "evidence_ids": IDs})
			if r == 0 && k == 0 {
				same = o
			}
			if o != same {
				t.Fatal("the answers differ", o, same)
			}
			took[k] = append(took[k], d)
		}
	}
	for k, n := range N {
		slices.Sort(took[k])
		t.Logf("%5d closed letters cite the open contract: check_answer with 60 citations: fastest %v, median %v, 90%% %v", n, took[k][0], took[k][30], took[k][54])
	}
	for k := range N[1:] {
		if d := took[k+1][30] - took[0][30]; d > 5*time.Millisecond {
			t.Error(N[k+1], "closed letters cost", d)
		}
	}
}

func TestR7TimeOfTotals(t *testing.T) {
	var A []r7call
	N := []int{0, 30} // the importer keeps at most 30 closed ones of a kind and collection
	for _, n := range N {
		db, _ := testDB(t)
		for i := 1; i <= 365; i++ {
			addDoc(t, db, i, 1, fmt.Sprintf("register %d.csv", i), []string{fmt.Sprint("x", i)}, one())
			addTable(t, db, i, fmt.Sprint(i), fmt.Sprintf(`{"s":[0,1],"c":[["a","b"],["100","%d"],["x","y"]],"n":[null,["",""],null]}`, i))
		}
		r7exec(t, db, mayAll)
		if n > 0 {
			r7exec(t, db, `WITH RECURSIVE n(i) AS(SELECT 1000 UNION ALL SELECT i+1 FROM n WHERE i<?) INSERT INTO links SELECT d.id,i,0,0,'near_duplicate',.8,'{"text_overlap":0.8}' FROM n,docs d WHERE d.id<=365`, n+999)
		}
		A = append(A, r7client(t, newTest(t, db), &User{ID: 1}))
	}
	took := make([][]time.Duration, len(N))
	for range 60 {
		for k, f := range A {
			o, _, d := f("table_query", map[string]any{"document": "h00001", "op": "sum", "column": "Cost", "all_files_with_same_columns": true})
			if !strings.Contains(o, `"value":"103295"`) {
				t.Fatal(o)
			}
			took[k] = append(took[k], d)
		}
	}
	for k, n := range N {
		slices.Sort(took[k])
		t.Logf("%4d closed near copies of each: fastest %v, median %v", n, took[k][0], took[k][30])
	}
	for k := range N[1:] {
		if d := took[k+1][30] - took[0][30]; d > 5*time.Millisecond {
			t.Error(N[k+1], "closed copies cost", d)
		}
	}
}

func TestR7Totals(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	put := func(i int, title, cells string) {
		addDoc(t, db, i, 1, title, []string{fmt.Sprint("x", i)}, one())
		addTable(t, db, i, fmt.Sprint(i), cells)
	}
	put(1, "Price list v1.xlsx", `{"s":[0,1],"c":[["pipe","hose"],["100","200"],["x","y"]],"n":[null,["",""],null]}`)
	put(2, "Price list v2.xlsx", `{"s":[0,1],"c":[["pipe","hose"],["110","230"],["x","y"]],"n":[null,["",""],null]}`)
	put(3, "bills", `{"s":[0,1,2],"c":[["a","b","c"],["100","200","400"],["Paid","","Open"]],"n":[null,["","",""],null]}`)
	r7exec(t, db, mayAll+`; UPDATE tabs SET sig=x'03' WHERE version=(1<<40)+3`)
	W := []string{"Total Dhaka", "Subtotal Dhaka", "ঢাকা মোট", "মোট ঢাকা", "Dhaka total", "Total (Tk)", "Total Amount", "G. Total", "Grand Total", "Carried forward", "Total stock", "উপমোট", "সর্বমোট", "Total: Dhaka", "Totals", "Total expenses", "Total Dhaka Division", "মোট বিক্রয়", "মোট টাকা", "In total", "Sub Total", "TOTAL"}
	for i, w := range W {
		k := 10 + i
		put(k, fmt.Sprint("s", k), fmt.Sprintf(`{"s":[0,1,2],"c":[["a","b","%s"],["100","200","300"],["x","y",""]],"n":[null,["","",""],null]}`, w))
		r7exec(t, db, `UPDATE tabs SET sig=? WHERE version=?`, fmt.Sprint("q", k), int64(1<<40)+int64(k))
	}
	a := newTest(t, db)
	f := r7client(t, a, &User{ID: 1})
	ask := func(d string, in map[string]any) string {
		in["document"] = d
		o, _, _ := f("table_query", in)
		return o
	}
	o := ask("h00003", map[string]any{"op": "sum", "column": "Cost", "filters": []any{map[string]any{"column": "Day", "op": "ne", "value": "Paid"}}})
	t.Log("ne Paid, one state is empty:", o)
	if !strings.Contains(o, `"value":"600"`) {
		t.Error("the row without a state is lost")
	}
	for i, w := range W {
		o := ask(fmt.Sprintf("h%05d", 10+i), map[string]any{"op": "sum", "column": "Cost"})
		if !strings.Contains(o, "totals") {
			t.Error("no warning:", w)
		}
	}
}

func TestR7RoundedAverage(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	addDoc(t, db, 1, 1, "prices", []string{"x"}, one())
	addTable(t, db, 1, "1", `{"s":[0,1,2],"c":[["a","b","c"],["100","200","701"],["x","y","z"]],"n":[null,["","",""],null]}`)
	r7exec(t, db, mayAll)
	f := r7client(t, newTest(t, db), &User{ID: 1})
	o, _, _ := f("table_query", map[string]any{"document": "h00001", "op": "avg", "column": "Cost"})
	var x TableOut
	must(t, json.Unmarshal([]byte(o), &x))
	for _, d := range []string{"The average is 333.67 taka.", "The average is " + x.Value + " taka."} {
		o, _, _ := f("check_answer", map[string]any{"answer": d, "evidence_ids": []string{x.Calc}})
		t.Log("value", x.Value, "|", d, "|", o)
		if strings.Contains(o, "not_found") {
			t.Error("a rounded average is not_found")
		}
	}
}

func TestR7QuotedTitle(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	addDoc(t, db, 1, 1, "Rent agreement New Market.docx", []string{"The rent is 500 taka."}, one())
	r7exec(t, db, mayAll)
	a := newTest(t, db)
	f := r7client(t, a, &User{ID: 1})
	for _, d := range []string{`According to "Rent agreement New Market.docx" the rent is 500 taka.`, `According to “Rent agreement New Market” the rent is 500 taka.`} {
		o, _, _ := f("check_answer", map[string]any{"answer": d, "evidence_ids": []string{a.evID(1<<40+1, 0, 0)}})
		t.Log(o)
		if strings.Contains(o, "not_found") {
			t.Error("the title of the cited document is not_found")
		}
	}
}

func TestR7Sizes(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	bn := func(n int) string {
		return string([]rune(strings.Repeat("বিক্রেতা চুক্তি অনুযায়ী সকল যন্ত্রাংশ সময়মতো সরবরাহ করিবেন এবং ", n/60+1))[:n])
	}
	var T []string
	for i := range 60 {
		T = append(T, fmt.Sprintf("ধারা %d। %s", i, bn(790)))
	}
	addDoc(t, db, 1, 1, "chukti.docx", T, one())
	N := slices.Clone(T)
	N[59] = "ধারা ৫৯। বাতিল।"
	newVersion(t, db, 1, N...)
	addDoc(t, db, 2, 1, "survey.xlsx", []string{"x"}, one())
	addTable(t, db, 2, "2", `{"s":[0],"c":[["a"],["1"]],"n":[null,[""]]}`)
	var c []string
	for i := range 100 {
		c = append(c, fmt.Sprintf("প্রশ্ন %d: %s", i, bn(150)))
	}
	r7exec(t, db, `UPDATE tabs SET cols=? WHERE version=(1<<40)+2`, asJSON(t, c))
	T = nil
	for i := range 40 {
		T = append(T, fmt.Sprintf("%d | %s", i, bn(2500)))
	}
	addDoc(t, db, 3, 1, "complaints.xlsx", T, one())
	r7exec(t, db, mayAll+`; UPDATE spans SET kind='row' WHERE version=(1<<40)+3`)
	a := newTest(t, db)
	f := r7client(t, a, &User{ID: 1})
	say := func(what, tool string, in map[string]any) {
		o, n, d := f(tool, in)
		m := ""
		if len(o) > 50000 {
			m = "TOO LONG"
			t.Fail()
		}
		t.Logf("%-60s %7d bytes of JSON, %7d on the wire, %v %s", what, len(o), n, d, m)
	}
	for _, k := range []int{10, 20, 60} {
		var ids []string
		for i := range k {
			ids = append(ids, a.evID(1<<40+1, i, i))
		}
		say(fmt.Sprint("check_answer, ", k, " citations of an older Bangla version"), "check_answer", map[string]any{"answer": "ধারা ৫", "evidence_ids": ids})
	}
	say("table_query describe, 100 long questions as columns", "table_query", map[string]any{"document": "h00002", "op": "describe"})
	say("table_query count, the same", "table_query", map[string]any{"document": "h00002", "op": "count"})
	say("fetch one row of 2,500 letters", "fetch", map[string]any{"evidence_id": a.evID(1<<40+3, 20, 20)})
	say("fetch context 10 of rows of 2,500 letters", "fetch", map[string]any{"evidence_id": a.evID(1<<40+3, 20, 20), "context": 10})
}

func TestR7SlowRegister(t *testing.T) {
	db, _ := testDB(t)
	addDoc(t, db, 1, 1, "stock.csv", []string{"x"}, one())
	r7exec(t, db, mayAll)
	const rows = 14000
	line := func(v, j int) string {
		q := j % 977
		if v == 2 && j%50 == 0 {
			q++
		}
		return fmt.Sprintf("2025-%02d-%02d | item %c%c%c steel | store %d | %d | %d", 1+j%12, 1+j%28, 'a'+j%26, 'a'+j/26%26, 'a'+j/676%26, j%9, q, j*7)
	}
	for v := 1; v <= 2; v++ {
		if v == 2 {
			newVersion(t, db, 1, "x")
		}
		ver := int64(v)<<40 + 1
		r7exec(t, db, `DELETE FROM spans WHERE version=?1`, ver)
		r7exec(t, db, `DELETE FROM chunks WHERE version=?1`, ver)
		for i := 0; i < rows; i += 500 {
			var S, C []string
			for j := i; j < i+500; j++ {
				S = append(S, fmt.Sprintf(`(%d,%d,1,'row','native',NULL,'%s','{"line":%d}',0)`, ver, j, line(v, j), j))
				if j%10 == 0 {
					var b strings.Builder
					for q := j; q < j+10; q++ {
						b.WriteString(line(v, q) + "\n")
					}
					C = append(C, fmt.Sprintf(`(%d,%d,%d,%d,'%s',x'%032x')`, ver, j/10, j, j+9, b.String(), j))
				}
			}
			r7exec(t, db, `INSERT INTO spans VALUES`+strings.Join(S, ","))
			r7exec(t, db, `INSERT INTO chunks VALUES`+strings.Join(C, ","))
		}
	}
	a := newTest(t, db)
	f := r7client(t, a, &User{ID: 1})
	say := func(what, tool string, in map[string]any) string {
		o, _, d := f(tool, in)
		m := ""
		if d > time.Second {
			m = "OVER 1 s"
			t.Fail()
		}
		t.Logf("%-60s %v %s %s", what, d, m, cut(o, 160))
		return o
	}
	id := func(v int64, i int) string { return a.evID(v<<40+1, i, i+9) }
	say("fetch, present version", "fetch", map[string]any{"evidence_id": id(2, 100)})
	say("fetch, older version", "fetch", map[string]any{"evidence_id": id(1, 100)})
	say("verify_quote, older version", "verify_quote", map[string]any{"evidence_id": id(1, 100), "quote": "store 1"})
	say("check_answer, one old citation, one number", "check_answer", map[string]any{"answer": fmt.Sprintf("The value is %d.", 101*7), "evidence_ids": []string{id(1, 100)}})
	for _, k := range []int{5, 10, 20} {
		var ids []string
		var b strings.Builder
		for i := range k {
			ids = append(ids, id(1, 1000+i*10))
			for j := range 5 {
				fmt.Fprintf(&b, "In row %c the value is %d. ", 'a'+j, (1000+i*10+j)*7)
			}
		}
		say(fmt.Sprintf("check_answer, %d old citations, %d numbers", k, 5*k), "check_answer", map[string]any{"answer": b.String(), "evidence_ids": ids})
	}
	r7exec(t, db, `UPDATE versions SET sha='same' WHERE doc=1`)
	var ids []string
	for i := range 20 {
		ids = append(ids, id(1, 1001+i*50))
	}
	say("the file was only read once more: 20 citations", "check_answer", map[string]any{"answer": "The value is 7014.", "evidence_ids": ids})
}

func TestR7ClosedTwins(t *testing.T) {
	t.Parallel()
	rid := regexp.MustCompile(`calc-[a-z0-9]+|"as_of":"[^"]*"`)
	var got [2]map[string]string
	for k, hidden := range []bool{false, true} {
		db, _ := testDB(t)
		texts := map[int][]string{1: {"Contract CT-7788", "The rent is 500 taka per month for the hall."}, 2: {"The letter speaks of CT-7788 and 500 taka."}, 3: {"Price of hose 530 today."}}
		for i := 1; i <= 3; i++ {
			addDoc(t, db, i, 1, fmt.Sprintf("paper %c v1.docx", 'a'+i), texts[i], one())
			addTable(t, db, i, fmt.Sprint(i), fmt.Sprintf(`{"s":[0],"c":[["a"],["%d00"],["2"]],"n":[null,[""],null]}`, i))
		}
		r7exec(t, db, mayAll)
		newVersion(t, db, 1, "Contract CT-7788", "The rent is 500 taka per month for the big hall.")
		if hidden { // 11: other collection; 12: found, not read; 13: read, not found; 14: restricted in the open collection; 15: deleted
			for i := 11; i <= 15; i++ {
				c := 1
				if i == 11 {
					c = 2
				}
				addDoc(t, db, i, c, fmt.Sprintf("paper b v%d.docx", i-9), []string{"Contract CT-7788", "The rent is 777 taka per month for the hall."}, one())
				addTable(t, db, i, fmt.Sprint(i), `{"s":[0],"c":[["a"],["777"],["2"]],"n":[null,[""],null]}`)
				for d := 1; d <= 3; d++ {
					for _, ty := range []string{"version_of", "changed_copy", "conflicts_with", "references", "translation_of", "joins_table"} {
						r7exec(t, db, `INSERT INTO links VALUES(?,?,0,0,?,.99,'{"newer":"this","replaces":true,"because":"version number in the name","this":"777","other":"500","code":"CT-7788","direction":"this document cites the other"}')`, i, d, ty)
					}
				}
			}
			r7exec(t, db, `INSERT INTO links VALUES(12,13,0,0,'version_of',.99,'{"newer":"this","replaces":true}'); INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',1,'d',12,'excerpt',0),('u',1,'d',13,'search',0); UPDATE docs SET restricted=1 WHERE id=14; UPDATE docs SET deleted=1 WHERE id=15`)
		}
		a := newTest(t, db)
		f := r7client(t, a, &User{ID: 1})
		a.hc, a.brain = &http.Client{}, "http://127.0.0.1:1"
		M := map[string]string{}
		calc := ""
		ask := func(n, tool string, in map[string]any) string {
			o, _, _ := f(tool, in)
			M[n] = rid.ReplaceAllString(o, "*")
			return o
		}
		for v := int64(1); v <= 2; v++ {
			for _, i := range []int64{1, 2, 3, 11, 12, 13, 14, 15} {
				id := a.evID(v<<40+i, 0, 1)
				if i == 13 && hidden { // may be read by somebody who has its citation: not part of the comparison, but it must not name others
					o, _, _ := f("fetch", map[string]any{"evidence_id": id})
					t.Log("a document that may only be read:", o)
					o, _, _ = f("related", map[string]any{"document": "h00013"})
					t.Log("related of it:", o)
					o, _, _ = f("contents", map[string]any{"document": "h00013"})
					t.Log("contents of it:", o)
					o, _, _ = f("table_query", map[string]any{"document": "h00013", "op": "sum", "column": "Cost", "all_files_with_same_columns": true})
					t.Log("table of it:", o)
					continue
				} else if i == 13 {
					continue
				}
				ask(fmt.Sprint("fetch ", v, i), "fetch", map[string]any{"evidence_id": id, "context": 1})
				ask(fmt.Sprint("quote ", v, i), "verify_quote", map[string]any{"evidence_id": id, "quote": "The rent is 777 taka"})
				ask(fmt.Sprint("check ", v, i), "check_answer", map[string]any{"answer": `The rent is 500 or 777 taka under CT-7788, 530. "The rent is 777 taka per month"`, "evidence_ids": []string{id}})
			}
		}
		for _, h := range []string{"h00001", "h00002", "h00003", "h00011", "h00012", "h00014", "h00015", "h99999"} {
			ask("related "+h, "related", map[string]any{"document": h})
			ask("outline "+h, "contents", map[string]any{"document": h})
			for _, all := range []bool{false, true} {
				o := ask(fmt.Sprint("table ", h, all), "table_query", map[string]any{"document": h, "op": "sum", "column": "Cost", "all_files_with_same_columns": all})
				if m := regexp.MustCompile(`calc-[a-z0-9]+`).FindString(o); m != "" && all {
					calc = m
				}
			}
			ask("wrong column "+h, "table_query", map[string]any{"document": h, "op": "sum", "column": "nothing"})
		}
		ask("calc", "check_answer", map[string]any{"answer": "In all 600.", "evidence_ids": []string{calc}})
		for _, q := range []string{"rent of the hall", "CT-7788", "777", "hose price"} {
			ask("search "+q, "search", map[string]any{"query": q})
		}
		ask("map", "contents", map[string]any{})
		ask("map c1", "contents", map[string]any{"in": "c1"})
		ask("map name", "contents", map[string]any{"name_contains": "paper b"})
		ask("list", "list_documents", map[string]any{})
		got[k] = M
		var lk *string
		must(t, db.QueryRow(`SELECT locked FROM state`).Scan(&lk))
		if lk != nil {
			t.Error("locked:", *lk)
		}
	}
	n := 0
	for k, x := range got[0] {
		if n++; got[1][k] != x {
			t.Errorf("%s differs:\n without %s\n with    %s", k, x, got[1][k])
		}
	}
	for _, k := range []string{"check 1 1", "fetch 1 11", "search rent of the hall", "search 777", "search CT-7788", "calc", "related h00001", "map", "table h00001true"} {
		t.Log(k, "=>", cut(got[1][k], 260))
	}
	t.Log(n, "answers compared")
}

func TestR7SearchForLastYear(t *testing.T) {
	t.Parallel()
	for _, x := range []struct{ a, b, q, link string }{
		{"Annual audit 2023.pdf", "Annual audit 2024.pdf", "annual audit 2023 cash balance", `{"text_overlap":0.97,"other_day":true,"newer":"this","because":"year in the name"}`},
		{"Rent receipt 2025-01-05.pdf", "Rent receipt 2025-02-05.pdf", "rent receipt 5 January 2025 cash balance", `{"text_overlap":0.97,"other_day":true,"newer":"this","because":"date in the name"}`},
		{"Annual audit 2023.pdf", "Annual audit 2024.pdf", "annual audit 2023 cash balance", ""},
		{"Rent receipt 2025-01-05.pdf", "Rent receipt 2025-02-05.pdf", "rent receipt 2025-01-05 cash balance", `{"text_overlap":0.97,"other_day":true,"newer":"this","because":"date in the name"}`},
	} {
		db, _ := testDB(t)
		addDoc(t, db, 1, 1, x.a, []string{"The cash balance of the works at the close is 500 taka."}, one())
		addDoc(t, db, 2, 1, x.b, []string{"The cash balance of the works at the close is 600 taka."}, one())
		r7exec(t, db, mayAll)
		if x.link != "" {
			r7exec(t, db, `INSERT INTO links VALUES(2,1,0,0,'changed_copy',.97,?)`, x.link)
		}
		a := newTest(t, db)
		a.hc, a.brain = &http.Client{}, "http://127.0.0.1:1"
		o, _, _ := r7client(t, a, &User{ID: 1})("search", map[string]any{"query": x.q})
		var r SearchOut
		must(t, json.Unmarshal([]byte(o), &r))
		var got []string
		for _, e := range r.Results {
			l, _ := json.Marshal(e.AlsoIn)
			got = append(got, e.Title+": "+e.Text+" also_in "+string(l))
		}
		t.Logf("question %q, link %v:\n      %s", x.q, x.link != "", strings.Join(got, "\n      "))
		if len(r.Results) == 0 || r.Results[0].Title != x.a {
			t.Errorf("the first passage for %q is not from %s", x.q, x.a)
		}
	}
}

func TestR7QuotationsOfAnOldVersion(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	var T []string
	for i := range 1000 {
		T = append(T, fmt.Sprintf("Clause %d. ", i+1)+strings.Repeat("The seller brings the pumps within 45 days of signature and builds them in at the place that annex B names. ", 4))
	}
	addDoc(t, db, 1, 1, "contract.docx", T, one())
	r7exec(t, db, mayAll)
	newVersion(t, db, 1, append(append([]string{}, T...), "The end.")...)
	a := newTest(t, db)
	f := r7client(t, a, &User{ID: 1})
	for _, x := range [][2]int{{1, 1}, {10, 5}, {40, 20}, {200, 60}} {
		var ids, Q []string
		for i := range x[1] {
			ids = append(ids, a.evID(1<<40+1, i, i))
		}
		for i := range x[0] {
			Q = append(Q, fmt.Sprintf(`"Clause %d. The seller brings the pumps"`, i%x[1]+1))
		}
		if x[0] == 200 { // words that stand in every citation
			for i := range Q {
				Q[i] = `"The seller brings the pumps within 45 days"`
			}
		}
		done := make(chan string, 1)
		go func() {
			o, _, d := f("check_answer", map[string]any{"answer": strings.Join(Q, " and "), "evidence_ids": ids})
			done <- fmt.Sprint(d, " ", cut(o, 120))
		}()
		select {
		case s := <-done:
			t.Log(x[0], "quotations,", x[1], "old citations:", s)
		case <-time.After(60 * time.Second):
			t.Fatal(x[0], " quotations, ", x[1], " old citations: no answer after 60 s, although a request may take 20 s")
		}
	}
}

// The truth is known: random price lists, registers and contracts get a second version in which rows and sentences are changed, moved, added or said in
// another way. "The hose costs 530" is right exactly if the second version still says so of the hose. Long ones are compared by passages, short ones as a whole.
func TestVerdictsAgainstTheTruth(t *testing.T) {
	t.Parallel()
	R := rand.New(rand.NewPCG(7, 7))
	name := func(i int) string {
		return []string{"steel", "rubber", "copper", "brass", "plastic", "iron", "glass", "cotton"}[i%8] + " " + []string{"hose", "pump", "valve", "wire", "pipe", "clamp", "filter", "gasket", "bolt", "tank"}[i/8%10] + " " + strings.Repeat(string(rune('a'+i/80%26)), 2) + string(rune('a'+i/2080%26))
	}
	bnName := func(i int) string {
		return []string{"পাম্প", "ভালভ", "তার", "ফিল্টার", "ট্যাংক"}[i%5] + " " + []string{"লোহা", "তামা", "পিতল", "রাবার"}[i/5%4] + string([]rune("কখগঘচছজঝটঠডঢতথদধনপফব")[i/20%20])
	}
	wrong, asked := map[string]int{}, map[string]int{}
	for round := range 30 {
		n := []int{12, 60, 3000}[round%3]
		kind := []string{"rows", "columns added", "sentences", "sentences reworded", "Bangla rows"}[round%5]
		if n == 3000 && strings.HasPrefix(kind, "Bangla") {
			n = 400
		}
		few := 40 + R.IntN(200) // few values, so that many things have the same one
		type item struct {
			name         string
			price, stock int
		}
		I := make([]item, n)
		for i := range I {
			I[i] = item{name(i), 100 + R.IntN(few), 1000 + R.IntN(few)}
			if kind == "Bangla rows" {
				I[i].name = bnName(i)
			}
		}
		J := slices.Clone(I)
		for range n / 5 {
			k := R.IntN(n)
			J[k].price = 100 + R.IntN(few)
			J[R.IntN(n)].stock = 1000 + R.IntN(few)
		}
		today := map[string]item{}
		for _, x := range J {
			today[x.name] = x
		}
		for range n / 10 { // moved
			a, b := R.IntN(n), R.IntN(n)
			J[a], J[b] = J[b], J[a]
		}
		for range n / 12 { // left out
			k := R.IntN(len(J))
			delete(today, J[k].name)
			J = slices.Delete(J, k, k+1)
		}
		write := func(I []item, second bool) (T []string) {
			head := "Item | Price | Stock"
			if kind == "Bangla rows" {
				head = "মাল | দাম | মজুত"
			} else if second && kind == "columns added" {
				head = "No | Item | VAT | Price | Stock"
			}
			var b []string
			for i, x := range I {
				var l string
				switch {
				case second && kind == "columns added":
					l = fmt.Sprintf("%d | %s | 15 | %d | %d", i+1, x.name, x.price, x.stock)
				case second && kind == "sentences reworded":
					l = fmt.Sprintf("For a %s the buyer pays %d taka, and the store holds %d of them.", x.name, x.price, x.stock)
				case strings.HasPrefix(kind, "sentences"):
					l = fmt.Sprintf("The %s costs %d taka and there are %d pieces in the store.", x.name, x.price, x.stock)
				default:
					l = fmt.Sprintf("%s | %d | %d", x.name, x.price, x.stock)
				}
				if b = append(b, l); len(b) == 10 || i == len(I)-1 {
					if !strings.HasPrefix(kind, "sentences") {
						b = append([]string{head}, b...)
					}
					T, b = append(T, strings.Join(b, "\n")), nil
				}
			}
			return
		}
		db, _ := testDB(t)
		T := write(I, false)
		addDoc(t, db, 1, 1, "list.docx", T, one())
		r7exec(t, db, mayAll)
		newVersion(t, db, 1, write(J, true)...)
		a := newTest(t, db)
		ctx, sc, _ := reader(t, a, &User{ID: 1})
		for range 60 {
			k := R.IntN(n)
			x := I[k]
			draft, holds := fmt.Sprintf("The %s costs %d taka.", x.name, x.price), today[x.name].price == x.price
			if R.IntN(2) == 0 {
				draft, holds = fmt.Sprintf("In stock are %d of the %s.", x.stock, x.name), today[x.name].stock == x.stock
			}
			o, err := a.check(ctx, sc, CheckIn{Answer: draft, IDs: []string{a.evID(1<<40+1, k/10, k/10)}})
			must(t, err)
			want := "outdated"
			if holds {
				want = "supported"
			}
			if _, ok := today[x.name]; !ok {
				want = "outdated"
				if o.Claims[0].Status == "not_found" {
					want = "not_found"
				}
			}
			group := fmt.Sprintf("%s, %d items, truth: %s", kind, n, want)
			if _, ok := today[x.name]; !ok {
				group += ", left out"
			}
			if asked[group]++; len(o.Claims) != 1 || o.Claims[0].Status != want {
				if wrong[group]++; wrong[group] < 3 {
					t.Logf("%s\n  draft %s\n  today %+v\n  got %+v\n  current text %s", group, draft, today[x.name], o.Claims, cut(asJSON(t, o.Outdated), 300))
				}
			}
		}
	}
	bad, all := 0, 0
	for _, g := range slices.Sorted(maps.Keys(asked)) {
		t.Logf("%-60s %d of %d wrong", g, wrong[g], asked[g])
		bad, all = bad+wrong[g], all+asked[g]
	}
	if t.Log(bad, "of", all, "verdicts are wrong"); bad > all/500 {
		t.Errorf("%d of %d verdicts are wrong", bad, all)
	}
}

// The most that one request can ask for: a text that is just short enough to be compared as a whole, 60 old citations, 200 numbers and 100 quotations.
func TestTheLargestCheck(t *testing.T) {
	db, _ := testDB(t)
	var T, U []string
	for i := range 600 {
		T = append(T, fmt.Sprintf("The %c%c part costs %d taka and weighs %d kg when it leaves the works by day.", 'a'+i%26, 'a'+i/26, 100+i, 2000+i))
		U = append(U, fmt.Sprintf("The %c%c part costs %d taka and weighs %d kg when it leaves the works by day.", 'a'+i%26, 'a'+i/26, 100+i+i%7/6, 2000+i))
	}
	addDoc(t, db, 1, 1, "parts.docx", T, one())
	r7exec(t, db, mayAll)
	newVersion(t, db, 1, U...)
	a := newTest(t, db)
	ctx, sc, _ := reader(t, a, &User{ID: 1})
	var ids []string
	var b strings.Builder
	for i := range 60 {
		ids = append(ids, a.evID(1<<40+1, i*10, i*10+9))
	}
	for i := range 200 {
		fmt.Fprintf(&b, "The %c%c part costs %d taka. ", 'a'+i%26, 'a'+i/26, 100+i)
	}
	for i := range 100 {
		fmt.Fprintf(&b, "\"The %c%c part costs\" ", 'a'+i%26, 'a'+i/26)
	}
	s := time.Now()
	o, err := a.check(ctx, sc, CheckIn{Answer: b.String(), IDs: ids})
	must(t, err)
	d := time.Since(s)
	n := 0
	for _, c := range o.Claims {
		if c.Status == "outdated" {
			n++
		}
	}
	if t.Log(d, len(o.Claims), "claims,", n, "outdated,", len(asJSON(t, o)), "bytes"); d > 3*time.Second || o.Problems != 28 || len(asJSON(t, o)) > 50000 {
		t.Error("too slow, too long or wrong")
	}
}
