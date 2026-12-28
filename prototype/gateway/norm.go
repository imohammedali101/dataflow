package main

import (
	"strings"
	"unicode"

	"golang.org/x/text/unicode/norm"
)

// foldRune maps one rune for searching and quote checking. Empty string drops it.
func foldRune(r rune) string {
	switch {
	case r >= '০' && r <= '৯':
		return string('0' + (r - '০'))
	case r == '\u200c' || r == '\u200d' || r == '\ufeff' || r == '\u00ad':
		return ""
	case r == '।' || r == '॥':
		return " । "
	case r == '\u2018' || r == '\u2019':
		return "'"
	case r == '\u201c' || r == '\u201d':
		return "\""
	case r == '\u2013' || r == '\u2212' || r == '\u2011':
		return "-"
	case unicode.IsSpace(r):
		return " "
	}
	return string(r)
}

// normMap normalises s and returns, for every output rune, the start and end byte offset of its source in s.
func normMap(s string) (out []rune, from, to []int) {
	var it norm.Iter
	it.InitString(norm.NFC, s)
	pos := 0
	for !it.Done() {
		seg := string(it.Next())
		end := it.Pos()
		for _, r := range seg {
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

func normText(s string) string { o, _, _ := normMap(s); return string(o) }

// findQuote returns how a quote matches raw source text and the exact raw characters it covers.
func findQuote(raw, quote string) (kind, exact string) {
	if strings.TrimSpace(quote) == "" {
		return "not_found", ""
	}
	if strings.Contains(raw, quote) {
		return "literal", quote
	}
	r, f, t := normMap(raw)
	q, _, _ := normMap(quote)
	if len(q) < 3 {
		return "not_found", ""
	}
outer:
	for i := 0; i+len(q) <= len(r); i++ {
		for j := range q {
			if r[i+j] != q[j] {
				continue outer
			}
		}
		return "normalized", raw[f[i]:t[i+len(q)-1]]
	}
	return "not_found", ""
}
