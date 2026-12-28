package main

import (
	"regexp"
	"strings"
	"unicode"
)

// Words of a text for searching: whole words in a simple base form, numbers without separators, and codes both whole and in parts.

func isBn(r rune) bool { return r >= 0x0980 && r <= 0x09ff }

// Endings that Bangla adds to nouns, longest first. A word is cut once, and only if enough of it remains.
var bnEnds = []string{"গুলোর", "গুলির", "গুলোতে", "দেরকে", "গুলো", "গুলি", "টিকে", "টির", "টার", "দের", "য়ের", "েরা", "ের", "য়ে", "টি", "টা", "তে", "কে", "র", "ে"}

// Places whose official English spelling changed in 2018, and other spellings in daily use. Documents contain both.
var spelled = map[string]string{"barisal": "barishal", "bogra": "bogura", "comilla": "cumilla", "jessore": "jashore", "chittagong": "chattogram", "chattagram": "chattogram", "dacca": "dhaka", "mymensing": "mymensingh", "colour": "color", "organisation": "organization", "programme": "program", "centre": "center", "metre": "meter", "litre": "liter", "tonne": "ton"}

func base(w string) string {
	if x, ok := spelled[w]; ok {
		return x
	}
	first, _ := firstRune(w)
	if isBn(first) {
		n := len([]rune(w))
		for _, e := range bnEnds {
			if strings.HasSuffix(w, e) && n-len([]rune(e)) >= 3 {
				return strings.TrimSuffix(w, e)
			}
		}
		return w
	}
	n := len(w)
	switch {
	case n > 4 && strings.HasSuffix(w, "ies"):
		return w[:n-3] + "y"
	case n > 4 && strings.HasSuffix(w, "s") && spelled[w[:n-1]] != "":
		return spelled[w[:n-1]]
	case n > 3 && strings.HasSuffix(w, "s") && !strings.HasSuffix(w, "ss") && !strings.HasSuffix(w, "us") && !strings.HasSuffix(w, "is"):
		return w[:n-1]
	}
	return w
}
func firstRune(s string) (rune, bool) {
	for _, r := range s {
		return r, true
	}
	return 0, false
}

const (
	kWord = iota
	kNumber
	kCode
	kPart
)

type token struct {
	t    string
	kind int
}

func tokens(s string) []token {
	r := []rune(strings.ToLower(normText(s)))
	in := func(c rune) bool { return unicode.IsLetter(c) || unicode.IsDigit(c) || unicode.Is(unicode.M, c) }
	var out []token
	for i := 0; i < len(r); {
		if !in(r[i]) {
			i++
			continue
		}
		j := i
		for j < len(r) && (in(r[j]) || j+1 < len(r) && in(r[j+1]) && strings.ContainsRune("-/_.,", r[j])) {
			j++
		}
		out = addRun(out, r[i:j])
		i = j
	}
	return out
}

// measure recognises 10kg, 500ml and ১০কেজি: a number and a unit, not a code.
var measure = regexp.MustCompile(`^(\d[\d,]*(?:\.\d+)?)(kg|kgs|g|gm|mg|km|m|cm|mm|ml|l|ltr|kw|kwh|mw|mwh|kva|hp|hz|khz|mhz|ghz|kb|mb|gb|tb|mt|tons?|tonnes?|pcs|tk|bdt|usd|eur|st|nd|rd|th|am|pm|min|mins|sec|secs|hr|hrs|ft|sqft|sqm|lb|lbs|oz|psi|rpm|years?|days?|[\x{0980}-\x{09e5}\x{09f0}-\x{09ff}]+)$`)

var priced = regexp.MustCompile(`^(tk|rs|bdt|usd|eur|gbp|taka|টাকা)\.?(\d[\d,]*(?:\.\d+)?)$`)

// addRun takes characters without spaces, such as "eq-1003", "12,34,500.50", "rangpur" or "2026-03-31".
func addRun(out []token, w []rune) []token {
	if m := priced.FindStringSubmatch(string(w)); m != nil { // Tk.1,250 and USD500 are an amount, not a code
		return addRun(append(out, token{m[1], kWord}), []rune(m[2]))
	}
	dig, let := false, false
	for _, c := range w {
		if unicode.IsDigit(c) {
			dig = true
		} else if unicode.IsLetter(c) {
			let = true
		}
	}
	if dig && !let {
		if n, ok := number(string(w)); ok {
			return append(out, token{n, kNumber})
		}
	}
	if dig && let {
		if m := measure.FindStringSubmatch(string(w)); m != nil {
			if n, ok := number(m[1]); ok {
				return append(out, token{n, kNumber}, token{base(m[2]), kWord})
			}
		}
	}
	cut := func(sep string) [][]rune {
		var p [][]rune
		k := 0
		for i, c := range w {
			if strings.ContainsRune(sep, c) {
				if i > k {
					p = append(p, w[k:i])
				}
				k = i + 1
			}
		}
		if k < len(w) {
			p = append(p, w[k:])
		}
		return p
	}
	if dig && let && !strings.ContainsRune(string(w), ',') || dig && !let {
		whole := strings.NewReplacer("/", "-", "_", "-").Replace(string(w))
		out = append(out, token{whole, kCode})
		if p := cut("-/_.,"); len(p) > 1 {
			for _, x := range p {
				t := string(x)
				if n, ok := number(t); ok {
					t = n
				}
				out = append(out, token{t, kPart})
			}
			// a longer name such as record_eq-1003 also contains the code eq-1003
			for a := 0; a+1 < len(p); a++ {
				if l, d := string(p[a]), string(p[a+1]); len(p) > 2 && !strings.ContainsFunc(l, unicode.IsDigit) && strings.ContainsFunc(d, unicode.IsDigit) {
					out = append(out, token{l + "-" + d, kCode})
				}
			}
		}
		return out
	}
	for _, x := range cut("-/_.,") {
		if n, ok := number(string(x)); ok {
			out = append(out, token{n, kNumber})
		} else {
			out = append(out, token{base(string(x)), kWord})
		}
	}
	return out
}

// Commas in a number stand before its last three digits, and before every two or three digits further left: 1,234,567 and 12,34,567. In 12,50 the comma may
// be a decimal sign and in 1,2,3 it separates a list: such things are not joined to one number. The importer keeps to the same rule.
var grouped = regexp.MustCompile(`^(?:[1-9]\d{0,2}(?:,\d{2})*,\d{3}|[1-9]\d{0,2}(?:,\d{3})+)(?:\.\d+)?$`)

// number gives one spelling to 12,34,500.50 and 1234500.5. Dates and lists such as 1.2.3 are not numbers.
func number(s string) (string, bool) {
	dots, d := 0, false
	if strings.ContainsRune(s, ',') && !grouped.MatchString(s) {
		return "", false
	}
	b := make([]byte, 0, len(s))
	for i, c := range s {
		switch {
		case c >= '0' && c <= '9':
			b, d = append(b, byte(c)), true
		case c == ',' && i > 0 && dots == 0:
		case c == '.':
			if dots++; dots > 1 {
				return "", false
			}
			b = append(b, '.')
		default:
			return "", false
		}
	}
	if !d {
		return "", false
	}
	t := string(b)
	if dots == 1 {
		t = strings.TrimRight(strings.TrimRight(t, "0"), ".")
	}
	if u := strings.TrimLeft(t, "0"); u != "" && u[0] != '.' {
		t = u
	} else {
		t = "0" + u
	}
	return t, true
}

func terms(s string) []string {
	T := tokens(s)
	o := make([]string, len(T))
	for i, t := range T {
		o[i] = t.t
	}
	return o
}

// apart counts the letters that differ between two words, up to most.
func apart(a, b []rune, most int) int {
	if d := len(a) - len(b); d > most || -d > most {
		return most + 1
	}
	prev, cur := make([]int, len(b)+1), make([]int, len(b)+1)
	for j := range prev {
		prev[j] = j
	}
	for i := 1; i <= len(a); i++ {
		cur[0] = i
		low := i
		for j := 1; j <= len(b); j++ {
			c := 1
			if a[i-1] == b[j-1] {
				c = 0
			}
			cur[j] = min(prev[j]+1, cur[j-1]+1, prev[j-1]+c)
			low = min(low, cur[j])
		}
		if low > most {
			return most + 1
		}
		prev, cur = cur, prev
	}
	return prev[len(b)]
}
