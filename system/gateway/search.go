package main

import (
	"bytes"
	"cmp"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"maps"
	"math"
	"net/http"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"sync"
	"time"
	"unicode"
)

type Trace struct {
	Scope, Model, Find, Look, Release float64
	Route                             string
	Close                             float64  // closeness in meaning of the nearest passage, 1 = the same direction
	Unknown                           []string `json:"-"` // words of the question that no readable document contains
	Tables                            string   `json:"-"` // what table_query could do with the first passage
	Missing, Alike                    []string `json:"-"` // never written down: codes that no readable document contains, and readable codes that look alike
}

func ms(t time.Time) float64 { return float64(time.Since(t).Microseconds()) / 1000 }

// Weights are the few numbers that decide the order. They were chosen on one half of the test questions and checked on the other.
type Weights struct {
	Words, Cover, Rank, Exact, Names float64
	Pool                             int
	Both                             bool
}

var defaults = Weights{Words: .3, Cover: .25, Rank: 1, Exact: 1, Names: .5, Pool: 40, Both: true}

var errAway = errors.New("the question model is away")

type brainAnswer struct {
	V  []float32 `json:"v"`
	T  string    `json:"t"`
	TV []float32 `json:"tv"`
}

// Recent keeps the last questions of each person with their vectors, so that asking again, or the next page, costs nothing.
// It is never shared: a fast answer must not tell one person what another has asked.
type Recent struct {
	mu sync.Mutex
	m  map[int][]recentItem
}
type recentItem struct {
	key string
	at  time.Time
	b   *brainAnswer
}

const recentEach, recentPeople, recentFor = 32, 500, 10 * time.Minute

func (r *Recent) get(u int, key string) *brainAnswer {
	r.mu.Lock()
	defer r.mu.Unlock()
	for _, x := range r.m[u] {
		if x.key == key && time.Since(x.at) < recentFor {
			return x.b
		}
	}
	return nil
}
func (r *Recent) put(u int, key string, b *brainAnswer) {
	r.mu.Lock()
	defer r.mu.Unlock()
	if r.m == nil || len(r.m) >= recentPeople && r.m[u] == nil {
		r.m = map[int][]recentItem{}
	}
	l := slices.DeleteFunc(r.m[u], func(x recentItem) bool { return x.key == key || time.Since(x.at) >= recentFor })
	if len(l) >= recentEach {
		l = slices.Delete(l, 0, 1)
	}
	r.m[u] = append(l, recentItem{key, time.Now(), b})
}

// Turns lets one person have two questions at the model at a time. It works on three together, so there is always room for somebody else.
type Turns struct {
	mu sync.Mutex
	m  map[int]chan struct{}
}

func (t *Turns) take(ctx context.Context, u int) (func(), error) {
	t.mu.Lock()
	if t.m == nil {
		t.m = map[int]chan struct{}{}
	}
	c := t.m[u]
	if c == nil {
		c = make(chan struct{}, 2)
		t.m[u] = c
	}
	t.mu.Unlock()
	select {
	case c <- struct{}{}:
		return func() { <-c }, nil
	case <-ctx.Done():
		return nil, ctx.Err()
	}
}

// alive asks the model program whether it is there at all.
func (a *App) alive(ctx context.Context) bool {
	c, cancel := context.WithTimeout(ctx, time.Second)
	defer cancel()
	r, err := http.NewRequestWithContext(c, "GET", a.brain+"/", nil)
	if err != nil {
		return false
	}
	res, err := a.hc.Do(r)
	if err != nil {
		return false
	}
	res.Body.Close()
	return res.StatusCode == 200
}

// ask turns a question into a vector and, for Bangla without a translation from the caller, translates it.
func (a *App) ask(ctx context.Context, q, translated string, want bool, own []string) (out *brainAnswer, err error) {
	if a.memory != nil {
		if v, ok := a.memory.Load(q + "|" + translated); ok {
			return v.(*brainAnswer), nil
		}
		defer func() {
			if err == nil {
				a.memory.Store(q+"|"+translated, out)
			}
		}()
	}
	if u := user(ctx); u != nil {
		key := strings.Join(append([]string{q, translated, strconv.FormatBool(want)}, own...), "\x00")
		if b := a.recent.get(u.ID, key); b != nil {
			return b, nil
		}
		defer func() {
			if err == nil {
				a.recent.put(u.ID, key, out)
			}
		}()
	}
	if time.Now().UnixMilli() < a.away.Load() {
		return nil, errAway
	}
	free := func() {}
	if u := user(ctx); u != nil {
		c, cancel := context.WithTimeout(ctx, 4*time.Second)
		defer cancel()
		if free, err = a.turns.take(c, u.ID); err != nil {
			return nil, err
		}
	}
	defer func() {
		if err != nil && ctx.Err() == nil && !a.alive(ctx) { // one hard question says nothing about the next one
			a.away.Store(time.Now().Add(3 * time.Second).UnixMilli())
		}
	}()
	b, _ := json.Marshal(map[string]any{"q": q, "t": translated, "translate": want, "words": own})
	type reply struct {
		o   *brainAnswer
		err error
	}
	got := make(chan reply, 1)
	go func() { // the model works to the end even if nobody waits any more. Until then the turn is not free: hanging up must not make room for the next question
		defer free()
		o, err := a.model(b)
		got <- reply{o, err}
	}()
	select {
	case r := <-got:
		return r.o, r.err
	case <-ctx.Done():
		return nil, ctx.Err()
	}
}

func (a *App) model(b []byte) (*brainAnswer, error) {
	c, cancel := context.WithTimeout(context.Background(), 4*time.Second)
	defer cancel()
	r, err := http.NewRequestWithContext(c, "POST", a.brain+"/ask", bytes.NewReader(b))
	if err != nil {
		return nil, err
	}
	res, err := a.hc.Do(r)
	if err != nil {
		return nil, err
	}
	defer res.Body.Close()
	o := &brainAnswer{}
	if res.StatusCode != 200 || json.NewDecoder(res.Body).Decode(o) != nil || len(o.V) != dim || len(o.TV) != 0 && len(o.TV) != dim {
		return nil, errors.New("question model")
	}
	return o, nil
}

func share(s string) (bn, en int) {
	for _, r := range s {
		if isBn(r) {
			bn++
		} else if r < 128 && (r|32) >= 'a' && (r|32) <= 'z' {
			en++
		}
	}
	return
}

// only keeps the part of a permitted set whose documents are written in Bangla, or not.
func (sc *Scope) only(bn bool) *Scope {
	h := &sc.half[0]
	if bn {
		h = &sc.half[1]
	}
	h.once.Do(func() { h.sc = sc.written(bn) })
	return h.sc
}
func (sc *Scope) written(bn bool) *Scope {
	o := &Scope{docs: sc.docs, bits: map[*Segment][]uint64{}}
	for _, d := range sc.docs {
		if d.seg == nil || (d.Lang == "bn") != bn {
			continue
		}
		b := o.bits[d.seg]
		if b == nil {
			b = make([]uint64, (d.seg.n+63)/64)
			o.bits[d.seg] = b
		}
		for p := d.from; p < d.to; p++ {
			b[p>>6] |= 1 << (p & 63)
		}
		o.n += int(d.to - d.from)
		o.tokens += d.seg.tokens(d.from, d.to)
	}
	return o
}

// speaks reports whether some permitted document is written in the other language, so that a translation is worth its time.
func (sc *Scope) speaks(bn bool) bool {
	for _, d := range sc.docs {
		if (d.Lang == "bn") == bn && d.seg != nil {
			return true
		}
	}
	return false
}

// fuse joins ranked lists. The best hit of one list beats a middling hit of two.
func fuse(k int, lists []([]Hit), w []float64) []Hit {
	const c = 5
	sum, h := map[uint64]float64{}, map[uint64]Hit{}
	top := 0.
	for i, l := range lists {
		top += w[i] / (c + 1)
		for r, x := range l {
			t := x.text()
			sum[t] += w[i] / float64(c+r+1)
			if o, ok := h[t]; ok { // of several copies, the one whose title fits the words best speaks for all: words are the last list
				x.twins = twins(x, o)
			}
			h[t] = x
		}
	}
	out := make([]Hit, 0, len(h))
	for id, x := range h {
		x.score = sum[id] / top // 1 = first in every list
		out = append(out, x)
	}
	slices.SortFunc(out, hitOrder)
	if len(out) > k {
		out = out[:k]
	}
	return out
}

var sentence = regexp.MustCompile(`(?:[।!?]|[a-z0-9)]\.)\s+|\n`)

// telling holds what says which passage is meant, whatever else sounds alike: numbers and words of a question that only few permitted passages contain.
type telling struct {
	numbers []string // an amount, a date, a telephone number
	names   []string // a person, a firm, an unusual word, in Latin letters
}

// telling looks only at permitted passages: what nobody has written and what only closed documents hold is treated alike.
// Of a misspelt name, the spelling in the documents counts.
func (sc *Scope) telling(T []token) (out telling) {
	W := make([]string, len(T))
	for i, t := range T {
		W[i] = t.t
	}
	W = sc.mend(W)
	for i, t := range T {
		digits, letters := 0, 0
		for _, r := range t.t {
			if unicode.IsDigit(r) {
				digits++
			} else if unicode.IsLetter(r) {
				letters++
			}
		}
		to := &out.names
		if (t.kind == kNumber || t.kind == kCode) && letters == 0 && digits >= 3 {
			to = &out.numbers
		} else if first, _ := firstRune(t.t); t.kind != kWord || letters < 3 || isBn(first) { // in Bangla, endings make everyday words rare; names are found there without this (E2, E33)
			continue
		}
		if n := sc.seen(W[i]); n > 0 && n <= 50 && (n <= 3 || n*20 <= sc.n) && !slices.Contains(*to, W[i]) {
			*to = append(*to, W[i])
		}
	}
	return
}

// keepNumbers gives the words of a translation. If the translator wrote a rare number in another way ("5, 550, 525") or lost it, the numbers of the question itself count.
func keepNumbers(translated, asked []token, tell telling) (out []string) {
	lost := slices.ContainsFunc(tell.numbers, func(x string) bool {
		return !slices.ContainsFunc(translated, func(t token) bool { return t.t == x })
	})
	for _, t := range translated {
		if !lost || t.kind == kWord {
			out = append(out, t.t)
		}
	}
	for _, t := range asked {
		if lost && t.kind != kWord {
			out = append(out, t.t)
		}
	}
	return
}

// with adds the passages that hold a rare number or word to those that are looked at again, however far they are from the question in meaning.
func (sc *Scope) with(hits []Hit, tell telling) []Hit {
	var more []Hit
	for _, l := range [][]string{tell.numbers, tell.names} {
		if len(l) > 0 {
			more = append(more, sc.literal(l, 20)...)
		}
	}
	for _, h := range more {
		if !slices.ContainsFunc(hits, func(x Hit) bool { return x.text() == h.text() }) {
			h.score = 0
			hits = append(hits, h)
		}
	}
	return hits
}

// look reads the best passages again and scores how much of the question, weighted by rarity, stands together in one sentence.
// A sentence with a rare number or word of the question counts once more. It may stand in either language, also in a document that uses both: the wording that fits better counts.
func (a *App) look(ctx context.Context, sc *Scope, hits []Hit, q []string, tell telling, w Weights, wordings ...[]string) error {
	W := map[string]float64{}
	tot := 0.
	for _, t := range q {
		if _, ok := W[t]; !ok {
			W[t] = sc.idf(sc.seen(t))
		}
	}
	T := make([]string, 0, len(W))
	for t := range W {
		T = append(T, t)
	}
	slices.Sort(T)
	for _, t := range T {
		tot += W[t]
	}
	if tot == 0 || len(hits) == 0 {
		return nil
	}
	var said [][]weighted // the question in each wording; a word that no passage contains is left out: it says nothing about which one is meant
	if len(tell.numbers)+len(tell.names) > 0 {
		for _, words := range append(wordings, q) {
			var l []weighted
			for _, t := range words {
				if n := sc.seen(t); n > 0 && !slices.ContainsFunc(l, func(x weighted) bool { return x.t == t }) {
					l = append(l, weighted{t, sc.idf(n)})
				}
			}
			said = append(said, l)
		}
	}
	one := func(h *Hit) error {
		var txt string
		if err := a.chunkText.QueryRowContext(ctx, h.doc.Version, h.doc.seg.chunk[h.p]).Scan(&txt); err != nil {
			return err
		}
		head := map[string]bool{}
		for _, t := range terms(h.doc.Title) {
			head[t] = true
		}
		c, exact := 0., 0.
		for _, s := range sentence.Split(txt, -1) {
			in := map[string]bool{}
			for _, t := range terms(s) {
				in[t] = true
			}
			x := 0.
			for _, t := range T {
				if in[t] {
					x += W[t]
				} else if head[t] {
					x += W[t] * .8
				}
			}
			c = max(c, x/tot)
			by, here := w.Exact, func(t string) bool { return in[t] }
			if !slices.ContainsFunc(tell.numbers, here) {
				if by = w.Names; !slices.ContainsFunc(tell.names, here) {
					continue
				}
			}
			for _, words := range said {
				got, all := 0., 0.
				for _, x := range words {
					if all += x.w; in[x.t] {
						got += x.w
					} else if head[x.t] {
						got += x.w * .8
					}
				}
				if all > 0 {
					exact = max(exact, by*got/all)
				}
			}
		}
		h.score = w.Rank*h.score + w.Cover*c + exact
		return nil
	}
	const hands = 4 // passages are read by several hands at once
	var wg sync.WaitGroup
	var errs [hands]error
	for k := range hands {
		wg.Go(func() {
			for i := k; i < len(hits) && errs[k] == nil; i += hands {
				errs[k] = one(&hits[i])
			}
		})
	}
	wg.Wait()
	if err := errors.Join(errs[:]...); err != nil {
		return err
	}
	slices.SortFunc(hits, hitOrder)
	return nil
}

type Question struct{ Q, T string }

// closest records how near the best passage is to the question, on a scale where 1 is the same direction.
func (tr *Trace) closest(near []Hit) {
	if len(near) == 0 {
		return
	}
	h, n := near[0], 0.
	for _, x := range h.doc.seg.vecs[int(h.p)*dim : int(h.p+1)*dim] {
		n += float64(x) * float64(x)
	}
	if c := h.score / math.Sqrt(max(n, 1)); tr.Close == 0 || c < tr.Close { // of several questions, the least answered one
		tr.Close = c
	}
}

// words that say nothing about the subject of a question
var plain = func() map[string]bool {
	m := map[string]bool{}
	for _, w := range strings.Fields(`what which when where whose whom much many were does have been will would should could must this that these those there their they with from into about than then your show tell give find list please after before between during only also some each every more most less least very কোনটা কোথায় কীভাবে কিভাবে কেমন কতটা কতগুলো কতটুকু কোনটি কখন থেকে জন্য সম্পর্কে হয়েছে হয়েছিল করতে করার আছে ছিল হবে যাবে আমার আমাদের তাদের পর্যন্ত সর্বোচ্চ সর্বনিম্ন`) {
		m[w], m[base(normText(w))] = true, true
	}
	return m
}()

// unknown lists the words of a question, as they were written, that stand in no permitted passage.
func (sc *Scope) unknown(q string, mended []string) (out []string) {
	ok := map[string]bool{}
	for _, t := range mended {
		ok[t] = sc.seen(t) > 0
	}
	for i, t := range tokens(q) {
		if t.kind == kWord && i < len(mended) && !ok[mended[i]] && len([]rune(t.t)) > 3 && !plain[t.t] && !slices.Contains(out, t.t) {
			out = append(out, t.t)
		}
	}
	return
}

// codes gives the words of a question and says whether a code in it can be found. Codes written another way (EQ 1003, eq1003) are recognised if they exist.
func (sc *Scope) codes(T []token, tr *Trace) (words []string, code, only bool) {
	only = true
	letters := func(s string) bool { return strings.ContainsFunc(s, unicode.IsLetter) }
	for i := 0; i < len(T); i++ {
		t := T[i]
		if (t.kind == kWord || t.kind == kCode && letters(t.t)) && i+1 < len(T) && T[i+1].kind == kNumber && len(t.t) <= 8 {
			if x := t.t + "-" + T[i+1].t; sc.seen(x) > 0 { // EQ 1003
				words, code = append(words, x), true
				i++
				continue
			}
		}
		if t.kind == kCode && letters(t.t) {
			x := t.t
			if k := strings.IndexFunc(x, func(r rune) bool { return r >= '0' && r <= '9' }); k > 0 && x[k-1] != '-' && sc.seen(x) == 0 && sc.seen(x[:k]+"-"+x[k:]) > 0 {
				x = x[:k] + "-" + x[k:] // EQ1003
			} else if y := strings.ReplaceAll(x, "-", ""); y != x && sc.seen(x) == 0 && sc.seen(y) > 0 {
				x = y // COVID-19, written covid19 in the documents
			}
			words = append(words, x)
			if sc.seen(x) > 0 {
				code = true
			} else if !slices.Contains(tr.Missing, x) {
				tr.Missing = append(tr.Missing, x)
				tr.Alike = append(tr.Alike, sc.alike(x)...)
			}
			for i+1 < len(T) && T[i+1].kind == kPart { // the parts of an unknown code must not pull in other codes
				if i++; sc.seen(x) > 0 {
					words = append(words, T[i].t)
				}
			}
			continue
		}
		words = append(words, t.t)
		only = only && t.kind == kPart
	}
	return
}

// alike lists up to three codes in permitted passages that differ from an unknown one in a single character.
func (sc *Scope) alike(x string) (out []string) {
	r := []rune(x)
	for g := range sc.bits {
		for i, to := g.dict.from(string(r[0])), g.dict.from(string(r[0]+1)); i < to; i++ {
			t := g.dict.term(i)
			if len(t) >= len(x)-1 && len(t) <= len(x)+1 && t[0] == x[0] && strings.ContainsAny(t, "0123456789") && !slices.Contains(out, t) && apart(r, []rune(t), 1) == 1 && sc.seen(t) > 0 {
				out = append(out, strings.Clone(t))
			}
		}
	}
	slices.Sort(out)
	return out[:min(3, len(out))]
}

// find ranks passages for one question. It never sees anything outside sc.
func (a *App) find(ctx context.Context, sc *Scope, in Question, k int, w Weights, tr *Trace) ([]Hit, error) {
	pool := w.Pool
	q := normText(in.Q)
	T := tokens(q)
	if len(T) == 0 || sc.n == 0 {
		return nil, nil
	}
	// Decided by permitted passages only: a hidden code is treated exactly like one that does not exist.
	words, code, only := sc.codes(T, tr)
	if only && !code {
		tr.Route = "code"
		return nil, nil // nothing but codes that no readable document contains: no other passage can answer that
	}
	tell := sc.telling(T)
	if code {
		tr.Route = "code"
		t := time.Now()
		h := fuse(pool, [][]Hit{sc.literal(words, 100)}, []float64{1})
		tr.Find += ms(t)
		t = time.Now()
		err := a.look(ctx, sc, h, words, tell, w)
		tr.Look += ms(t)
		return h, err
	}
	tr.Route = "meaning"
	words = sc.mend(words)
	tr.Unknown = append(tr.Unknown, sc.unknown(q, words)...)
	bn, en := share(q)
	t := time.Now()
	b, err := a.ask(ctx, q, normText(in.T), sc.speaks(bn < en), a.st.cur.Load().ownWords(q))
	tr.Model += ms(t)
	if err != nil { // the model is away: words still work, and the answer says so
		if ctx.Err() != nil {
			return nil, ctx.Err()
		}
		tr.Route = "words only"
		h := fuse(pool, [][]Hit{sc.literal(words, 100)}, []float64{1})
		return h, a.look(ctx, sc, h, words, tell, w)
	}
	t = time.Now()
	mostly := bn >= en && bn > 0
	var out []Hit
	if b.T != "" && len(b.TV) == dim {
		// Every document is compared with the question in its own language; closeness and word scores are on one scale, so both sorts compete fairly.
		same, other, T2 := sc.only(mostly), sc.only(!mostly), sc.mend(keepNumbers(tokens(b.T), T, tell))
		near := join(100, scaled(same.near(b.V, a.mean, 100, 3000), unit(b.V, a.mean)), scaled(other.near(b.TV, a.mean, 100, 3000), unit(b.TV, a.mean)))
		tr.closest(near)
		out = fuse(w.Pool, [][]Hit{
			near,
			join(100, scaled(same.literal(words, 100), sc.most(words)), scaled(other.literal(T2, 100), sc.most(T2)))}, []float64{1, w.Words})
		out = sc.with(out, tell)
		tr.Find += ms(t)
		t = time.Now()
		var h1, h2 []Hit
		for _, h := range out {
			if (h.doc.Lang == "bn") == mostly {
				h1 = append(h1, h)
			} else {
				h2 = append(h2, h)
			}
		}
		e1 := a.look(ctx, sc, h1, words, tell, w, T2)
		e2 := a.look(ctx, sc, h2, T2, tell, w, words)
		if err := errors.Join(e1, e2); err != nil {
			return nil, err
		}
		out = append(h1, h2...)
		slices.SortFunc(out, hitOrder)
		if w.Both {
			out = both(out, nil, k)
		}
	} else {
		near := scaled(sc.near(b.V, a.mean, 100, 3000), unit(b.V, a.mean))
		tr.closest(near)
		out = sc.with(fuse(w.Pool, [][]Hit{near, sc.literal(words, 100)}, []float64{1, w.Words}), tell)
		other := sc.only(!mostly)
		var o []Hit
		if other.n > 0 && other.n < sc.n {
			o = other.near(b.V, a.mean, 10, 3000)
		}
		tr.Find += ms(t)
		t = time.Now()
		err := a.look(ctx, sc, out, words, tell, w)
		if err != nil {
			return nil, err
		}
		out = both(out, o, k)
	}
	tr.Look += ms(t)
	return out, nil
}

// unit is what the closeness of a question to its own direction would be: it puts two questions on one scale.
func unit(q, mean []float32) float64 {
	n := 0.
	for i, x := range q {
		d := float64(x - mean[i])
		n += d * d
	}
	return math.Sqrt(n) * 4096
}

// most is the highest word score a passage could reach for these words.
func (sc *Scope) most(q []string) float64 {
	s, u := 0., map[string]bool{}
	for _, t := range q {
		if !u[t] {
			u[t] = true
			s += sc.idf(sc.seen(t)) * 2.2
		}
	}
	return s
}
func scaled(h []Hit, by float64) []Hit {
	for i := range h {
		h[i].score /= max(by, 1e-9)
	}
	return h
}
func join(k int, l ...[]Hit) []Hit {
	h := slices.Concat(l...)
	slices.SortFunc(h, hitOrder)
	h = copies(h)
	return h[:min(k, len(h))]
}

// both makes sure that the first five places hold two passages in each language, if there are any that fit. Otherwise a good answer
// in the other language could stand behind many half-fitting passages in the language of the question.
func both(all []Hit, extra []Hit, k int) []Hit {
	head := min(k, 5, len(all))
	want := 2
	if k < 5 {
		want = k / 3
	}
	out := slices.Clone(all[:head])
	rest := all[head:]
	same := func(x Hit) func(Hit) bool { return func(y Hit) bool { return x.text() == y.text() } }
	for _, bn := range []bool{true, false} {
		n := 0
		for _, h := range out {
			if (h.doc.Lang == "bn") == bn {
				n++
			}
		}
		for _, h := range slices.Concat(rest, extra) {
			if n >= want {
				break
			}
			if (h.doc.Lang == "bn") != bn || slices.ContainsFunc(out, same(h)) {
				continue
			}
			if len(out) >= min(k, 5) { // the lowest place of the other sort makes room
				for i := len(out) - 1; i >= 0; i-- {
					if (out[i].doc.Lang == "bn") != bn {
						out = slices.Delete(out, i, i+1)
						break
					}
				}
			}
			out = append(out, h)
			n++
		}
	}
	for _, h := range all {
		if !slices.ContainsFunc(out, same(h)) {
			out = append(out, h)
		}
	}
	return out
}

// sameSay: do two passages of related documents say nearly the same? The handbooks of two years have much in common, but what stands in only one of them must not be left out.
func sameSay(a, b Hit) bool {
	s, t := a.doc.seg, b.doc.seg
	if a.text() == b.text() || !has(s.has, a.p) || !has(t.has, b.p) {
		return true
	}
	x, y := s.vecs[int(a.p)*dim:][:dim], t.vecs[int(b.p)*dim:][:dim]
	var xy, xx, yy int
	for i := range x {
		xy, xx, yy = xy+int(x[i])*int(y[i]), xx+int(x[i])*int(x[i]), yy+int(y[i])*int(y[i])
	}
	return float64(xy) >= .6*math.Sqrt(float64(xx)*float64(yy))
}

type weighted struct {
	t string
	w float64
}

// weights gives, for each question, its words and how much each one says.
func (sc *Scope) weights(qs []Question) (W [][]weighted) {
	for _, q := range qs {
		for _, s := range []string{q.Q, q.T} {
			var w []weighted
			for _, t := range tokens(s) {
				if n := sc.seen(t.t); n > 0 && !slices.ContainsFunc(w, func(x weighted) bool { return x.t == t.t }) {
					w = append(w, weighted{t.t, sc.idf(n)})
				}
			}
			if len(w) > 0 {
				W = append(W, w)
			}
		}
	}
	return
}

// adds: does h answer more of a question than l does? Then it keeps a place of its own, although its document is a version of the other one.
func (sc *Scope) adds(l, h Hit, W [][]weighted) bool {
	for _, w := range W {
		more, all := 0., 0.
		for _, x := range w {
			if all += x.w; h.holds(x.t) && !l.holds(x.t) {
				more += x.w
			}
		}
		if more > .15*all {
			return true
		}
	}
	return false
}

func (h Hit) holds(t string) bool {
	p, ok := h.doc.seg.dict.find(t)
	if !ok {
		return false
	}
	_, ok = slices.BinarySearchFunc(h.doc.seg.posts[p.off:p.off+p.n], h.p, func(x, i uint32) int { return cmp.Compare(x>>8, i) })
	return ok
}

// families joins copies and versions of the same content, so that they share one place. Only links between permitted documents count. A paper of another day does not speak for this one.
func (a *App) families(ctx context.Context, sc *Scope, hits []Hit, qs []Question) (out []Hit, also map[uint64][]DocRef, err error) {
	also = map[uint64][]DocRef{}
	ids := map[int]bool{}
	for _, h := range hits {
		ids[h.doc.ID] = true
	}
	kin := map[int]map[int]string{}
	newer := map[[2]int]bool{} // the first is newer than the second
	q, _ := json.Marshal(slices.Sorted(maps.Keys(ids)))
	rows, err := a.st.db.QueryContext(ctx, `SELECT l.a,l.b,l.type,COALESCE(l.why->>'newer','') FROM json_each(?1) x CROSS JOIN json_each(?1) y CROSS JOIN links l ON l.a=x.value AND l.b=y.value AND l.type IN('duplicate','changed_copy','near_duplicate','version_of') AND (l.why->>'newer' IS NULL OR l.why->>'newer'='unclear' OR l.why->>'replaces') ORDER BY 1,2,3`, string(q))
	if err != nil {
		return nil, nil, err
	}
	for rows.Next() {
		var x, y int
		var t, n string
		if err := rows.Scan(&x, &y, &t, &n); err != nil {
			rows.Close()
			return nil, nil, err
		}
		for _, p := range [][2]int{{x, y}, {y, x}} {
			if kin[p[0]] == nil {
				kin[p[0]] = map[int]string{}
			}
			kin[p[0]][p[1]] = t
		}
		if n == "this" {
			newer[[2]int{x, y}] = true
		} else if n == "other" {
			newer[[2]int{y, x}] = true
		}
	}
	if err := errors.Join(rows.Err(), rows.Close()); err != nil {
		return nil, nil, err
	}
	var W [][]weighted
	if len(kin) > 0 {
		W = sc.weights(qs)
	}
	var lead []Hit
	for _, h := range hits {
		for _, d := range h.twins {
			also[h.text()] = append(also[h.text()], DocRef{d.Handle, d.Title, "same text"})
		}
	}
	for _, h := range hits {
		placed := false
		for i, l := range lead {
			if t, ok := kin[l.doc.ID][h.doc.ID]; ok && sameSay(l, h) && !sc.adds(l, h, W) {
				up, down := newer[[2]int{h.doc.ID, l.doc.ID}], newer[[2]int{l.doc.ID, h.doc.ID}]
				if !up && !down && (t == "near_duplicate" || t == "changed_copy") { // the same form filled in for somebody else: both papers count
					continue
				}
				if up && !sc.adds(h, l, W) { // the newer version speaks, the older one is named beside it
					lead[i], h, l = h, l, h
					if k, old := l.text(), h.text(); k != old {
						also[k] = append(also[k], also[old]...)
						delete(also, old)
					}
					up, down = false, true
				}
				if up {
					t = "newer version"
				} else if down {
					t = "older version"
				}
				if k := l.text(); !slices.ContainsFunc(also[k], func(r DocRef) bool { return r.Document == h.doc.Handle }) {
					also[k] = append(also[k], DocRef{h.doc.Handle, h.doc.Title, t})
				}
				placed = true
				break
			}
		}
		if !placed {
			lead = append(lead, h)
		}
	}
	return lead, also, nil
}

// search answers one to four questions. If the person lost anything while it worked, it starts anew, so that neither the passages nor
// the advice beside them say anything that the rights at the end would not allow.
func (a *App) search(ctx context.Context, u *User, qs []Question, k int, w Weights, tr *Trace) ([]Evidence, *Scope, error) {
	for range 5 {
		*tr = Trace{}
		ev, from, last, err := a.answer(ctx, u, qs, k, w, tr)
		if err != nil {
			return nil, nil, err
		}
		n, err := a.st.snap(ctx)
		if err != nil {
			return nil, nil, err
		}
		now, err := usable(n, u, a.st.now())
		if err != nil {
			return nil, nil, err
		}
		if now == from || now.covers(from) {
			return ev, last, nil
		}
	}
	return nil, nil, errBusy
}

// answer works from one picture of the rights, then checks the rights again before anything leaves.
func (a *App) answer(ctx context.Context, u *User, qs []Question, k int, w Weights, tr *Trace) ([]Evidence, *Scope, *Scope, error) {
	t := time.Now()
	n, err := a.st.snap(ctx)
	if err != nil {
		return nil, nil, nil, err
	}
	sc, err := usable(n, u, a.st.now())
	if err != nil {
		return nil, nil, nil, err
	}
	tr.Scope = ms(t)
	var hits []Hit
	var lists [][]Hit
	for _, q := range qs {
		if ctx.Err() != nil { // nobody waits for this answer any more
			return nil, nil, nil, ctx.Err()
		}
		h, err := a.find(ctx, sc, q, k, w, tr)
		if err != nil {
			return nil, nil, nil, err
		}
		lists = append(lists, h)
	}
	if len(lists) == 1 {
		hits = lists[0]
	} else { // several questions take turns
		used := map[uint64]bool{}
		for i := 0; i < 40; i++ {
			for _, l := range lists {
				if i < len(l) && !used[l[i].text()] {
					used[l[i].text()] = true
					hits = append(hits, l[i])
				}
			}
		}
	}
	t = time.Now()
	defer func() { tr.Release = ms(t) }()
	hits = hits[:min(len(hits), max(3*k, 20))]
	hits, also, err := a.families(ctx, sc, hits, qs)
	if err != nil {
		return nil, nil, nil, err
	}
	if len(hits) > k {
		hits = hits[:k]
	}
	if a.pause > 0 {
		time.Sleep(a.pause)
	}
	out, vers := []Evidence{}, []int64{}
	for _, h := range hits {
		e, err := a.evidence(ctx, h.doc, h.doc.Version, h.doc.N, int(h.doc.seg.first[h.p]), int(h.doc.seg.last[h.p]))
		if err != nil {
			return nil, nil, nil, err
		}
		e.AlsoIn, e.Where = also[h.text()], joined(e.Where)
		out, vers = append(out, *e), append(vers, h.doc.Version)
	}
	// The text is in hand. What was taken away in the meantime is removed now.
	m, err := a.st.snap(ctx)
	if err != nil {
		return nil, nil, nil, err
	}
	last, err := usable(m, u, a.st.now())
	if err != nil {
		return nil, nil, nil, err
	}
	keep := out[:0]
	for i, e := range out {
		if d := last.byH[e.Document]; d != nil && d.Version == vers[i] {
			e.AlsoIn = slices.DeleteFunc(e.AlsoIn, func(r DocRef) bool { return last.byH[r.Document] == nil })
			keep = append(keep, e)
		}
	}
	if err := a.connections(ctx, last, keep); err != nil {
		return nil, nil, nil, err
	}
	if tr.Tables, err = a.countable(ctx, last, keep); err != nil {
		return nil, nil, nil, err
	}
	return keep, sc, last, nil
}

// usable is what this person may find and also read: a search neither uses nor mentions anything else.
func usable(n *Snap, u *User, now int64) (*Scope, error) {
	read, err := n.scope(u, "excerpt", now)
	if err != nil {
		return nil, err
	}
	find, err := n.scope(u, "search", now)
	return joint(read, find), err
}

// countable says how a passage that is part of a table can be calculated with, and over how many documents. It looks through the documents of this person, never
// through all with these columns: otherwise the time would tell how many there are that this person may not see.
func (a *App) countable(ctx context.Context, sc *Scope, ev []Evidence) (string, error) {
	i := slices.IndexFunc(ev[:min(len(ev), 3)], func(e Evidence) bool { return e.rows })
	if i < 0 {
		return "", nil
	}
	d := sc.byH[ev[i].Document]
	o := "Rows of a table are among the passages. For a total, a count, the largest value or a selection call table_query with document " + d.Handle + "; it reads all rows."
	if len(d.sigs) == 0 || slices.ContainsFunc(d.sigs, func(s string) bool { return s != d.sigs[0] }) { // tables of several sorts: contents tells more
		return o, nil
	}
	n := 0
	for _, x := range sc.docs {
		if slices.Contains(x.sigs, d.sigs[0]) {
			n++
		}
	}
	if n < 2 {
		return o, nil
	}
	var cols string
	if err := a.st.db.QueryRowContext(ctx, `SELECT cols FROM tabs WHERE version=? ORDER BY t LIMIT 1`, d.Version).Scan(&cols); err != nil {
		return "", err
	}
	var c []string
	if json.Unmarshal([]byte(cols), &c) == nil {
		o += fmt.Sprintf(" %d documents have a table with the same columns (%s): all_files_with_same_columns=true calculates over all of them at once.", n, strings.Join(shortNames(c), ", "))
	}
	return o, nil
}

func byScore[T any](s []T, f func(T) float64) {
	slices.SortStableFunc(s, func(a, b T) int { return cmp.Compare(f(b), f(a)) })
}
