package main

import (
	"regexp"
	"slices"
	"strings"
	"unicode"

	"golang.org/x/text/unicode/norm"
)

var ligatures = []string{"ff", "fi", "fl", "ffi", "ffl", "st", "st"}

// foldRune maps one rune for searching and quote checking. Empty string drops it.
func foldRune(r rune) string {
	switch {
	case r >= '০' && r <= '৯':
		return string('0' + (r - '০'))
	case r == '\u200c' || r == '\u200d' || r == '\ufeff' || r == '\u00ad' || r == '\u200b' || r == '\u200e' || r == '\u200f' || r == '\u180e' || r == '\u034f' || r >= '\u202a' && r <= '\u202e' || r >= '\u2060' && r <= '\u206f' || r == 2:
		return "" // signs that nobody sees
	case r >= '\ufb00' && r <= '\ufb06':
		return ligatures[r-'\ufb00']
	case r >= '\uff01' && r <= '\uff5e':
		return string(r - 0xfee0) // wide letters
	case r >= 0x1c && r <= 0x1f:
		return " "
	case r == '।' || r == '॥':
		return " । "
	case r == '\u2018' || r == '\u2019':
		return "'"
	case r == '\u201c' || r == '\u201d':
		return "\""
	case r >= '\u2010' && r <= '\u2013' || r == '\u2212' || r == '\ufe63':
		return "-"
	case unicode.IsSpace(r):
		return " "
	}
	return string(r)
}

// lowDigit gives the digit that stands raised or lowered. 10⁶ stays as it is, because it is not 106.
func lowDigit(r rune) (d rune, up bool) {
	switch {
	case r >= '₀' && r <= '₉':
		return '0' + r - '₀', false
	case r == '¹':
		return '1', true
	case r == '²' || r == '³':
		return '2' + r - '²', true
	case r == '⁰' || r >= '⁴' && r <= '⁹':
		return '0' + r - '⁰', true
	}
	return 0, false
}

// normMap normalises s and returns, for every output rune, the start and end byte offset of its source in s.
func normMap(s string) (out []rune, from, to []int) {
	var it norm.Iter
	it.InitString(norm.NFC, s)
	pos, letters, small := 0, 0, false // small: raised or lowered digits behind a short word, as in m² and CO₂
	for !it.Done() {
		seg := string(it.Next())
		end := it.Pos()
		for _, r := range seg {
			if d, up := lowDigit(r); d != 0 && (small || letters > 0 && (!up || letters < 3)) {
				r, small = d, true
			} else if small = false; unicode.IsLetter(r) {
				letters++
			} else {
				letters = 0
			}
			for _, q := range foldRune(r) {
				if q == ' ' && (len(out) == 0 || out[len(out)-1] == ' ') {
					continue
				}
				out, from, to = append(out, q), append(from, pos), append(to, end)
			}
		}
		pos = end
	}
	if n := len(out); n > 0 && out[n-1] == ' ' {
		out, from, to = out[:n-1], from[:n-1], to[:n-1]
	}
	return
}

func normText(s string) string {
	if asIs(s) {
		return s
	}
	o, _, _ := normMap(s)
	return string(o)
}

// asIs: only ordinary letters, digits and signs with single spaces between them, which normMap would not change. True for most cells of most tables.
func asIs(s string) bool {
	space := true
	for i := 0; i < len(s); i++ {
		if s[i] < ' ' || s[i] > '~' || s[i] == ' ' && space {
			return false
		}
		space = s[i] == ' '
	}
	return !space || s == ""
}

// unstruck leaves out what is crossed out in the source: ~~900~~ 700 says 700.
func unstruck(r []rune, f, t []int) (o []rune, from, to []int) {
	mark := func(i int) bool { return i+1 < len(r) && r[i] == '~' && r[i+1] == '~' }
	for i := 0; i < len(r); i++ {
		if mark(i) {
			if k := slices.IndexFunc(r[i+2:], func(c rune) bool { return c == '~' }); k > 0 && mark(i+2+k) {
				i += k + 3
				continue
			}
		}
		if r[i] == ' ' && (len(o) == 0 || o[len(o)-1] == ' ') {
			continue
		}
		o, from, to = append(o, r[i]), append(from, f[i]), append(to, t[i])
	}
	return
}

// valid is a text without what is crossed out in it.
func valid(s string) string { return struckOut.ReplaceAllString(s, "") }

var struckOut = regexp.MustCompile(`~~[^~\n]+~~`)

// findQuote returns how a quote matches raw source text and the exact raw characters it covers. A quote that begins or ends inside a word or a number
// says something else than the source: "the cost was 5" does not stand in "the cost was 500".
func findQuote(raw, quote string) (kind, exact string) { return flatten(raw).find(quote) }

// flat is a text made ready for looking up quotations: its letters, and where each stands in the original.
type flat struct {
	raw       string
	all, left letters // left: without what is crossed out
	struck    bool
}
type letters struct {
	r    []rune
	f, t []int
}

func flatten(raw string) *flat {
	x := &flat{raw: raw, struck: strings.Contains(raw, "~~")}
	x.all.r, x.all.f, x.all.t = normMap(raw)
	if x.left = x.all; x.struck {
		x.left.r, x.left.f, x.left.t = unstruck(x.all.r, x.all.f, x.all.t)
	}
	return x
}
func (x *flat) find(quote string) (kind, exact string) {
	raw, L := x.raw, x.left
	if strings.Contains(quote, "~~") {
		L = x.all
	}
	r, f, t := L.r, L.f, L.t
	q, _, _ := normMap(quote)
	if len(q) == 0 {
		return "not_found", ""
	}
	in := func(i int) bool {
		return i >= 0 && i < len(r) && (unicode.IsLetter(r[i]) || unicode.IsDigit(r[i]) || unicode.Is(unicode.M, r[i]))
	}
	digit := func(i int) bool { return i >= 0 && i < len(r) && unicode.IsDigit(r[i]) }
	whole := func(a, b int) bool { // r[a:b]
		if in(a) && in(a-1) || in(b-1) && in(b) {
			return false
		}
		if digit(a) && a > 0 && (strings.ContainsRune(".,", r[a-1]) && digit(a-2) || r[a-1] == '-' && !in(a-2)) { // 1,500 and -500
			return false
		}
		return !(digit(b-1) && b < len(r) && strings.ContainsRune(".,", r[b]) && digit(b+1))
	}
	kind = "not_found"
	for i := 0; i+len(q) <= len(r); i++ {
		if r[i] != q[0] || !slices.Equal(r[i:i+len(q)], q) || !whole(i, i+len(q)) {
			continue
		}
		if x := raw[f[i]:t[i+len(q)-1]]; x == quote {
			return "literal", x
		} else if kind == "not_found" {
			kind, exact = "normalized", x
		}
	}
	return
}
