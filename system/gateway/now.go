package main

import (
	"cmp"
	"context"
	"crypto/rand"
	"database/sql"
	"encoding/json"
	"errors"
	"maps"
	"math"
	"slices"
	"strconv"
	"strings"
	"sync"
	"unicode"
	"unicode/utf8"
)

// What an old citation says today. A citation always opens the version it was made from; the person who relies on it must learn that there is a newer one.

type Newer struct {
	Old     string `json:"evidence_id" jsonschema:"the citation of an older version"`
	Version int    `json:"current_version"`
	Doc     string `json:"document,omitempty" jsonschema:"if the newer version is a file of its own"`
	Title   string `json:"title,omitempty"`
	ID      string `json:"current_evidence_id,omitempty"`
	Text    string `json:"current_text,omitempty"`
	Note    string `json:"note"`
	maybe   bool   // a later paper of the same name, perhaps for another day: it does not make this one wrong
}

// link is one connection of a document to another one that this person may see.
type link struct {
	a, b, o int
	kind    string
	conf    float64
	why     []byte
}

// links gives the connections of a document. First only the numbers of the other documents are fetched, all in one piece, and those that this person may not see
// are left out. So connections to closed documents cost next to nothing, and the time of an answer does not tell that they exist.
func (a *App) links(ctx context.Context, sc *Scope, id int, kinds ...string) (L []link, err error) {
	var p, q sql.NullString
	if err := a.st.db.QueryRowContext(ctx, `SELECT (SELECT group_concat(b) FROM links WHERE a=?1),(SELECT group_concat(a) FROM links WHERE b=?1 AND a<>?1)`, id).Scan(&p, &q); err != nil {
		return nil, err
	}
	ends := [2][]int{{}, {}}
	for k, s := range []string{p.String, q.String} {
		for x := range strings.SplitSeq(s, ",") {
			if o, err := strconv.Atoi(x); err == nil && sc.docs[o] != nil {
				ends[k] = append(ends[k], o)
			}
		}
	}
	if len(ends[0])+len(ends[1]) == 0 {
		return nil, nil
	}
	to, _ := json.Marshal(slices.Compact(slices.Sorted(slices.Values(ends[0]))))
	from, _ := json.Marshal(slices.Compact(slices.Sorted(slices.Values(ends[1]))))
	rows, err := a.st.db.QueryContext(ctx, `SELECT l.a,l.b,l.type,l.conf,l.why FROM json_each(?2) j CROSS JOIN links l ON l.a=?1 AND l.b=j.value UNION ALL SELECT l.a,l.b,l.type,l.conf,l.why FROM json_each(?3) j CROSS JOIN links l ON l.a=j.value AND l.b=?1`, id, string(to), string(from))
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	for rows.Next() {
		var l link
		if err := rows.Scan(&l.a, &l.b, &l.kind, &l.conf, &l.why); err != nil {
			return nil, err
		}
		if l.o = l.a + l.b - id; len(kinds) == 0 || slices.Contains(kinds, l.kind) {
			L = append(L, l)
		}
	}
	return L, rows.Err()
}

// successor finds the file that is the newest version of a document, by way of the files in between. sure: the names say that one replaces the other, by a version
// number or a word such as draft. A later date alone does not: the receipt of February does not replace that of January.
func (a *App) successor(ctx context.Context, sc *Scope, d *Doc) (o *Doc, because string, sure bool, err error) {
	start, err := a.links(ctx, sc, d.ID, "version_of", "changed_copy", "near_duplicate", "duplicate")
	if err != nil || len(start) == 0 {
		return nil, "", false, err
	}
	for _, sure = range []bool{true, false} {
		o, because = nil, ""
		at, been := d, map[int]bool{d.ID: true}
		for range 20 {
			L := start
			if at != d {
				if L, err = a.links(ctx, sc, at.ID, "version_of", "changed_copy", "near_duplicate", "duplicate"); err != nil {
					return nil, "", false, err
				}
			}
			var next *Doc
			var why string
			for _, l := range L {
				var w struct {
					Newer, Because string
					Replaces       bool
				}
				if json.Unmarshal(l.why, &w) != nil || sure && !w.Replaces || (w.Newer != "this" || l.a == at.ID) && (w.Newer != "other" || l.b == at.ID) || been[l.o] {
					continue
				}
				if x := sc.docs[l.o]; next == nil || x.Added > next.Added || x.Added == next.Added && x.ID > next.ID {
					next, why = x, w.Because
				}
			}
			if next == nil {
				break
			}
			at, o, because = next, next, why
			been[at.ID] = true
		}
		if o != nil {
			return o, because, sure, nil
		}
	}
	return nil, "", false, nil
}

// present is what a current version says, as far as it is needed for the citations of one request. A short text is compared as a whole. Of a long one the
// passages that belong to the citations and to the numbers of the draft are looked up in the index, so that a book costs no more than a letter.
type present struct {
	d     *Doc
	whole bool
	need  map[uint32]bool // passages
	facts src
}
type presents struct {
	docs map[int]*present
	next map[int]*after // the newer file of a document is looked up once for all citations: the time does not tell how many connections there are
}
type after struct {
	o    *Doc
	why  string
	sure bool
}

const wholeWords = 12000 // about 25 pages

func (P *presents) of(d *Doc) *present {
	if P.docs == nil {
		P.docs, P.next = map[int]*present{}, map[int]*after{}
	}
	p := P.docs[d.ID]
	if p == nil {
		p = &present{d: d, need: map[uint32]bool{}, whole: d.seg == nil || d.seg.tokens(d.from, d.to) <= wholeWords}
		P.docs[d.ID] = p
	}
	return p
}
func (P *presents) after(ctx context.Context, a *App, sc *Scope, d *Doc) (*after, error) {
	P.of(d)
	if x := P.next[d.ID]; x != nil {
		return x, nil
	}
	o, why, sure, err := a.successor(ctx, sc, d)
	if err != nil {
		return nil, err
	}
	P.next[d.ID] = &after{o, why, sure}
	return P.next[d.ID], nil
}

// best finds the passages that are most like a text, by the index. must: a number that has to stand in it.
func (p *present) best(text, must string, most int) (out []uint32) {
	g, title := p.d.seg, map[string]bool{}
	if g == nil || p.d.to == p.d.from {
		return nil
	}
	for _, t := range terms(p.d.Title) { // the index has the words of the title in every passage
		title[t] = true
	}
	want := map[string]bool{}
	for _, t := range terms(text) {
		if !title[t] {
			want[t] = true
		}
	}
	each := func(t string, f func(i uint32)) {
		if x, ok := g.dict.find(t); ok {
			L := g.posts[x.off : x.off+x.n]
			k, _ := slices.BinarySearch(L, p.d.from<<8)
			for ; k < len(L) && L[k]>>8 < p.d.to; k++ {
				f(L[k]>>8 - p.d.from)
			}
		}
	}
	n, rare := make([]uint32, p.d.to-p.d.from), make([]float32, p.d.to-p.d.from)
	for _, t := range slices.Sorted(maps.Keys(want)) { // a word that stands in few passages says more about which one is meant
		df := 0
		each(t, func(uint32) { df++ })
		w := float32(math.Log(1 + float64(len(n))/float64(df+1)))
		each(t, func(i uint32) { n[i]++; rare[i] += w })
	}
	type hit struct {
		i uint32
		c float64
	}
	var H []hit
	add := func(i uint32, least float64) {
		size := float64(g.tokens(p.d.from+i, p.d.from+i+1))
		if c := float64(n[i]) / float64(max(1, len(want))); c > least { // of two that fit equally well, the shorter one
			H = append(H, hit{i, float64(rare[i]) - .001*size/(size+1)})
		}
	}
	if must != "" {
		each(must, func(i uint32) { add(i, -1) })
	} else {
		for i := range n {
			add(uint32(i), .3)
		}
	}
	slices.SortFunc(H, func(a, b hit) int { return cmp.Or(cmp.Compare(b.c, a.c), cmp.Compare(a.i, b.i)) })
	for _, h := range H[:min(most, len(H))] {
		out = append(out, p.d.from+h.i)
	}
	return out
}
func (p *present) want(L []uint32) {
	for _, k := range L {
		p.need[k] = true
	}
}

// load brings the text together. headings of tables are marked, and stand above the rows that are taken from below them.
func (p *present) load(ctx context.Context, a *App) error {
	ranges := [][2]int{{0, 1 << 40}}
	if !p.whole {
		ranges = nil
		for _, k := range slices.Sorted(maps.Keys(p.need)) {
			f, l := int(p.d.seg.first[k]), int(p.d.seg.last[k])
			if n := len(ranges); n > 0 && f <= ranges[n-1][1]+1 {
				ranges[n-1][1] = max(ranges[n-1][1], l)
			} else {
				ranges = append(ranges, [2]int{f, l})
			}
		}
	}
	var text, marked strings.Builder
	for _, r := range ranges {
		if r[0] > 0 {
			h, err := a.heading(ctx, p.d.Version, r[0])
			if err != nil {
				return err
			}
			marked.WriteString(h)
		}
		rows, err := a.st.db.QueryContext(ctx, `SELECT txt,kind FROM spans WHERE version=? AND i BETWEEN ? AND ? ORDER BY i`, p.d.Version, r[0], r[1])
		if err != nil {
			return err
		}
		for rows.Next() {
			var s, kind string
			if err := rows.Scan(&s, &kind); err != nil {
				rows.Close()
				return err
			}
			text.WriteString(s + "\n")
			if kind == "table_header" {
				marked.WriteString(headMark)
			}
			marked.WriteString(s + "\n")
		}
		if err := errors.Join(rows.Err(), rows.Close()); err != nil {
			return err
		}
	}
	p.facts.raw, p.facts.marked = text.String(), marked.String()
	return nil
}

const headMark = "\x1e"

// heading gives the headings of the table to which a row belongs, as a marked line; nothing if it is no row of a table.
func (a *App) heading(ctx context.Context, version int64, i int) (string, error) {
	var h sql.NullString
	err := a.st.db.QueryRowContext(ctx, `SELECT CASE WHEN (SELECT kind FROM spans WHERE version=?1 AND i=?2)='row' THEN (SELECT txt FROM spans INDEXED BY spans_cols WHERE version=?1 AND i<?2 AND kind='table_header' ORDER BY i DESC LIMIT 1) END`, version, i).Scan(&h)
	if err != nil || h.String == "" {
		return "", err
	}
	return headMark + h.String + "\n", nil
}

// blocks cuts a long citation into pieces of about 800 bytes at the ends of lines.
func blocks(text string) (out []string) {
	b := ""
	for _, l := range strings.Split(text, "\n") {
		if b += l + "\n"; len(b) >= 800 {
			out, b = append(out, b), ""
		}
	}
	if strings.TrimSpace(b) != "" {
		out = append(out, b)
	}
	return out
}

// later says whether something newer than a citation exists: another file that is its newer version, or a newer version of the document itself. nil: nothing newer.
// now is what the newer one says, once it is loaded; nil if it does not make the older one wrong.
func (a *App) later(ctx context.Context, sc *Scope, P *presents, d *Doc, ver int64, id, text string) (n *Newer, now *src, err error) {
	z, err := P.after(ctx, a, found(ctx, sc), d)
	if err != nil {
		return nil, nil, err
	}
	if z.o != nil && z.sure {
		p := P.of(z.o)
		if n, err = a.today(ctx, p, id, text); err != nil {
			return nil, nil, err
		}
		n.Doc, n.Title, n.Note = z.o.Handle, z.o.Title, "There is a newer file: "+z.o.Title+" ("+z.why+"). Compare, and say which one the answer rests on."
		if n.ID == "" {
			n.Note += " It has no such passage."
		}
		return n, &p.facts, nil
	}
	if ver != d.Version {
		p := P.of(d)
		var same bool // the file was only read once more
		if err = a.st.db.QueryRowContext(ctx, `SELECT (SELECT sha FROM versions WHERE id=?)=(SELECT sha FROM versions WHERE id=?)`, ver, d.Version).Scan(&same); err != nil {
			return nil, nil, err
		}
		if same {
			if same, err = a.still(ctx, p, text); err != nil {
				return nil, nil, err
			}
		}
		if !same {
			n, err = a.today(ctx, p, id, text)
			return n, &p.facts, err
		}
	}
	if z.o == nil {
		return nil, nil, nil
	}
	return &Newer{Old: id, Version: z.o.N, Doc: z.o.Handle, Title: z.o.Title, maybe: true, Note: "There is a later file of this kind: " + z.o.Title + " (" + z.why + "). If it replaces this one, use it. If each stands for its own day, month or year, both hold."}, nil, nil
}

// still: does the current version hold this text word for word?
func (a *App) still(ctx context.Context, p *present, text string) (bool, error) {
	for _, b := range blocks(text) {
		k := p.best(b, "", 1)
		if len(k) == 0 {
			return false, nil
		}
		g := p.d.seg
		e, err := a.evidence(ctx, p.d, p.d.Version, p.d.N, int(g.first[max(p.d.from, k[0]-min(k[0], 2))]), int(g.last[min(p.d.to-1, k[0]+2)]))
		if err != nil || !strings.Contains(normText(e.Text), normText(b)) {
			return false, err
		}
	}
	return true, nil
}

// today finds the passage of a current version that says the same thing as a passage of an older one.
func (a *App) today(ctx context.Context, p *present, old, text string) (*Newer, error) {
	n := &Newer{Old: old, Version: p.d.N, Note: "This citation belongs to an older version of the document. Use the current text."}
	if k := p.best(text, "", 1); len(k) == 0 {
		n.Note = "This citation belongs to an older version of the document. The current version has no such passage any more."
	} else {
		p.want(k)
		e, err := a.evidence(ctx, p.d, p.d.Version, p.d.N, int(p.d.seg.first[k[0]]), int(p.d.seg.last[k[0]]))
		if err != nil {
			return nil, err
		}
		n.ID, n.Text = e.ID, cut(e.Text, 800)
	}
	if !p.whole {
		for _, b := range blocks(text) {
			p.want(p.best(b, "", 1))
		}
	}
	return n, nil
}

// stand is one number, date or code in a text, and what it is said of.
type stand struct {
	keys       []string
	code       bool
	line       int
	near       map[string]bool // the words beside it, in the same cell or sentence
	head       map[string]bool // the heading of its column
	unit       string          // months or weeks, taka or dollars, if it is written directly beside it
	col, width int             // its place in a row of a table, and the number of cells there
}

// Words that say nothing about what a number means.
var little = func() map[string]bool {
	m := map[string]bool{}
	for _, w := range strings.Fields("the a an is are was were be been of for to in on at by per and or with from this that it its as will shall must may has have had not no than up taka tk bdt usd eur percent day week month year hour daily weekly monthly yearly টাকা দিন মাস বছর ও এবং এর এই হয় হবে জন্য থেকে মধ্যে প্রতি একটি শতাংশ") {
		m[base(normText(w))] = true
	}
	return m
}()

var unitOf = func() map[string]string {
	m := map[string]string{}
	for _, l := range []string{"day দিন", "week সপ্তাহ", "month মাস", "year বছর", "hour ঘণ্টা", "percent শতাংশ", "taka tk bdt টাকা", "usd dollar ডলার", "eur euro ইউরো", "kg কেজি", "tonne ton টন"} {
		F := strings.Fields(l)
		for _, w := range F {
			m[base(normText(w))] = F[0]
		}
	}
	return m
}()

// goesOn: is the next line of a text the rest of a sentence?
func goesOn(a, b string) bool {
	a, b = strings.TrimSpace(a), strings.TrimSpace(b)
	if a == "" || b == "" || len(a) > 2000 || strings.Contains(b, " | ") || strings.HasPrefix(b, headMark) {
		return false
	}
	last, _ := utf8.DecodeLastRuneInString(a)
	first, _ := utf8.DecodeRuneInString(b)
	return !strings.ContainsRune(".।!?:;", last) && (unicode.IsLower(first) || unicode.IsDigit(first))
}

// standsIn lists the numbers, dates and codes of a text, and for each line all of its words, numbers and codes.
func standsIn(text string) (S []stand, lines []map[string]bool) {
	var before []string // the last words of the line before
	var heads []map[string]bool
	L := strings.Split(text, "\n")
	for i := 0; i < len(L); i++ {
		l := L[i]
		row := strings.Contains(l, " | ")
		var sents []string
		if row {
			head := strings.HasPrefix(l, headMark)
			if l = strings.TrimPrefix(l, headMark); head || heads == nil && !strings.ContainsFunc(l, unicode.IsDigit) {
				heads = nil
				for _, c := range strings.Split(l, " | ") {
					m := map[string]bool{}
					for _, t := range terms(c) {
						m[t] = true
					}
					heads = append(heads, m)
				}
			}
			sents = []string{l}
		} else {
			heads = nil
			for l = strings.TrimPrefix(l, headMark); i+1 < len(L) && goesOn(l, L[i+1]); i++ {
				l += " " + L[i+1]
			}
			sents = splitKeep(l)
		}
		for _, x := range sents {
			all, words := map[string]bool{}, []string{}
			cells, width := []string{x}, 0
			if row {
				cells = strings.Split(x, " | ")
				width = len(cells)
			}
			for c, y := range cells {
				var run []string // words since the last number of this cell
				open := -1       // the number that still takes the words behind it
				last := ""       // the unit just before
				for _, t := range tokens(isoDays(y)) {
					if t.kind == kPart {
						continue
					}
					all[t.t] = true
					if t.kind == kWord {
						last = unitOf[t.t]
						if open >= 0 && len(run) == 0 && S[open].unit == "" && last != "" {
							S[open].unit, last = last, ""
						}
						if little[t.t] {
							continue
						}
						run, words = append(run, t.t), append(words, t.t)
						if open >= 0 && len(run) <= 2 {
							S[open].near[t.t] = true
						}
						continue
					}
					n := stand{keys: []string{t.t}, code: t.kind == kCode, line: len(lines), near: map[string]bool{}, col: c, width: width}
					if t.kind == kCode && aDay.MatchString(t.t) {
						n.keys = append(n.keys, t.t[5:])
					}
					for _, w := range run[max(0, len(run)-3):] {
						n.near[w] = true
					}
					if row && c < len(heads) && len(heads) == width {
						n.head = heads[c]
					}
					if n.unit, last = last, ""; n.unit != "taka" && n.unit != "usd" && n.unit != "eur" { // 3 months 5: the month belongs to the 3
						n.unit = ""
					}
					S = append(S, n)
					run, open = nil, len(S)-1
				}
			}
			for k := range S { // a number alone on its line belongs to what stands above it
				if k = len(S) - 1 - k; S[k].line < len(lines) {
					break
				} else if !row && len(S[k].near) == 0 && len(words) == 0 {
					for _, w := range before[max(0, len(before)-3):] {
						S[k].near[w] = true
					}
				}
			}
			if len(words) > 0 {
				before = words
			}
			lines = append(lines, all)
		}
	}
	return
}

// inCommon says how much of a stands in b. A name says more about what a line speaks of than the other numbers in it.
func inCommon(a, b map[string]bool, but []string) float64 {
	n, all := 0, 0
	for w := range a {
		if little[w] || slices.Contains(but, w) {
			continue
		}
		x := 10
		if w[0] >= '0' && w[0] <= '9' {
			x = 1
		}
		if all += x; b[w] {
			n += x
		}
	}
	if all == 0 {
		return 0
	}
	return float64(n) / float64(all)
}

// alike: do two numbers stand beside the same words, or in the same column?
func (o *stand) alike(n *stand) float64 {
	x, y := o.near, n.near
	if len(x) == 0 && len(y) == 0 && o.width > 0 && n.width > 0 {
		if len(o.head) > 0 && len(n.head) > 0 {
			k := 0
			for w := range o.head {
				if n.head[w] {
					k++
				}
			}
			return float64(k) / float64(max(len(o.head), len(n.head)))
		}
		if o.width != n.width { // a column more or less: the place says nothing
			return .5
		}
		if o.col == n.col {
			return 1
		}
		return 0
	}
	if len(x) == 0 {
		x = o.head
	}
	if len(y) == 0 {
		y = n.head
	}
	return inCommon(x, y, nil)
}

// said is a number in the draft with the words around it: the same number may be said of two things.
type said struct{ near, all map[string]bool }

func (d *said) fits(o *stand, line map[string]bool) (n int) {
	for w := range d.near {
		if !slices.Contains(o.keys, w) && (o.near[w] || o.head[w]) {
			n += 3
		}
	}
	for w := range d.all {
		if !little[w] && line[w] && !slices.Contains(o.keys, w) {
			n++
		}
	}
	return
}

// marks gives the words of the draft that tell this line from the others of its kind: in a price list the name of the article, not "costs" or "taka". Lines of
// their own kind, such as the clauses of a contract, have none, because there another word may only be another wording.
func (s *src) marks(o *stand, d *said, now *src) (m []string) {
	me := s.lines[o.line]
	kind, df := s.peers(me, o)
	if kind < 3 {
		return nil
	}
	today, dt := now.peers(me, o)
	for w := range d.all {
		if me[w] && !little[w] && !slices.Contains(o.keys, w) && strings.ContainsFunc(w, unicode.IsLetter) && (df[w]*2 <= kind || dt[w] > 0 && dt[w]*2 <= today) {
			m = append(m, w)
		}
	}
	return m
}

// peers counts the lines of the same kind, and in how many of them each word stands: rows for a row, sentences built alike for a sentence.
func (s *src) peers(me map[string]bool, o *stand) (n int, df map[string]int) {
	df = map[string]int{}
	last := -1
	for i := range s.stands {
		x := &s.stands[i]
		if x.line == last || (x.width > 0) != (o.width > 0) {
			continue
		}
		last = x.line
		if l := s.lines[x.line]; o.width > 0 || inCommon(me, l, o.keys) >= .5 {
			n++
			for w := range l {
				df[w]++
			}
		}
	}
	return
}

// holds: does a line of today have all these words? A sentence may have been cut in two; then the first half may have them.
func (s *src) holds(n *stand, m []string) bool {
	for k := n.line; k >= max(0, n.line-1); k-- {
		c := 0
		for _, w := range m {
			if s.lines[k][w] {
				c++
			}
		}
		if c == len(m) {
			return true
		}
		if c > 0 || n.width > 0 {
			break
		}
	}
	return false
}

// stays: is a number still said of the same thing? "The hose costs 530" is not true any more when today the hose costs 480 and the pump 530. So the number of
// today that stands where the old one stood, in the line that is most like the old one and beside the same words, must be this one.
func (s *src) stays(now *src, key string, d *said) bool {
	if s.stands == nil {
		s.stands, s.lines = standsIn(s.marked)
	}
	if now.stands == nil {
		now.stands, now.lines = standsIn(now.marked)
	}
	top := -1
	for i := range s.stands {
		if o := &s.stands[i]; slices.Contains(o.keys, key) {
			top = max(top, d.fits(o, s.lines[o.line]))
		}
	}
	for i := range s.stands {
		o := &s.stands[i]
		if !slices.Contains(o.keys, key) || d.fits(o, s.lines[o.line]) < top {
			continue
		}
		like := make([]float64, len(now.lines))
		for i, l := range now.lines {
			like[i] = inCommon(s.lines[o.line], l, o.keys)
		}
		marks := s.marks(o, d, now)
		best, with := -1., -1.
		for j := range now.stands {
			n := &now.stands[j]
			if n.code != o.code || like[n.line]+1 < best {
				continue
			}
			c := like[n.line] + o.alike(n)
			best = max(best, c)
			if slices.Contains(n.keys, key) && (o.unit == "" || n.unit == "" || o.unit == n.unit) && now.holds(n, marks) {
				with = max(with, c)
			}
		}
		if with >= 0 && with >= best-1e-9 {
			return true
		}
	}
	return top < 0 // from the title, or a part of a longer number: that it is there at all is enough
}

// Calcs remembers the last calculations, so that check_answer can compare a draft with them. Nothing is written to disk.
type Calcs struct {
	mu sync.Mutex
	m  map[string]*calc
	q  []string
	n  int // files in all that are remembered
}
type calc struct {
	user  int
	text  string
	used  []string
	need  map[int]int64
	sig   string   // of a calculation over all files with these columns
	cites []string // rows that a person can open
}

func (c *Calcs) keep(user int, o *TableOut) string {
	if o.Value == "" && len(o.Groups) == 0 {
		return ""
	}
	var b strings.Builder
	b.WriteString(o.Value + "\n")
	for _, g := range o.Groups {
		b.WriteString(g.Name + ": " + g.Value + "\n")
	}
	cites := o.Evidence
	if len(o.Groups) > 0 {
		cites = nil
		for _, g := range o.Groups[:min(3, len(o.Groups))] {
			cites = append(cites, g.Evidence)
		}
	}
	id := "calc-" + strings.ToLower(rand.Text()[:20])
	c.mu.Lock()
	defer c.mu.Unlock()
	if c.m == nil {
		c.m = map[string]*calc{}
	}
	c.m[id] = &calc{user, b.String(), o.used, o.looked, o.sig, slices.Clone(cites[:min(3, len(cites))])}
	c.q, c.n = append(c.q, id), c.n+len(o.looked)
	for len(c.q) > 300 || c.n > 100000 && len(c.q) > 1 {
		c.n -= len(c.m[c.q[0]].need)
		delete(c.m, c.q[0])
		c.q = slices.Clone(c.q[1:])
	}
	return id
}

// open gives a calculation back to the person who made it, as long as every file in it can still be read. old says why it does not hold any more. sc: what may be read; find: what may also be found.
func (c *Calcs) open(u *User, sc, find *Scope, id string) (x *calc, old string) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if x = c.m[id]; x == nil || u == nil || x.user != u.ID {
		return nil, ""
	}
	for d := range x.need {
		if sc.docs[d] == nil {
			return nil, ""
		}
	}
	if !sc.holds(x.need) {
		return x, "A file of this calculation has changed since. Calculate again."
	}
	if x.sig != "" {
		for id, d := range find.docs {
			if _, ok := x.need[id]; !ok && slices.Contains(d.sigs, x.sig) {
				return x, "Another file with the same columns has come in since. Calculate again."
			}
		}
	}
	return x, ""
}

// joined writes the places of a passage as one place, where they follow each other: lines 3 to 9 instead of seven lines. fetch still names every single one.
func joined(W []map[string]any) []map[string]any {
	var out []map[string]any
	num := func(v any) (float64, bool) { f, ok := v.(float64); return f, ok }
	for _, w := range W {
		w = cloneOf(w)
		if len(out) == 0 {
			out = append(out, w)
			continue
		}
		p := out[len(out)-1]
		ok := true
		for _, k := range []string{"page", "slide", "sheet", "table", "tag"} { // what must be equal
			ok = ok && equal(p[k], w[k])
		}
		var at string
		for _, k := range []string{"bbox", "range", "line", "paragraph", "record", "row"} {
			if _, x := w[k]; x {
				if _, y := p[k]; y {
					at = k
					break
				}
			}
		}
		same := 0
		for k := range w {
			if k != at && k != "end" && k != "line" && k != "to" && !(k == "record" && at == "line") && !equal(p[k], w[k]) {
				ok = false
			}
			same++
		}
		if !ok || at == "" {
			out = append(out, w)
			continue
		}
		switch at {
		case "bbox":
			x, y := boxOf(p[at]), boxOf(w[at])
			if x == nil || y == nil {
				out = append(out, w)
				continue
			}
			p[at] = []float64{min(x[0], y[0]), min(x[1], y[1]), max(x[2], y[2]), max(x[3], y[3])}
		case "range":
			x, _ := p[at].(string)
			y, _ := w[at].(string)
			a, _, _ := strings.Cut(x, ":")
			_, b, ok := strings.Cut(y, ":")
			if a == "" || !ok {
				out = append(out, w)
				continue
			}
			p[at] = a + ":" + b
		default:
			last, ok := num(w[at])
			if e, x := num(w["end"]); x && at == "line" {
				last = e
			}
			if first, x := num(p[at]); !ok || !x || last < first {
				out = append(out, w)
				continue
			}
			delete(p, "end")
			p["to"] = last
			if at != "line" { // the line of the first row is still true
				delete(p, "chars")
			}
		}
	}
	return out
}
func cloneOf(m map[string]any) map[string]any {
	o := make(map[string]any, len(m))
	for k, v := range m {
		o[k] = v
	}
	return o
}
func equal(a, b any) bool {
	x, _ := json.Marshal(a)
	y, _ := json.Marshal(b)
	return string(x) == string(y)
}
func boxOf(v any) []float64 {
	if b, ok := v.([]float64); ok {
		return b
	}
	x, ok := v.([]any)
	if !ok || len(x) != 4 {
		return nil
	}
	o := make([]float64, 4)
	for i := range x {
		if o[i], ok = x[i].(float64); !ok {
			return nil
		}
	}
	return o
}
