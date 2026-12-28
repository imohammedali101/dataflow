package main

import (
	"context"
	"fmt"
	"maps"
	"math/big"
	"path"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"unicode"
	"unicode/utf8"
)

// check_answer compares every number, code and quotation of a draft with the sources. It checks facts by wording, not by meaning.

type CheckIn struct {
	Answer string   `json:"answer" jsonschema:"the draft answer, up to 20000 characters"`
	IDs    []string `json:"evidence_ids" jsonschema:"the evidence the draft relies on, and the id_for_check_answer of table_query for calculated values"`
}
type Claim struct {
	Text   string   `json:"text"`
	Kind   string   `json:"kind"`
	Status string   `json:"status" jsonschema:"supported (in the cited evidence), outdated (only in an older version of the cited document: use outdated_evidence), elsewhere (only in other documents you may read) or not_found"`
	In     []string `json:"evidence_ids,omitempty"`
	Sent   string   `json:"sentence"`
}
type CheckOut struct {
	Claims   []Claim  `json:"claims"`
	Problems int      `json:"problems"`
	Outdated []Newer  `json:"outdated_evidence,omitempty" jsonschema:"citations of older versions, with what the document says now"`
	Later    []Newer  `json:"later_files_of_this_kind,omitempty" jsonschema:"files of the same name with a later date. They may replace the cited one, or stand for another day"`
	Unknown  []string `json:"unusable_evidence_ids,omitempty"`
	Instead  []string `json:"cite_instead,omitempty" jsonschema:"rows of the calculation: in your answer cite these, not the calc- id"`
	Note     string   `json:"note"`
	from     []string
	docs     []string
	near     []string // documents that the person did not ask about
}

// 5" is a measure and don't has an apostrophe: neither begins a quotation.
var quoted = regexp.MustCompile(`(?:^|[^\pL\pN])"((?:[^"\n]|\n[^"\n]){12,})"|“((?:[^”\n]|\n[^”\n]){12,})”|«((?:[^»\n]|\n[^»\n]){12,})»|„((?:[^“”"\n]|\n[^“”"\n]){12,})[“”"]|‘((?:[^’\n]|’\pL){12,})’|(?:^|[^\pL\pN])'((?:[^'\n]|'\pL){12,})'`)
var idRe = regexp.MustCompile(`\b[a-z2-7]{26}\b`)
var footMark = regexp.MustCompile(`\[\d{1,2}(?:, ?\d{1,2})*\]`)
var listMark = regexp.MustCompile(`(?m)^\s*(?:[-*•]|\d{1,2}[.)])\s+`)

// src is a text that proves something.
type src struct {
	id, text string
	has      map[string]int // how often a number, date or code stands there
	neg      map[string]int // with a minus sign or in brackets
	minus    map[string]int // with a minus sign
	now      *src           // for an old version: what the current one says
	raw      string         // with what is crossed out
	marked   string         // with the headings of its tables
	title    string
	calc     bool
	stands   []stand
	lines    []map[string]bool
	flat     *flat
	at       map[string][]string
}

func reads(id, title, text, marked string) src {
	now := pointed(valid(text))
	return src{id: id, title: title, text: now, raw: text, marked: pointed(valid(marked)), has: facts(title, now), neg: negatives(now), minus: minuses(now)}
}

// quotes: do these words stand in the text? The text is made ready once for all quotations.
func (s *src) quotes(q string) bool {
	if s.flat == nil {
		s.flat = flatten(s.raw)
	}
	k, _ := s.flat.find(q)
	return k != "not_found"
}

// with gives the lines of a text that hold a number, at most ten.
func (s *src) with(key string) (out []string) {
	if s.at == nil {
		s.at = map[string][]string{}
		for _, l := range strings.Split(s.text, "\n") {
			for _, t := range tokens(isoDays(l)) {
				if L := s.at[t.t]; (t.kind == kNumber || t.kind == kCode) && len(L) < 10 && (len(L) == 0 || L[len(L)-1] != l) {
					s.at[t.t] = append(L, l)
				}
			}
		}
	}
	return s.at[key]
}

// rounded gives the value of a calculation that a draft writes with fewer decimals: 333.67 for 333.666666666667.
func (s *src) rounded(n string) string {
	if !s.calc || s.has[n] > 0 {
		return n
	}
	x := num(n)
	if x == nil || x.Sign() == 0 {
		return n
	}
	_, after, _ := strings.Cut(n, ".")
	for k := range s.has {
		if y := num(k); y != nil && strings.Contains(k, ".") && num(y.FloatString(len(after))).Cmp(x) == 0 {
			if d := new(big.Rat).Sub(x, y); d.Abs(d).Cmp(new(big.Rat).Quo(y, big.NewRat(200, 1))) <= 0 { // half a percent
				return k
			}
		}
	}
	return n
}

func (a *App) check(ctx context.Context, sc *Scope, in CheckIn) (*CheckOut, error) {
	var S []src
	P := &presents{}
	o := &CheckOut{Claims: []Claim{}, Note: "Checks numbers, dates, codes and quotations of 12 letters or more by wording. It does not judge whether a source supports the conclusion."}
	for _, id := range slices.Compact(slices.Sorted(slices.Values(in.IDs))) {
		if strings.HasPrefix(id, "calc-") {
			x, old := a.calcs.open(user(ctx), sc, found(ctx, sc), id)
			if x == nil {
				o.Unknown = append(o.Unknown, id)
				continue
			}
			s := reads(id, "", x.text, x.text)
			s.calc = true
			if old != "" {
				s.now = &src{}
				o.Outdated = append(o.Outdated, Newer{Old: id, Note: old})
			}
			if old == "" {
				o.Instead, o.from = append(o.Instead, x.cites...), append(o.from, x.cites...)
			}
			S, o.docs = append(S, s), append(o.docs, x.used...)
			continue
		}
		d, ver, n, f, l, err := a.locate(ctx, sc, id)
		if err != nil {
			if err == errDenied {
				o.Unknown = append(o.Unknown, id)
				continue
			}
			return nil, err
		}
		e, err := a.evidence(ctx, d, ver, n, f, l)
		if err != nil {
			return nil, err
		}
		head := ""
		if e.rows {
			if head, err = a.heading(ctx, ver, f); err != nil {
				return nil, err
			}
		}
		s := reads(id, d.Title, e.Text, head+e.Text)
		newer, now, err := a.later(ctx, sc, P, d, ver, id, e.Text)
		if err != nil {
			return nil, err
		}
		if newer != nil {
			s.now = now
			if newer.maybe {
				o.Later = append(o.Later, *newer)
			} else {
				o.Outdated = append(o.Outdated, *newer)
			}
			if newer.ID != "" {
				o.from = append(o.from, newer.ID)
			}
			if newer.Doc != "" {
				o.docs, o.near = append(o.docs, newer.Doc), append(o.near, newer.Doc)
			}
		}
		S = append(S, s)
		o.from = append(o.from, id)
	}
	if len(o.Instead) > 0 {
		o.Note += " A calc- id proves a value here, but nobody can open it: in your answer cite the ids in cite_instead."
	}
	if len(o.Unknown) > 0 { // the same words for a hidden document, an invented one and the name of a collection
		o.Note += " Do not cite the unusable_evidence_ids. Only an evidence_id that came with a passage or a heading can be opened; the id of a document or the name of a collection or folder cannot. What contents says about the library needs no evidence_id."
	}
	body := idRe.ReplaceAllString(in.Answer, " ")
	Q := quoted.FindAllStringSubmatch(body, -1)
	rest := pointed(footMark.ReplaceAllString(listMark.ReplaceAllString(quoted.ReplaceAllString(body, " "), ""), " "))
	// Of long documents, the passages of today that hold the numbers and quotations of the draft are needed as well.
	deep, claims := 1, 0 // for a few numbers it pays to look at several passages that fit about equally well
	for _, t := range tokens(rest) {
		if t.kind == kNumber || t.kind == kCode {
			claims++
		}
	}
	deep = max(1, min(8, 160/(claims+1)))
	for _, p := range P.docs {
		if p.whole {
			continue
		}
		for _, m := range Q[:min(len(Q), 200)] {
			p.want(p.best(strings.Join(m[1:], ""), "", 1))
		}
		n := 0
		for _, line := range strings.Split(rest, "\n") {
			for _, sent := range splitKeep(line) {
				for _, t := range tokens(isoDays(sent)) {
					if (t.kind == kNumber || t.kind == kCode) && n < 200 {
						n++
						p.want(p.best(sent, t.t, 2))
						p.want(p.best(sent, "", deep))
						for i := range S {
							if S[i].now == &p.facts {
								for _, l := range S[i].with(t.t) {
									p.want(p.best(l, "", deep))
								}
							}
						}
					}
				}
			}
		}
	}
	used := map[*src]bool{}
	for i := range S {
		used[S[i].now] = true
	}
	for _, p := range P.docs {
		if used[&p.facts] {
			if err := p.load(ctx, a); err != nil {
				return nil, err
			}
			p.facts = reads("", p.d.Title, p.facts.raw, p.facts.marked)
		}
	}
	// find looks through the sources. If only older versions say it, and the current one does not, the claim is outdated.
	find := func(key string, d *said, says func(*src) bool) (at []string, old bool) {
		var gone []string
		for i := range S {
			if s := &S[i]; says(s) {
				if s.now == nil || says(s.now) && (key == "" || s.stays(s.now, key, d)) {
					at = append(at, s.id)
				} else {
					gone = append(gone, s.id)
				}
			}
		}
		if len(at) == 0 && len(gone) > 0 {
			return gone, true
		}
		return at, false
	}
	put := func(text, kind, sent string, in []string, old, else_ bool) {
		c := Claim{Text: cut(text, 300), Kind: kind, Sent: cut(sent, 200), In: in[:min(3, len(in))], Status: "supported"}
		if old {
			c.Status = "outdated"
			o.Problems++
		} else if len(in) == 0 {
			c.Status = "not_found"
			if else_ {
				c.Status = "elsewhere"
			}
			o.Problems++
		}
		o.Claims = append(o.Claims, c)
	}
	const most = 200
	if len(Q) > most {
		o.Problems += len(Q) - most
		o.Note += fmt.Sprintf(" Only the first %d of %d quotations were checked; the others count as problems.", most, len(Q))
		Q = Q[:most]
	}
	for _, m := range Q {
		if err := ctx.Err(); err != nil {
			return nil, err
		}
		q := strings.Join(m[1:], "")
		at, old := find("", nil, func(s *src) bool { return s.quotes(q) || isTitle(q, s.title) })
		put(q, "quotation", "", at, old, false)
	}
	done, fine, n := map[string]bool{}, map[string]bool{}, 0
	inBrackets := false
	seen := found(ctx, sc)
	for _, line := range strings.Split(rest, "\n") {
		if err := ctx.Err(); err != nil {
			return nil, err
		}
		for _, sent := range splitKeep(line) {
			neg, either := negatives(sent), bracketed(sent)
			spots, words := standsIn(sent)
			full := map[string]string{} // 5 lakh in the draft, 500,000 in the source
			for _, m := range large.FindAllStringSubmatch(strings.ToLower(normText(sent)), -1) {
				if n, ok := number(m[1]); ok {
					full[n] = inFull(m)
				}
			}
			for _, t := range tokens(isoDays(sent)) {
				if t.kind != kNumber && t.kind != kCode {
					continue
				}
				key := t.t
				minus := t.kind == kNumber && neg[t.t] > either[t.t] // 500 and -500 are two claims, also in one sentence
				if minus {
					neg[t.t]--
					key = "-" + key
				}
				d := &said{near: map[string]bool{}, all: map[string]bool{}}
				if k := slices.IndexFunc(spots, func(o stand) bool { return slices.Contains(o.keys, t.t) }); k >= 0 {
					d.near, d.all = spots[k].near, words[spots[k].line]
					spots = spots[k+1:]
				}
				id := key + "|" + strings.Join(slices.Sorted(maps.Keys(d.near)), " ") + "|" + sent // the same number may be said of two things
				if done[id] {
					continue
				}
				done[id] = true
				if n++; n > 200 {
					o.Problems++
					o.Note += " Only the first 200 numbers and codes were checked."
					return o, nil
				}
				any := !minus && either[t.t] > 0 // a discount (5%), or a loss (500): the draft does not say which
				says := func(t token) ([]string, bool) {
					return find(t.t, d, func(s *src) bool {
						n := t.t
						if t.kind == kNumber {
							n = s.rounded(n)
						}
						if any {
							return s.has[n] > 0
						}
						if minus && s.has[n] > 0 && s.neg[n] > 0 || !minus && s.has[n] > s.minus[n] { // 500 is not supported by -500
							inBrackets = inBrackets || !minus && s.has[n] <= s.neg[n]
							return true
						}
						return false
					})
				}
				at, old := says(t)
				if x := full[t.t]; len(at) == 0 && x != "" {
					at, old = says(token{x, kNumber})
				}
				if len(at) > 0 && !old { // said once more and still right: one line in the answer is enough
					if fine[key] {
						continue
					}
					fine[key] = true
				}
				if minus {
					put("-"+t.t, "number", sent, at, old, false)
					continue
				}
				put(t.t, map[int]string{kNumber: "number", kCode: "code or date"}[t.kind], sent, at, old, seen.seen(t.t) > 0)
			}
		}
	}
	if len(o.Outdated) > 0 {
		o.Note += " Of some evidence there is a newer version: see outdated_evidence, and cite the current one."
	}
	if inBrackets {
		o.Note += " A number of the draft stands in brackets in the source. In accounts that means a minus: check it."
	}
	o.fit()
	return o, nil
}

// fit keeps the answer short enough to be read at once, also with sixty citations.
func (o *CheckOut) fit() {
	size, left := 0, 0
	for i := range o.Outdated {
		if size += len(o.Outdated[i].Text); size > 12000 {
			if left++; o.Outdated[i].Text != "" {
				size -= len(o.Outdated[i].Text)
				o.Outdated[i].Text = ""
			}
		}
	}
	if left > 0 {
		o.Note += " Some current texts are left out: open them with fetch."
	}
	size, left = 0, 0
	keep := o.Claims[:0]
	for _, c := range o.Claims {
		if size += len(c.Text) + len(c.Sent) + 40*len(c.In) + 60; size > 24000 { // what is right needs no line of its own any more
			if c.Status == "supported" {
				left++
				continue
			}
			c.Sent, c.In = cut(c.Sent, 40), c.In[:min(1, len(c.In))]
		}
		keep = append(keep, c)
	}
	if o.Claims = keep; left > 0 {
		o.Note += fmt.Sprintf(" %d more claims are supported and not listed.", left)
	}
}

// isTitle: is this quotation the name of the cited file?
func isTitle(q, title string) bool {
	f := func(s string) string { return strings.ToLower(strings.TrimSpace(normText(s))) }
	if title == "" {
		return false
	}
	a, b := f(q), f(title)
	return a == b || a == f(strings.TrimSuffix(title, path.Ext(title))) || strings.TrimSuffix(a, ".") == b
}

// facts counts the numbers, dates and codes of a source. The parts of a code or a date are not numbers of their own: the 31 of 2026-03-31 does not mean that 31
// people came. Years and ranges such as 12-15 are the exception. Of the title only codes count.
func facts(title, text string) map[string]int {
	o := map[string]int{}
	T, last := tokens(isoDays(text)), ""
	for _, t := range T {
		switch {
		case t.kind == kCode:
			o[t.t]++
			last = t.t
			if aDay.MatchString(t.t) {
				o[t.t[5:]]++ // 31 March
			}
		case t.kind == kNumber, t.kind == kPart && (span2.MatchString(last) || isDate.MatchString(last) && aYear.MatchString(t.t)):
			o[t.t]++
		}
	}
	for _, t := range tokens(text) { // a date in words: its day and its year may also be named alone
		if t.kind == kNumber && o[t.t] == 0 {
			o[t.t]++
		}
	}
	s := strings.ToLower(normText(text))
	for _, m := range upTo.FindAllStringSubmatch(s, -1) { // 10 to 15 is 10-15
		o[m[1]+"-"+m[2]]++
	}
	for _, m := range large.FindAllStringSubmatch(s, -1) {
		if n := inFull(m); n != "" {
			o[n]++
		}
	}
	for _, t := range tokens(title) {
		if t.kind == kCode {
			o[t.t]++
		}
	}
	return o
}

var upTo = regexp.MustCompile(`(?:^|[^\d.,-])(\d{1,4}) (?:to|থেকে|হতে) (\d{1,4})(?:$|[^\d.,-]|[.,](?:$|\D))`)
var large = regexp.MustCompile(`(?:^|[^\d.,-])(\d[\d,]*(?:\.\d+)?) ?(lakh|lac|crore|million|billion|লাখ|লক্ষ|কোটি|মিলিয়ন)`)

// inFull writes 5 lakh as 500000.
func inFull(m []string) string {
	n, ok := number(m[1])
	if !ok || len(n) > 12 {
		return ""
	}
	x := num(n)
	x.Mul(x, big.NewRat(map[string]int64{"lakh": 1e5, "lac": 1e5, normText("লাখ"): 1e5, normText("লক্ষ"): 1e5, "crore": 1e7, normText("কোটি"): 1e7, "billion": 1e9}[m[2]], 1))
	if x.Sign() == 0 {
		x = new(big.Rat).Mul(num(n), big.NewRat(1e6, 1))
	}
	return dec(x)
}

var span2 = regexp.MustCompile(`^\d{1,4}-\d{1,4}$`)
var aYear = regexp.MustCompile(`^(?:19|20)\d\d$`)

var months = func() map[string]int {
	m := map[string]int{}
	for _, l := range []string{"january february march april may june july august september october november december", "jan feb mar apr may jun jul aug sep oct nov dec",
		"জানুয়ারি ফেব্রুয়ারি মার্চ এপ্রিল মে জুন জুলাই আগস্ট সেপ্টেম্বর অক্টোবর নভেম্বর ডিসেম্বর", "জানুয়ারী ফেব্রুয়ারী মার্চ এপ্রিল মে জুন জুলাই আগষ্ট সেপ্টেম্বর অক্টোবর নভেম্বর ডিসেম্বর"} {
		for i, w := range strings.Fields(l) {
			m[normText(w)] = i + 1
		}
	}
	m["sept"] = 9
	return m
}()
var dayRe = func() *regexp.Regexp {
	w := strings.Join(slices.SortedFunc(maps.Keys(months), func(a, b string) int { return len(b) - len(a) }), "|")
	return regexp.MustCompile(`(?i)\b(\d{1,2})(?:st|nd|rd|th|ই|শে|লা|রা|ঠা)?[\s-]+(?:of\s+)?(` + w + `)\.?(?:,?[\s-]+((?:19|20)\d\d))?|\b(` + w + `)\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b(?:,?\s+((?:19|20)\d\d))?`)
}()

// isoDays writes 31 March 2026, March 31, 2026, 31/03/2026 and 31.3.2026 as 2026-03-31, and 31 March as 03-31. The day comes first, as it is written here.
func isoDays(s string) string {
	s = normText(s)
	if digitDay(s) {
		s = dayMonth.ReplaceAllStringFunc(s, func(x string) string {
			m := dayMonth.FindStringSubmatch(x)
			d, _ := strconv.Atoi(m[2])
			k, _ := strconv.Atoi(m[3])
			if d < 1 || d > 31 || k < 1 || k > 12 {
				return x
			}
			return fmt.Sprintf("%s%s-%02d-%02d", m[1], m[4], k, d)
		})
	}
	var o strings.Builder // Only the places around the name of a month are looked at closely: that is slow, and a long text has few of them.
	for {
		k := nextMonth(s)
		if k < 0 {
			break
		}
		from := max(0, k-24)
		for n := 0; from > 0 && s[from-1] != ' ' && n < 40; n++ {
			from--
		}
		for from > 0 && !utf8.RuneStart(s[from]) {
			from--
		}
		to := min(len(s), k+60)
		for to < len(s) && !utf8.RuneStart(s[to]) {
			to++
		}
		m := dayRe.FindStringSubmatchIndex(s[from:to])
		if m == nil {
			_, n := utf8.DecodeRuneInString(s[k:])
			o.WriteString(s[:k+n])
			s = s[k+n:]
			continue
		}
		for i := range m {
			if m[i] >= 0 {
				m[i] += from
			}
		}
		x := s[m[0]:m[1]]
		if !aDate(s, m) {
			_, n := utf8.DecodeRuneInString(x)
			for m[0]+n < len(s) && s[m[0]+n] >= '0' && s[m[0]+n] <= '9' && s[m[0]] >= '0' && s[m[0]] <= '9' {
				n++
			}
			o.WriteString(s[:m[0]+n])
			s = s[m[0]+n:]
			continue
		}
		o.WriteString(s[:m[0]])
		o.WriteString(isoDay(x))
		s = s[m[1]:]
	}
	o.WriteString(s)
	return o.String()
}

var dayMonth = regexp.MustCompile(`(^|[^\d./-])(\d{1,2})[-/.](\d{1,2})[-/.]((?:19|20)\d\d)\b`)

// digitDay: is there something like 31/03 at all?
func digitDay(s string) bool {
	d := func(c byte) bool { return c >= '0' && c <= '9' }
	for i := 1; i+5 < len(s); i++ {
		if c := s[i]; (c == '/' || c == '.' || c == '-') && d(s[i-1]) && d(s[i+1]) && (s[i+2] == c || s[i+3] == c) {
			return true
		}
	}
	return false
}

// nextMonth finds the next word that may be the name of a month.
func nextMonth(s string) int {
	best := -1
	for i := 0; i+2 < len(s); i++ {
		c := s[i] | 0x20
		if c < 'a' || c > 's' || s[i] >= 0x80 || i > 0 && (s[i-1]|0x20 >= 'a' && s[i-1]|0x20 <= 'z') {
			continue
		}
		switch string([]byte{c, s[i+1] | 0x20, s[i+2] | 0x20}) {
		case "jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec":
			best = i
		}
		if best >= 0 {
			break
		}
	}
	if best < 0 && len(s) > 0 && isPlain(s) {
		return best
	}
	for _, m := range bnMonths {
		x := s
		if best >= 0 {
			x = s[:best]
		}
		if k := strings.Index(x, m); k >= 0 {
			best = k
		}
	}
	return best
}
func isPlain(s string) bool {
	for i := 0; i < len(s); i++ {
		if s[i] >= 0xe0 {
			return false
		}
	}
	return true
}

var bnMonths = func() (o []string) {
	for m := range months {
		if m[0] >= 0x80 {
			o = append(o, m)
		}
	}
	slices.Sort(o)
	return
}()

// aDate: is this really a day of a month? Not the 20 marketing people, not 5 may enter, not the .25 of 1,200.25 may.
func aDate(s string, m []int) bool {
	at := func(i int) string {
		if m[i] < 0 {
			return ""
		}
		return s[m[i]:m[i+1]]
	}
	month, year, end := at(4)+at(8), at(6)+at(12), max(m[5], m[9])
	if next, _ := utf8.DecodeRuneInString(s[end:]); end < len(s) && (unicode.IsLetter(next) || unicode.Is(unicode.M, next) || unicode.IsDigit(next)) {
		return false
	}
	if month == "may" && year == "" {
		return false
	}
	if m[2] >= 0 && m[0] > 0 { // a day first: the end of another number or code?
		p, q := s[m[0]-1], byte(' ')
		if m[0] > 1 {
			q = s[m[0]-2]
		}
		num := q >= '0' && q <= '9'
		if (p == '.' || p == ',') && num || p == '-' && !num && q != ' ' {
			return false
		}
	}
	rest := s[m[1]:]
	return !(m[8] >= 0 && year == "" && len(rest) > 1 && (rest[0] == '.' || rest[0] == ',') && rest[1] >= '0' && rest[1] <= '9') // March 12.5
}
func isoDay(x string) string {
	return dayRe.ReplaceAllStringFunc(x, func(x string) string {
		m := dayRe.FindStringSubmatch(x)
		d, _ := strconv.Atoi(m[1] + m[5])
		k := months[strings.ToLower(m[2]+m[4])]
		if d < 1 || d > 31 {
			return x
		}
		if y := m[3] + m[6]; y != "" {
			return fmt.Sprintf(" %s-%02d-%02d ", y, k, d)
		}
		return fmt.Sprintf(" %02d-%02d ", k, d)
	})
}

// negatives lists the numbers that stand in a text with a minus sign, or in brackets as in accounts.
func negatives(s string) map[string]int { return behind(s, signed(minusRe, s)) }

// minuses are those with a minus sign, before the number or, in a cell of a table, behind it.
func minuses(s string) map[string]int { return behind(s, signed(minusOnly, s)) }

// behind adds the cells that say 75-, as accountants write it.
func behind(s string, o map[string]int) map[string]int {
	if !strings.ContainsAny(s, "-\u2010\u2011\u2012\u2013\u2212\ufe63\uff0d") {
		return o
	}
	for _, c := range strings.FieldsFunc(normText(strings.ReplaceAll(s, "\n", "|")), func(r rune) bool { return r == '|' }) {
		if i := strings.LastIndex(c, ": "); i >= 0 {
			c = c[i+2:]
		}
		if c = strings.TrimSpace(c); strings.HasSuffix(c, "-") {
			if m := signBehind.FindStringSubmatch(c); m != nil {
				if n, ok := number(m[1]); ok {
					o[n]++
				}
			}
		}
	}
	return o
}

var signBehind = regexp.MustCompile(`(?i)^(?:(?:[$€£৳₹]|tk\.?|bdt|usd|টাকা)\s?)?(\d[\d,]*(?:\.\d+)?)\s?-$`)

// pointed writes .5 as 0.5, so that it is not taken for 5.
func pointed(s string) string { return bare.ReplaceAllString(s, "${1}0.${2}") }

var bare = regexp.MustCompile(`(^|[^\pL\pM\d.০-৯])\.([\d০-৯])`)

func signed(re *regexp.Regexp, s string) map[string]int {
	o := map[string]int{}
	for _, m := range re.FindAllStringSubmatch(normText(s), -1) {
		if n, ok := number(strings.Join(m[1:], "")); ok {
			o[n]++
		}
	}
	return o
}

var minusRe = regexp.MustCompile(`(?i)(?:^|[\s(=:|$€£৳₹])(?:-\s?|(?:minus|মাইনাস)\s+)(?:[$€£৳₹]|tk\.?|bdt|usd)?\s?(\d[\d,]*(?:\.\d+)?)|\((?:(?:[$€£৳₹]|tk\.?|bdt|usd)\s?)?(\d[\d,]*(?:\.\d+)?)\s?%?\)`)
var minusOnly = regexp.MustCompile(`(?i)(?:^|[\s(=:|$€£৳₹])(?:-|(?:minus|মাইনাস)\s+)(?:[$€£৳₹]|tk\.?|bdt|usd)?(\d[\d,]*(?:\.\d+)?)`)

// bracketed: numbers in brackets, and those behind a dash and a space, as in "Rent - 500 taka". In accounts they are below zero, in a sentence they are not.
func bracketed(s string) map[string]int { return signed(brackets, s) }

var brackets = regexp.MustCompile(`(?i)\((?:(?:[$€£৳₹]|tk\.?|bdt|usd)\s?)?(\d[\d,]*(?:\.\d+)?)\s?%?\)|(?:^|\s)-\s+(\d[\d,]*(?:\.\d+)?)`)

func splitKeep(s string) (out []string) {
	k := 0
	for _, m := range sentence.FindAllStringIndex(s, -1) {
		out = append(out, s[k:m[1]])
		k = m[1]
	}
	return append(out, s[k:])
}
func cut(s string, n int) string {
	r := []rune(strings.TrimSpace(s))
	if len(r) > n {
		return string(r[:n]) + "…"
	}
	return string(r)
}
