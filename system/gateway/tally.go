package main

import (
	"context"
	"database/sql"
	"encoding/json"
	"errors"
	"math/big"
	"regexp"
	"slices"
	"strings"
	"sync"
)

// Calculations over many tables: one query brings the tables of many files, several are calculated at the same time, and the parts are put
// together in the order of the files. So the result is the same as if one row after the other had been read.

type source struct {
	version int64
	t       int
}

// work is what has to be done with every table.
type work struct {
	a      *App
	in     TableIn
	cols   []string // as they are written in the file
	shown  []string // with names that mean only one column
	ci, gi int
	fi     []int
	want   []filter
	fold   func(string) string
}

// partial is the result for some tables that follow each other.
type partial struct {
	all             *tally
	groups          map[string]*tally
	want            []filter
	hid, sums, lone int
	below           int // amounts such as (50) and 75-
	rows, skipped   int
	sumOf, sumIn    string
	seq, base, tot  *big.Rat // the sum up to here, up to the beginning of this table or the last total in it, and what these totals add up to
	block           *big.Rat
}

// startTable: from here on the rows belong to another table.
func (p *partial) startTable() {
	p.base, p.block, p.tot = new(big.Rat).Set(p.seq), new(big.Rat).Set(p.seq), new(big.Rat)
}

// isSum: does a row that is called something like a total hold exactly what the rows above it add up to?
func (p *partial) isSum(v *big.Rat) bool {
	x := new(big.Rat).Sub(p.seq, p.block)
	y := new(big.Rat).Sub(new(big.Rat).Sub(p.seq, p.base), p.tot)
	if v.Sign() == 0 || v.Cmp(x) != 0 && v.Cmp(y) != 0 {
		return false
	}
	p.tot.Add(p.tot, v)
	p.block.Add(p.seq, v)
	return true
}

var likeTotal = regexp.MustCompile(`(?:^|[^\p{L}])(?:(?:sub|g)[ .-]?)?totals?(?:$|[^\p{L}])|মোট|জের|\bforward\b|\bb/f\b|\bc/f\b`)

func (w *work) empty() *partial {
	p := &partial{all: &tally{sum: new(big.Rat)}, groups: map[string]*tally{}, want: slices.Clone(w.want), seq: new(big.Rat)}
	p.startTable()
	return p
}

var errGroups = badInput("too many different values to group by")

// join adds what came behind.
func (p *partial) join(op string, q *partial) error {
	p.all.join(op, q.all)
	for k, t := range q.groups {
		if x := p.groups[k]; x != nil {
			x.join(op, t)
		} else if len(p.groups) >= 100000 {
			return errGroups
		} else {
			p.groups[k] = t
		}
	}
	if p.sums == 0 {
		p.sumOf, p.sumIn = q.sumOf, q.sumIn
	}
	p.below += q.below
	p.hid, p.sums, p.lone, p.rows, p.skipped = p.hid+q.hid, p.sums+q.sums, p.lone+q.lone, p.rows+q.rows, p.skipped+q.skipped
	for i := range p.want {
		f, g := &p.want[i], &q.want[i]
		if f.odd == 0 {
			f.like = g.like
		}
		if f.hits == 0 { // examples count only as long as nothing fitted
			for _, x := range g.seen {
				if len(f.seen) < 8 && !slices.Contains(f.seen, x) {
					f.seen = append(f.seen, x)
				}
			}
		}
		f.odd, f.hits = f.odd+g.odd, f.hits+g.hits
	}
	return nil
}
func (t *tally) join(op string, q *tally) {
	t.n += q.n
	if op != "min" && op != "max" {
		t.sum.Add(t.sum, q.sum)
		t.ev = append(t.ev, q.ev[:min(len(q.ev), max(0, evidences-len(t.ev)))]...)
		return
	}
	if q.best == nil {
		return
	}
	c := 1
	if t.best != nil {
		if c = q.best.Cmp(t.best); op == "min" {
			c = -c
		}
	}
	if c > 0 {
		t.best, t.ev = q.best, q.ev
	} else if c == 0 {
		t.ev = append(t.ev, q.ev[:min(len(q.ev), max(0, evidences-len(t.ev)))]...)
	}
}

const together = 4 // as many parts of one calculation run at the same time

// run goes through all tables. Few tables are read one after the other; many are shared out.
func (w *work) run(ctx context.Context, S []source) (*partial, error) {
	n := min(together, (len(S)+15)/16)
	if n <= 1 {
		p := w.empty()
		return p, w.over(ctx, S, p)
	}
	ctx, cancel := context.WithCancel(ctx)
	defer cancel()
	P, E := make([]*partial, n), make([]error, n)
	var wg sync.WaitGroup
	for i := range n {
		P[i] = w.empty()
		wg.Go(func() {
			if E[i] = w.over(ctx, S[len(S)*i/n:len(S)*(i+1)/n], P[i]); E[i] != nil {
				cancel()
			}
		})
	}
	wg.Wait()
	for _, e := range E { // the first true reason, not that the others were stopped because of it
		if e != nil && !errors.Is(e, context.Canceled) {
			return nil, e
		}
	}
	if err := errors.Join(E...); err != nil {
		return nil, err
	}
	for _, q := range P[1:] {
		if err := P[0].join(w.in.Op, q); err != nil {
			return nil, err
		}
	}
	return P[0], nil
}

// over reads the parts of several tables with one query, in their order.
func (w *work) over(ctx context.Context, S []source, p *partial) error {
	q := make([][2]int64, len(S))
	for i, s := range S {
		q[i] = [2]int64{s.version, int64(s.t)}
	}
	j, _ := json.Marshal(q)
	rows, err := w.a.st.db.QueryContext(ctx, `SELECT j.key,c.part,c.data FROM json_each(?) j CROSS JOIN cells c ON c.version=json_extract(j.value,'$[0]') AND c.t=json_extract(j.value,'$[1]')`, string(j))
	if err != nil {
		return err
	}
	defer rows.Close()
	at, part := 0, -1
	for rows.Next() {
		var i, k int
		var b sql.RawBytes
		var c cells
		if err := rows.Scan(&i, &k, &b); err != nil {
			return err
		}
		if i < at || i == at && k <= part { // the order decides which rows are cited
			return errors.New("the parts of the tables came in another order")
		}
		if i != at {
			p.startTable()
		}
		at, part = i, k
		if json.Unmarshal(b, &c) != nil {
			return errors.New("bad snapshot")
		}
		if err := w.piece(ctx, S[i].version, &c, p); err != nil {
			return err
		}
	}
	return rows.Err()
}

// piece goes through the rows of one part of a table.
func (w *work) piece(ctx context.Context, version int64, p *cells, o *partial) error {
	if w.in.Op == "describe" {
		o.rows += len(p.Span)
		return nil
	}
	var val, by column
	F := make([]column, len(o.want))
	var err error
	for i := range o.want {
		get := p.column
		if o.want[i].op == "contains" {
			get = p.folded
		}
		if F[i], err = get(w.fi[i]); err != nil {
			return err
		}
	}
	if w.ci >= 0 {
		if val, err = p.column(w.ci); err != nil {
			return err
		}
	}
	if w.gi >= 0 {
		if by, err = p.column(w.gi); err != nil {
			return err
		}
	}
	names := make([]column, min(8, len(w.cols))) // the first columns say what a row is about
	for i := range names {
		if names[i], err = p.column(i); err != nil {
			return err
		}
	}
	for r, span := range p.Span {
		if r%1024 == 0 && ctx.Err() != nil {
			return ctx.Err()
		}
		ok := true
		for i := range o.want {
			ok = o.want[i].match(F[i], r) && ok
		}
		if !ok {
			continue
		}
		var v *big.Rat
		if w.ci >= 0 && w.in.Op == "count" { // cells with any content
			if x := val.text[r]; x == nil || strings.TrimSpace(*x) == "" {
				o.skipped++
				continue
			}
		} else if w.ci >= 0 {
			if v = val.number(r); v == nil {
				o.skipped++
				continue
			}
		}
		ev := func() string { return w.a.evID(version, span, span) }
		if v != nil && v.Sign() < 0 && val.text[r] != nil {
			if x := strings.TrimSpace(*val.text[r]); strings.HasSuffix(x, ")") || strings.HasSuffix(x, "-") {
				o.below++
			}
		}
		o.all.add(w.in.Op, v, ev)
		total := false
		if len(p.Hid) > 0 && slices.Contains(p.Hid, r) {
			o.hid++
		}
		bare := w.ci >= 0 && len(w.cols) > 1 // a number with no name beside it
		for i, c := range names {
			x := c.text[r]
			if x == nil || i == w.ci || strings.TrimSpace(*x) == "" {
				continue
			}
			if bare = false; len(*x) < 80 && maybeTotal(*x) && c.number(r) == nil {
				f := w.fold(*x)
				if total = looksLikeTotal.MatchString(f); !total && v != nil && likeTotal.MatchString(f) {
					total = o.isSum(v)
				} else if total && v != nil {
					o.isSum(v)
				}
				if total {
					if o.sums++; o.sums == 1 {
						o.sumOf, o.sumIn = *x, w.shown[i]
					}
					break
				}
			}
		}
		if v != nil {
			o.seq.Add(o.seq, v)
		}
		if bare {
			o.lone++
		}
		if w.gi >= 0 {
			k := ""
			if by.text[r] != nil {
				k = normText(*by.text[r])
			}
			t := o.groups[k]
			if t == nil {
				if len(o.groups) >= 100000 {
					return errGroups
				}
				t = &tally{sum: new(big.Rat)}
				o.groups[k] = t
			}
			t.add(w.in.Op, v, ev)
		}
	}
	return nil
}
