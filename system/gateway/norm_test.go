package main

import "testing"

func TestQuote(t *testing.T) {
	t.Parallel()
	raw := "বাজেট ৪৫,৭৫০ টাকা।  Cap\u200dital “A” – ok"
	for _, c := range []struct{ q, kind, exact string }{
		{"৪৫,৭৫০ টাকা", "literal", "৪৫,৭৫০ টাকা"},
		{"45,750 টাকা", "normalized", "৪৫,৭৫০ টাকা"},
		{"Capital \"A\" - ok", "normalized", "Cap\u200dital “A” – ok"},
		{"45,751 টাকা", "not_found", ""}, {"", "not_found", ""}, {"৭৫০ টাকা", "not_found", ""}, {"৪৫", "not_found", ""}, {"apital", "not_found", ""}, {"বাজে", "not_found", ""}, {"বাজেট", "literal", "বাজেট"},
	} {
		k, e := findQuote(raw, c.q)
		if k != c.kind || e != c.exact {
			t.Errorf("%q: got %s %q", c.q, k, e)
		}
	}
	// a composed letter must equal its decomposed form
	if normText("\u09dc") != normText("\u09a1\u09bc") {
		t.Error("nukta forms differ")
	}
}
