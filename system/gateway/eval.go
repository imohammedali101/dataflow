package main

import (
	"context"
	"encoding/json"
	"os"
	"sync"
)

// eval runs a list of questions with several sets of weights and writes what was found. For tests: it needs the files of this computer.
func eval(user, questions, weights, out string) error {
	a, err := newApp(12)
	if err != nil {
		return err
	}
	ctx := context.Background()
	var U User
	if err := a.st.db.QueryRow(`SELECT id,name FROM users WHERE name=?`, user).Scan(&U.ID, &U.Name); err != nil {
		return err
	}
	var Q []Question
	var W []Weights
	for f, p := range map[string]any{questions: &Q, weights: &W} {
		b, err := os.ReadFile(f)
		if err != nil {
			return err
		}
		if err := json.Unmarshal(b, p); err != nil {
			return err
		}
	}
	a.memory = &sync.Map{}
	type hit struct{ T, X string }
	type result struct {
		H     []hit
		Trace *Trace
	}
	R := make([][]result, len(W))
	for i, w := range W {
		for _, q := range Q {
			tr := &Trace{}
			ev, _, err := a.search(ctx, &U, []Question{q}, 10, w, tr)
			if err != nil {
				return err
			}
			h := []hit{}
			for _, e := range ev {
				t := e.Title
				for _, x := range e.AlsoIn {
					t += "|" + x.Title
				}
				h = append(h, hit{t, e.Text})
			}
			R[i] = append(R[i], result{h, tr})
		}
	}
	b, _ := json.Marshal(R)
	return os.WriteFile(out, b, 0o600)
}
