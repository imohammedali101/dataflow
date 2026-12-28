package main

import (
	"context"
	"encoding/json"
	"fmt"
	"math/rand/v2"
	"net/http"
	"net/http/httptest"
	"slices"
	"testing"
)

// The model finds many passages that sound like the question. The one that holds the very number of the question must stand before them.
func TestRareNumberOrNameComesFirst(t *testing.T) {
	t.Parallel()
	find := func(hidden bool) func(q Question) []string {
		db, _ := testDB(t)
		r := rand.New(rand.NewPCG(1, 1))
		q := make([]float32, dim)
		for i := range q {
			q[i] = 1
		}
		for i := 1; i <= 80; i++ {
			addDoc(t, db, i, 1, fmt.Sprintf("record %d", i), []string{fmt.Sprintf("The boiler at the Rangpur site has an annual budget of %d,%03d BDT. The supervisor signs the log each evening. It was checked in 2026.", 100+i, i*7)}, r)
		}
		addDoc(t, db, 90, 1, "note", []string{"Security guards are paid 5,000 taka."}, r)
		addDoc(t, db, 91, 1, "phone", []string{"Call the harbour office: 01711-223344."}, r)
		addDoc(t, db, 89, 1, "payslip", []string{"The boiler at the Rangpur site has an operator.\nEmployee: Tanvir Talukder\nThe annual budget is not his."}, r)
		if hidden {
			addDoc(t, db, 92, 2, "secret", []string{"The annual budget is 777,123 BDT, not 140,280 BDT. Tanvir Talukder and Selina Zakir know it."}, r)
		}
		// all passages but the wanted ones lie nearer to the question
		_, err := db.Exec(`INSERT INTO users(id,name,token_hash) VALUES(1,'a',x'00'); INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',1,'c',1,'*',1)`)
		must(t, err)
		srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			_ = json.NewEncoder(w).Encode(brainAnswer{V: q})
		}))
		t.Cleanup(srv.Close)
		a := newTest(t, db)
		a.brain, a.hc = srv.URL, srv.Client()
		sc := scopeOf(t, a, &User{ID: 1})
		return func(q Question) (out []string) {
			h, err := a.find(context.Background(), sc, q, 10, defaults, &Trace{})
			must(t, err)
			for _, x := range h {
				out = append(out, x.doc.Title)
			}
			return
		}
	}
	open, closed := find(false), find(true)
	for q, want := range map[string]string{
		"budget of 140,280 BDT": "record 40",
		"What is the budget of 140280 BDT for? The supervisor signs the log each evening": "record 40",
		"বাজেট ১৪০,২৮০ টাকা":                                                              "record 40",
		"who is paid 5,000 taka":               "note",
		"whose number is 01711-223344":         "phone",
		"the annual budget of Tanvir Talukdar": "payslip", // misspelt
		"the annual budget of Tanvir Talukder": "payslip",
	} {
		if got := open(Question{Q: q}); got[0] != want {
			t.Errorf("%s: %v", q, got)
		}
	}
	// A number that only a closed document holds changes nothing.
	for _, q := range []string{"budget of 777,123 BDT", "budget of 140,280 BDT", "the budget in 2026", "annual budget of Tanvir Talukder", "what does Selina Zakir know"} {
		if x, y := open(Question{Q: q}), closed(Question{Q: q}); !slices.Equal(x, y) {
			t.Errorf("%s: a closed document changed the order\n%v\n%v", q, x, y)
		}
	}
}

func TestTranslatorBreaksNumber(t *testing.T) {
	t.Parallel()
	q := tokens("মূল্য 5,550,525 টাকা")
	if got := keepNumbers(tokens("price 5, 550, 525 taka"), q, telling{numbers: []string{"5550525"}}); !slices.Equal(got, []string{"price", "taka", "5550525"}) {
		t.Error(got)
	}
	if got := keepNumbers(tokens("price 5,550,525 taka"), q, telling{numbers: []string{"5550525"}}); !slices.Equal(got, []string{"price", "5550525", "taka"}) {
		t.Error(got)
	}
	if got := keepNumbers(tokens("price of 2 pumps"), tokens("দুটি পাম্পের দাম"), telling{}); !slices.Equal(got, []string{"price", "of", "2", "pump"}) {
		t.Error(got)
	}
}

// Two payslips of the same form hold the same amount. Both people earn it, so both papers are shown.
func TestSameFormIsNotOneDocument(t *testing.T) {
	t.Parallel()
	for link, want := range map[string]int{`'near_duplicate',.8,'{}'`: 2, `'changed_copy',.96,'{"newer":"unclear"}'`: 2, `'duplicate',1,'{}'`: 1, `'version_of',.9,'{"newer":"this","replaces":true}'`: 1} {
		db, _ := testDB(t)
		a := newTest(t, db)
		for i, name := range []string{"Mizan Sarkar", "Salma Sarkar"} {
			addDoc(t, db, i+1, 1, name, []string{"Payslip. Employee: " + name + ". Basic pay: 33,590 BDT."}, rand.New(rand.NewPCG(1, 1)))
		}
		_, err := db.Exec(`INSERT INTO users(id,name,token_hash) VALUES(1,'a',x'00'); INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',1,'c',1,'*',1); INSERT INTO links VALUES(2,1,0,0,` + link + `)`)
		must(t, err)
		sc := scopeOf(t, a, &User{ID: 1})
		out, _, err := a.families(context.Background(), sc, sc.literal(terms("pay 33,590"), 10), []Question{{Q: "pay 33,590"}})
		must(t, err)
		if len(out) != want {
			t.Errorf("%s: %d places, want %d", link, len(out), want)
		}
	}
}

// Hundreds of papers with the same sentence are no fault of the index. "kg doctor" must not say so.
func TestSelfTestAsksForWhatCanBeFound(t *testing.T) {
	t.Parallel()
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		_ = json.NewEncoder(w).Encode(brainAnswer{V: make([]float32, dim)})
	}))
	t.Cleanup(srv.Close)
	db, _ := testDB(t)
	r := rand.New(rand.NewPCG(1, 1))
	for i := 1; i <= 200; i++ {
		addDoc(t, db, i, 1, fmt.Sprintf("record %d", i), []string{fmt.Sprintf("Visitors must wear helmets and stay behind the yellow line at all times near gate %d.", i%7), fmt.Sprintf("The yearly budget for repairs here is %d taka.", 20000+i)}, r)
	}
	a := newTest(t, db)
	a.brain, a.hc = srv.URL, srv.Client()
	asked, found, err := a.selfTest(context.Background(), 40)
	must(t, err)
	if asked != 40 || found != asked {
		t.Errorf("%d of %d", found, asked)
	}
}
