package main

import (
	"slices"
	"testing"
)

func TestWithOther(t *testing.T) {
	m := []string{"a", "b", "c", "d", "e", "f", "g"}
	for _, c := range []struct {
		other []string
		k     int
		want  []string
	}{
		{nil, 6, m},
		{[]string{"x", "y", "z"}, 6, []string{"a", "b", "c", "d", "x", "y", "e", "f", "g"}},
		{[]string{"a", "x"}, 6, []string{"a", "b", "c", "d", "x", "e", "f", "g"}},
		{[]string{"x"}, 1, []string{"a", "x", "b", "c", "d", "e", "f", "g"}},
	} {
		if g := withOther(m, c.other, c.k); c.k > 1 && !slices.Equal(g, c.want) {
			t.Fatalf("%v %d: %v", c.other, c.k, g)
		} else if g[0] != "a" {
			t.Fatal("first place must stay")
		}
	}
	if g := withOther(nil, []string{"x"}, 3); !slices.Equal(g, []string{"x"}) {
		t.Fatal(g)
	}
	if !mostlyBangla("পাম্প EQ") || mostlyBangla("pump প") || !codeRe.MatchString("budget of EQ-1001") || codeRe.MatchString("budget in 2026") {
		t.Fatal("language or code rule")
	}
}
