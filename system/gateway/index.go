package main

import (
	"cmp"
	"context"
	"database/sql"
	"encoding/binary"
	"hash/crc32"
	"maps"
	"math"
	"math/bits"
	"runtime"
	"slices"
	"strings"
	"sync"
)

const dim, words = 384, dim / 64

// Segment is an unchangeable block of passages. New documents make new segments; old ones are joined in the background.
type Segment struct {
	n     uint32
	owner []segDoc
	signs []uint64 // one bit per dimension: a rough first look
	vecs  []int8   // for the exact score
	has   []uint64 // passages whose vector has arrived
	cum   []uint32 // running number of words, for average length
	first []uint32 // source blocks of each passage
	last  []uint32
	chunk []uint32
	same  []uint64 // equal for passages with exactly the same text
	dict  dict
	posts []uint32 // passage<<8 | times
	file  string   // where it is kept, with all its bytes; empty for a block that is only in memory
	all   []byte
}
type segDoc struct {
	id       int
	version  int64
	title    uint64
	vec      bool
	from, to uint32
}
type post struct{ off, n uint32 }

func (s *Segment) tokens(a, b uint32) int64 { return int64(s.cum[b] - s.cum[a]) }
func has(b []uint64, p uint32) bool         { return b[p>>6]>>(p&63)&1 == 1 }

type row struct {
	i, first, last uint32
	text           string
	vec, th        []byte
}

func (s *Store) buildSegments(ctx context.Context, tx *sql.Tx, docs []*Doc) ([]*Segment, error) {
	const per = 500 // documents in one block when everything is loaded at once
	var parts [][]*Doc
	for len(docs) > 0 {
		n := min(per, len(docs))
		parts, docs = append(parts, docs[:n]), docs[n:]
	}
	out, errs := make([]*Segment, len(parts)), make([]error, len(parts))
	one := func(q func(string, ...any) (*sql.Rows, error), p []*Doc) (*Segment, error) {
		g, err := build(q, p, s.model)
		if err != nil {
			return nil, err
		}
		mid := map[int][]int8{}
		for _, d := range p {
			mid[d.ID] = d.mid
		}
		if k := s.keep(g, func(id int) []int8 { return mid[id] }); k != g {
			for _, d := range p {
				d.seg = k
			}
			g = k
		}
		return g, nil
	}
	if len(parts) == 1 {
		g, err := one(func(q string, a ...any) (*sql.Rows, error) { return tx.QueryContext(ctx, q, a...) }, parts[0])
		return []*Segment{g}, err
	}
	var wg sync.WaitGroup
	gate := make(chan struct{}, min(3, max(1, runtime.NumCPU()/2)))
	for i, p := range parts {
		wg.Go(func() {
			gate <- struct{}{}
			defer func() { <-gate }()
			out[i], errs[i] = one(func(q string, a ...any) (*sql.Rows, error) { return s.db.QueryContext(ctx, q, a...) }, p)
		})
	}
	wg.Wait()
	for _, e := range errs {
		if e != nil {
			return nil, e
		}
	}
	return out, nil
}

func build(query func(string, ...any) (*sql.Rows, error), docs []*Doc, model int) (*Segment, error) {
	s := &Segment{cum: []uint32{0}}
	tmp := map[string][]uint32{}
	for _, d := range docs {
		rows, err := query(`SELECT c.i,c.first_span,c.last_span,c.search_text,v.v,c.th FROM chunks c LEFT JOIN vecs v ON v.th=c.th AND v.model=? WHERE c.version=? ORDER BY c.i`, model, d.Version)
		if err != nil {
			return nil, err
		}
		title := terms(d.Title)
		from := s.n
		all := d.vec // the importer decides when a document is complete: in a long table, rows that only hold other numbers have no vector
		for rows.Next() {
			var r row
			if err := rows.Scan(&r.i, &r.first, &r.last, &r.text, &r.vec, &r.th); err != nil {
				rows.Close()
				return nil, err
			}
			p := s.n
			s.n++
			if p&63 == 0 {
				s.has = append(s.has, 0)
			}
			base := len(s.signs)
			s.signs = append(s.signs, make([]uint64, words)...)
			s.vecs = append(s.vecs, make([]int8, dim)...)
			if len(r.vec) == dim+4 && crc32.ChecksumIEEE(r.vec[:dim]) == binary.LittleEndian.Uint32(r.vec[dim:]) { // a damaged vector counts as missing until it is made again
				s.has[p>>6] |= 1 << (p & 63)
				v := s.vecs[int(p)*dim:]
				for i, b := range r.vec[:dim] {
					v[i] = int8(b)
					if int8(b) > 0 {
						s.signs[base+i>>6] |= 1 << (i & 63)
					}
				}
			} else if len(r.vec) > 0 {
				all = false
			}
			tf := map[string]uint32{}
			T := terms(r.text)
			for _, t := range T {
				tf[t]++
			}
			for _, t := range title {
				if tf[t] == 0 {
					tf[t] = 1
				}
			}
			for t, n := range tf {
				tmp[t] = append(tmp[t], p<<8|min(n, 255))
			}
			s.cum = append(s.cum, s.cum[p]+uint32(len(T)))
			s.first, s.last, s.chunk = append(s.first, r.first), append(s.last, r.last), append(s.chunk, r.i)
			var k [8]byte
			copy(k[:], r.th)
			s.same = append(s.same, binary.LittleEndian.Uint64(k[:]))
		}
		if err := rows.Err(); err != nil {
			return nil, err
		}
		rows.Close()
		d.seg, d.from, d.to, d.vec = s, from, s.n, all
		if all {
			d.mid = middle(s.vecs[int(from)*dim : int(s.n)*dim])
		}
		s.owner = append(s.owner, segDoc{d.ID, d.Version, titleSum(d.Title), all, from, s.n})
	}
	n := 0
	for _, p := range tmp {
		n += len(p)
	}
	s.posts = make([]uint32, 0, n)
	for _, t := range slices.Sorted(maps.Keys(tmp)) {
		s.dict.add(t, post{uint32(len(s.posts)), uint32(len(tmp[t]))})
		s.posts = append(s.posts, tmp[t]...)
	}
	return s, nil
}

// middle is the direction in which a document's passages point together.
func middle(v []int8) []int8 {
	if len(v) == 0 {
		return nil
	}
	var sum [dim]float64
	for i, x := range v {
		sum[i%dim] += float64(x)
	}
	n := 0.
	for _, x := range sum {
		n += x * x
	}
	if n == 0 {
		return nil
	}
	o := make([]int8, dim)
	for i, x := range sum {
		o[i] = int8(max(-127, min(127, math.Round(x/math.Sqrt(n)*640)))) // 640: only very lopsided directions reach the limit
	}
	return o
}

// similar compares a document with every other permitted one at the moment of asking. Nothing is stored, so a hidden document cannot push another out.
func (sc *Scope) similar(d *Doc, least float64, k int, skip map[int]bool) (out []Hit) {
	if d.mid == nil {
		return nil
	}
	len2 := func(a []int8) float64 {
		n := 0
		for _, x := range a {
			n += int(x) * int(x)
		}
		return math.Sqrt(float64(n))
	}
	me := len2(d.mid)
	for id, o := range sc.docs {
		if id == d.ID || o.mid == nil || skip[id] {
			continue
		}
		s := 0
		for i, x := range d.mid {
			s += int(x) * int(o.mid[i])
		}
		if c := float64(s) / me / len2(o.mid); c >= least {
			out = append(out, Hit{doc: o, p: o.from, score: c})
		}
	}
	slices.SortFunc(out, hitOrder)
	return out[:min(k, len(out))]
}

// tidy drops blocks that no document uses any more.
func tidy(segs []*Segment, docs map[int]*Doc) []*Segment {
	live := map[*Segment]bool{}
	for _, d := range docs {
		if d.seg != nil {
			live[d.seg] = true
		}
	}
	return slices.DeleteFunc(segs, func(s *Segment) bool { return !live[s] })
}

// compact joins blocks of similar size once there are many, and drops passages of replaced documents. It runs beside searches.
func (s *Store) compact() {
	c := s.cur.Load()
	used := map[*Segment]uint32{}
	for _, d := range c.docs {
		if d.seg != nil {
			used[d.seg] += d.to - d.from
		}
	}
	class := map[int][]*Segment{}
	for _, g := range c.segs {
		k := max(0, bits.Len32(g.n>>9)/3)
		if used[g]*2 < g.n && g.n > 512 {
			k = -1 // mostly replaced: rewrite
		}
		class[k] = append(class[k], g)
	}
	var pick []*Segment
	for k, g := range class {
		if k > 2 || len(g) < 8 && k != -1 {
			continue
		}
		n := uint32(0)
		for _, x := range g { // never more at once than fits in memory comfortably
			if n += x.n; n > 300000 && len(pick) > 0 {
				break
			}
			pick = append(pick, x)
		}
		if len(pick) > 1 || k == -1 {
			break
		}
		pick = nil
	}
	if pick == nil {
		return
	}
	n, at := merge(pick, c.docs)
	n = s.keep(n, func(id int) []int8 { return c.docs[id].mid })
	s.mu.Lock()
	defer s.mu.Unlock()
	c = s.cur.Load()
	docs := make(map[int]*Doc, len(c.docs))
	for id, d := range c.docs {
		if r, ok := at[id]; ok && slices.Contains(pick, d.seg) && r.version == d.Version && r.vec == d.vec {
			e := *d
			e.seg, e.from, e.to = n, r.from, r.to
			d = &e
		}
		docs[id] = d
	}
	x := c.with(docs, append(slices.Clone(c.segs), n))
	s.cur.Store(x)
	s.retire(append([]*Segment{n}, c.segs...), x.segs)
}

func merge(segs []*Segment, docs map[int]*Doc) (*Segment, map[int]segDoc) {
	o := &Segment{cum: []uint32{0}}
	at := map[int]segDoc{}
	size := 0
	for _, g := range segs {
		size += int(g.n)
	}
	o.signs, o.vecs = make([]uint64, 0, size*words), make([]int8, 0, size*dim)
	const gone = math.MaxUint32
	maps := make([][]uint32, len(segs))
	for k, g := range segs {
		m := make([]uint32, g.n)
		for i := range m {
			m[i] = gone
		}
		for _, w := range g.owner {
			d := docs[w.id]
			if d == nil || d.seg != g || d.from != w.from {
				continue
			}
			from := o.n
			for p := w.from; p < w.to; p++ {
				m[p] = o.n
				if o.n&63 == 0 {
					o.has = append(o.has, 0)
				}
				if has(g.has, p) {
					o.has[o.n>>6] |= 1 << (o.n & 63)
				}
				o.cum = append(o.cum, o.cum[o.n]+g.cum[p+1]-g.cum[p])
				o.n++
			}
			o.signs = append(o.signs, g.signs[int(w.from)*words:int(w.to)*words]...)
			o.vecs = append(o.vecs, g.vecs[int(w.from)*dim:int(w.to)*dim]...)
			o.first, o.last, o.chunk = append(o.first, g.first[w.from:w.to]...), append(o.last, g.last[w.from:w.to]...), append(o.chunk, g.chunk[w.from:w.to]...)
			o.same = append(o.same, g.same[w.from:w.to]...)
			r := segDoc{w.id, w.version, w.title, w.vec, from, o.n}
			o.owner = append(o.owner, r)
			at[w.id] = r
		}
		maps[k] = m
	}
	next := make([]int, len(segs)) // all lists of terms are sorted: walk through them side by side
	for {
		t, some := "", false
		for k, g := range segs {
			if next[k] < len(g.dict.post) {
				if x := g.dict.term(next[k]); !some || x < t {
					t, some = x, true
				}
			}
		}
		if !some {
			break
		}
		from := uint32(len(o.posts))
		for k, g := range segs {
			if next[k] < len(g.dict.post) && g.dict.term(next[k]) == t {
				p := g.dict.post[next[k]]
				for _, x := range g.posts[p.off : p.off+p.n] {
					if y := maps[k][x>>8]; y != gone {
						o.posts = append(o.posts, y<<8|x&255)
					}
				}
				next[k]++
			}
		}
		if n := uint32(len(o.posts)) - from; n > 0 {
			o.dict.add(t, post{from, n})
		}
	}
	return o, at
}

// Hit is one passage with its score. Equal scores are ordered by version and position, so the order never depends on chance.
type Hit struct {
	doc   *Doc
	p     uint32
	score float64
	twins []*Doc // other permitted documents with exactly this text
}

func (h Hit) text() uint64 { return h.doc.seg.same[h.p] }

// copies joins passages with exactly the same text, so that a hundred copies of a letter take one place and not a hundred. H must be sorted.
func copies(H []Hit) []Hit {
	at := make(map[uint64]int, len(H))
	out := H[:0]
	for _, h := range H {
		if i, ok := at[h.text()]; ok {
			out[i].twins = twins(out[i], h)
		} else {
			at[h.text()] = len(out)
			out = append(out, h)
		}
	}
	return out
}
func twins(a, b Hit) []*Doc {
	t := a.twins
	for _, d := range append([]*Doc{b.doc}, b.twins...) {
		if len(t) < 5 && d.ID != a.doc.ID && !slices.Contains(t, d) {
			t = append(t[:len(t):len(t)], d)
		}
	}
	return t
}

func hitOrder(a, b Hit) int {
	return cmp.Or(cmp.Compare(b.score, a.score), cmp.Compare(a.doc.Version, b.doc.Version), cmp.Compare(a.p-a.doc.from, b.p-b.doc.from))
}

type cand struct {
	g     *Segment
	p     uint32
	score float64
}

// owners turns block positions into documents and sorts them.
func (sc *Scope) owners(c []cand, k int) []Hit {
	out := make([]Hit, 0, len(c))
	for _, x := range c {
		i, _ := slices.BinarySearchFunc(x.g.owner, x.p, func(o segDoc, p uint32) int {
			if o.to <= p {
				return -1
			} else if o.from > p {
				return 1
			}
			return 0
		})
		if d := sc.docs[x.g.owner[i].id]; d != nil && d.seg == x.g { // the permitted set was applied already; this is a second lock
			out = append(out, Hit{doc: d, p: x.p, score: x.score})
		}
	}
	slices.SortFunc(out, hitOrder)
	out = copies(out)
	if len(out) > k {
		out = out[:k]
	}
	return out
}

// best keeps the k highest scores, counting equal texts once. Everything that ties with the last place stays in, so that a tie is settled by hitOrder.
func best(c []cand, k int) []cand {
	if len(c) <= k {
		return c
	}
	s := make([]float64, len(c))
	for i := range c {
		s[i] = c[i].score
	}
	slices.Sort(s)
	for m := k; m < len(s); m *= 4 {
		min, texts := s[len(s)-m], map[uint64]bool{}
		for _, x := range c {
			if x.score >= min {
				if texts[x.g.same[x.p]] = true; len(texts) >= k {
					return slices.DeleteFunc(c, func(x cand) bool { return x.score < min })
				}
			}
		}
	}
	return c
}

// near finds the passages closest in meaning. Only permitted passages are touched.
func (sc *Scope) near(q []float32, mean []float32, k, look int) []Hit {
	var qs [words]uint64
	var qi [dim]int32
	for i, x := range q {
		if x-mean[i] > 0 {
			qs[i>>6] |= 1 << (i & 63)
		}
		qi[i] = int32(math.Round(float64(x) * 4096))
	}
	type job struct {
		g    *Segment
		b    []uint64
		a, z int
	}
	var jobs []job
	for g, b := range sc.bits {
		for a := 0; a < len(b); a += 512 {
			jobs = append(jobs, job{g, b, a, min(a+512, len(b))})
		}
	}
	rough := sc.n > look*4
	dist := make([][]uint16, len(jobs)) // distance per passage, 65535 = not permitted or no vector
	par := func(f func(i int)) {
		w := min(4, len(jobs))
		if sc.n < 20000 {
			w = 1
		}
		var wg sync.WaitGroup
		for t := range w {
			wg.Go(func() {
				for i := t; i < len(jobs); i += w {
					f(i)
				}
			})
		}
		wg.Wait()
	}
	limit := uint16(dim)
	if rough {
		hist := make([][dim + 1]int, len(jobs))
		par(func(i int) {
			j := jobs[i]
			o := make([]uint16, (j.z-j.a)*64)
			for w := j.a; w < j.z; w++ {
				m := j.b[w] & j.g.has[w]
				for ; m != 0; m &= m - 1 {
					p := w<<6 | bits.TrailingZeros64(m)
					s := j.g.signs[p*words : p*words+words]
					h := bits.OnesCount64(s[0]^qs[0]) + bits.OnesCount64(s[1]^qs[1]) + bits.OnesCount64(s[2]^qs[2]) + bits.OnesCount64(s[3]^qs[3]) + bits.OnesCount64(s[4]^qs[4]) + bits.OnesCount64(s[5]^qs[5])
					o[p-j.a<<6] = uint16(h)
					hist[i][h]++
				}
			}
			dist[i] = o
		})
		sum := 0
		for h := 0; h <= dim; h++ {
			for i := range hist {
				sum += hist[i][h]
			}
			if sum >= look {
				limit = uint16(h)
				break
			}
		}
	}
	found := make([][]cand, len(jobs))
	par(func(i int) {
		j := jobs[i]
		for w := j.a; w < j.z; w++ {
			m := j.b[w] & j.g.has[w]
			for ; m != 0; m &= m - 1 {
				p := w<<6 | bits.TrailingZeros64(m)
				if rough && dist[i][p-j.a<<6] > limit {
					continue
				}
				v := j.g.vecs[p*dim : p*dim+dim]
				var s int32
				for x := 0; x < dim; x += 4 {
					s += qi[x]*int32(v[x]) + qi[x+1]*int32(v[x+1]) + qi[x+2]*int32(v[x+2]) + qi[x+3]*int32(v[x+3])
				}
				found[i] = append(found[i], cand{j.g, uint32(p), float64(s)})
			}
		}
		found[i] = best(found[i], k)
	})
	return sc.owners(best(slices.Concat(found...), k), k)
}

// seen counts the permitted passages that contain a term.
func (sc *Scope) seen(t string) int {
	if v, ok := sc.counts.Load(t); ok {
		return v.(int)
	}
	n := 0
	defer func() { sc.remember(strings.Clone(t), &n) }()
	for g, b := range sc.bits {
		if p, ok := g.dict.find(t); ok {
			for _, x := range g.posts[p.off : p.off+p.n] {
				n += int(b[x>>14] >> (x >> 8 & 63) & 1)
			}
		}
	}
	return n
}

// remember keeps a limited number of results for the next question of the same person.
func (sc *Scope) remember(k any, v any) {
	if p, ok := v.(*int); ok {
		v = *p
	}
	if sc.counted.Add(1) < 50000 {
		sc.counts.Store(k, v)
	}
}

type mended string // a misspelt word, as a key

func (sc *Scope) idf(df int) float64 {
	return math.Log(1 + (float64(sc.n)-float64(df)+.5)/(float64(df)+.5))
}

// mend replaces words that occur in no permitted passage by the closest word that does: misspelt questions, other spellings of a name.
// Only permitted passages decide, so an unknown word and a word that exists only in hidden documents are treated alike.
func (sc *Scope) mend(q []string) []string {
	out := slices.Clone(q)
	work := 0
	for i, w := range q {
		r := []rune(w)
		if v, ok := sc.counts.Load(mended(w)); ok {
			out[i] = v.(string)
			continue
		}
		if len(r) < 5 || strings.ContainsAny(w, "0123456789") || sc.seen(w) > 0 {
			continue
		}
		if work++; work > 24 { // nobody misspells more words in one question, but somebody could try to keep the laptop busy
			break
		}
		most := 1
		if len(r) >= 8 {
			most = 2
		}
		type c struct {
			t string
			d int
		}
		var C []c
		for g := range sc.bits {
			for i, to := g.dict.from(string(r[0])), g.dict.from(string(r[0]+1)); i < to; i++ {
				if t := g.dict.term(i); len(t) < 3*len(w) {
					if d := apart(r, []rune(t), most); d <= most {
						C = append(C, c{strings.Clone(t), d})
					}
				}
			}
		}
		slices.SortFunc(C, func(a, b c) int { return cmp.Or(a.d-b.d, cmp.Compare(a.t, b.t)) })
		C = slices.Compact(C)
		best, n := "", 0
		for k, x := range C {
			if best != "" && x.d > C[k-1].d {
				break
			}
			if m := sc.seen(x.t); m > n {
				best, n = x.t, m
			}
		}
		if best != "" {
			out[i] = best
		}
		sc.remember(mended(strings.Clone(w)), out[i])
	}
	return out
}

// literal finds passages by their words (BM25). All counts come from permitted passages only.
func (sc *Scope) literal(q []string, k int) []Hit {
	if sc.n == 0 {
		return nil
	}
	avg := max(1, float64(sc.tokens)/float64(sc.n))
	type tw struct {
		t string
		w float64
	}
	var T []tw
	rare := false
	uniq := map[string]bool{}
	for _, t := range q {
		if !uniq[t] {
			uniq[t] = true
			if df := sc.seen(t); df > 0 {
				T = append(T, tw{t, sc.idf(df)})
				rare = rare || df*5 < sc.n
			}
		}
	}
	slices.SortFunc(T, func(a, b tw) int { return cmp.Compare(a.t, b.t) }) // the same order of additions gives the same rounding
	var all []cand
	for g, b := range sc.bits {
		sum := make([]float64, g.n)
		var touched []uint32
		for _, t := range T {
			if rare && t.w < .7 { // words that are nearly everywhere cost time and say nothing
				continue
			}
			p, ok := g.dict.find(t.t)
			if !ok {
				continue
			}
			for _, x := range g.posts[p.off : p.off+p.n] {
				if i := x >> 8; has(b, i) {
					f := float64(x & 255)
					if sum[i] == 0 {
						touched = append(touched, i)
					}
					sum[i] += t.w * f * 2.2 / (f + 1.2*(.25+.75*float64(g.cum[i+1]-g.cum[i])/avg))
				}
			}
		}
		c := make([]cand, len(touched))
		for i, p := range touched {
			c[i] = cand{g, p, sum[p]}
		}
		all = append(all, best(c, k)...)
	}
	return sc.owners(best(all, k), k)
}
