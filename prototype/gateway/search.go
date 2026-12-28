package main

import (
	"crypto/rand"
	"bytes"
	"context"
	"crypto/hmac"
	"crypto/sha256"
	"database/sql"
	"encoding/base32"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"sort"
	"strings"
	"sync"
	"time"
	"regexp"
	"slices"
)

type App struct {
	db      *sql.DB
	pol     *Policy
	rf      string
	embed   string
	rerank  string
	key     []byte
	hc      *http.Client
	domKeys map[int]string
	mu      sync.Mutex
	// test hook: pause between candidate selection and release, to prove revocation races are caught
	pause time.Duration
	jpath string // policy journal, outside every backup
	mode  string // test hook: lexical, vector, native or norerank
}

type Hit struct {
	doc    *Doc
	chunk  int
	first  int
	last   int
	score  float64
	search string
}
type Evidence struct {
	ID       string            `json:"evidence_id"`
	Document string            `json:"document"`
	Title    string            `json:"title"`
	Version  int               `json:"version"`
	Text     string            `json:"text"`
	Where    []map[string]any `json:"where"`
	Kind     string            `json:"text_source"` // native, ocr or chart_xml
	Notes    []string          `json:"notes,omitempty"`
}

func (a *App) apiKey(ctx context.Context, dom int) (string, error) {
	a.mu.Lock()
	k, ok := a.domKeys[dom]
	a.mu.Unlock()
	if ok {
		return k, nil
	}
	if err := a.db.QueryRowContext(ctx, `SELECT api_key FROM domains WHERE id=?`, dom).Scan(&k); err != nil {
		return "", err
	}
	a.mu.Lock()
	a.domKeys[dom] = k
	a.mu.Unlock()
	return k, nil
}

type rfChunk struct {
	ID    string `json:"chunk_id"`
	ID2   string `json:"id"`
	Doc   string `json:"doc_id"`
	Doc2  string `json:"document_id"`
	KB    string `json:"kb_id"`
	Score float64
}

// leg runs one candidate list inside one security domain. The document list is never empty.
func (a *App) leg(ctx context.Context, dom int, datasets, docs []string, q, mode string, n int) ([]rfChunk, error) {
	if len(docs) == 0 || len(datasets) == 0 {
		return nil, errors.New("refusing unscoped search")
	}
	key, err := a.apiKey(ctx, dom)
	if err != nil {
		return nil, err
	}
	body := map[string]any{"dataset_ids": datasets, "document_ids": docs, "question": q, "page": 1, "page_size": n, "rerank_candidates_count": n,
		"knn_top_k": n, "knn_num_candidates": max(4*n, 200), "similarity_threshold": 0.0, "include_knowledge_compilation": false, "highlight": false}
	switch mode {
	case "vector":
		body["vector_only"] = true
	case "lexical":
		body["lexical_only"] = true
	}
	b, _ := json.Marshal(body)
	r, _ := http.NewRequestWithContext(ctx, "POST", a.rf+"/api/v1/datasets/search", bytes.NewReader(b))
	r.Header.Set("Content-Type", "application/json")
	r.Header.Set("Authorization", "Bearer "+key)
	res, err := a.hc.Do(r)
	if err != nil {
		return nil, err
	}
	defer res.Body.Close()
	raw, err := io.ReadAll(io.LimitReader(res.Body, 32<<20))
	if err != nil {
		return nil, err
	}
	var out struct {
		Code int    `json:"code"`
		Msg  string `json:"message"`
		Data struct {
			Chunks []rfChunk `json:"chunks"`
		} `json:"data"`
	}
	if err := json.Unmarshal(raw, &out); err != nil || out.Code != 0 {
		return nil, fmt.Errorf("search backend: %d", out.Code)
	}
	return out.Data.Chunks, nil
}


type Trace struct{ Scope, Legs, Merge, Rerank, Release float64 }

func ms(t time.Time) float64 { return float64(time.Since(t).Microseconds()) / 1000 }

func (a *App) search(ctx context.Context, u *User, q string, k int, mode string, tr *Trace) ([]Evidence, error) {
	t := time.Now()
	sc, err := a.pol.scope(ctx, u, "search")
	if err != nil {
		return nil, err
	}
	tr.Scope = ms(t)
	nq := normText(q)
	if nq == "" {
		return []Evidence{}, nil
	}
	bn, code := mostlyBangla(nq), codeRe.MatchString(q)
	type grp struct{ ds, docs, other map[string]bool }
	G := map[int]*grp{}
	for _, d := range sc.Docs {
		if d.RFDoc == "" {
			continue
		}
		g := G[d.Domain]
		if g == nil {
			g = &grp{map[string]bool{}, map[string]bool{}, map[string]bool{}}
			G[d.Domain] = g
		}
		g.ds[d.Dataset], g.docs[d.RFDoc] = true, true
		if d.Bangla != bn {
			g.other[d.RFDoc] = true
		}
	}
	if len(G) == 0 {
		return []Evidence{}, nil
	}
	n := max(4*k, 40)
	mark := queryMark + rand.Text() + markEnd
	t = time.Now()
	type part struct {
		leg string
		c   []rfChunk
		err error
	}
	var wg sync.WaitGroup
	var mu sync.Mutex
	var parts []part
	keys := func(m map[string]bool) []string {
		o := make([]string, 0, len(m))
		for x := range m {
			o = append(o, x)
		}
		sort.Strings(o)
		return o
	}
	for dom, g := range G {
		ds, docs := keys(g.ds), keys(g.docs)
		for _, m := range []string{"lexical", "vector", "native", "other"} {
			if (m == "native") != (mode == "native") || (mode == "lexical" || mode == "vector") && mode != m {
				continue
			}
			scope, how := docs, m
			if m == "other" { // documents in the other language, ranked among themselves so that same-language matches cannot crowd them out
				if code || len(g.other) == 0 {
					continue
				}
				scope, how = keys(g.other), "vector"
			}
			wg.Go(func() {
				text := nq
				if how == "vector" {
					text = mark + nq
				}
				c, err := a.leg(ctx, dom, ds, scope, text, how, n)
				mu.Lock()
				parts = append(parts, part{m, c, err})
				mu.Unlock()
			})
		}
	}
	wg.Wait()
	tr.Legs = ms(t)
	t = time.Now()
	// Rank fusion with a small constant: the best hit of one search must beat a middling hit of both.
	const rankK = 5
	rrf, oth := map[string]float64{}, map[string]float64{}
	docOf := map[string]*Doc{}
	fails := 0
	for _, p := range parts {
		if p.err != nil {
			fails++
			continue
		}
		for i, c := range p.c {
			id, rd := c.ID, c.Doc
			if id == "" {
				id = c.ID2
			}
			if rd == "" {
				rd = c.Doc2
			}
			d := sc.ByRF[rd]
			if d == nil { // backend returned something outside the scope it was given
				a.audit(ctx, u, "search", "scope_violation", sc.Rev, nil)
				return nil, errors.New("integrity stop")
			}
			switch {
			case p.leg == "other":
				oth[id] += 1 / float64(rankK+i+1)
			case p.leg == "lexical" && !code:
				rrf[id] += .5 / float64(rankK+i+1) // wording counts half unless the question names a code
			default:
				rrf[id] += 1 / float64(rankK+i+1)
			}
			docOf[id] = d
		}
	}
	if fails > 0 {
		return nil, errors.New("search is temporarily unavailable") // never present partial results as complete
	}
	ids := withOther(ranked(rrf), ranked(oth), k)
	if len(ids) > n {
		ids = ids[:n]
	}
	hits, err := a.loadHits(ctx, ids, docOf)
	if err != nil {
		return nil, err
	}
	tr.Merge = ms(t)
	if a.rerank != "" && mode != "norerank" {
		t = time.Now()
		hits = a.doRerank(ctx, nq, hits)
		tr.Rerank = ms(t)
	}
	if len(hits) > k {
		hits = hits[:k]
	}
	if a.pause > 0 {
		time.Sleep(a.pause)
	}
	t = time.Now()
	ev, err := a.release(ctx, u, hits)
	tr.Release = ms(t)
	return ev, err
}

func ranked(s map[string]float64) []string {
	ids := make([]string, 0, len(s))
	for id := range s {
		ids = append(ids, id)
	}
	sort.Slice(ids, func(i, j int) bool {
		if s[ids[i]] != s[ids[j]] {
			return s[ids[i]] > s[ids[j]]
		}
		return ids[i] < ids[j]
	})
	return ids
}

// withOther gives the last places of the answer (two of six) to documents in the other language, if they are not there already.
func withOther(main, other []string, k int) []string {
	keep := min(max(k-max(k/3, 1), 1), len(main))
	out := append([]string{}, main[:keep]...)
	for _, id := range other {
		if len(out) >= k {
			break
		}
		if !slices.Contains(out, id) {
			out = append(out, id)
		}
	}
	for _, id := range main[keep:] {
		if !slices.Contains(out, id) {
			out = append(out, id)
		}
	}
	return out
}

var codeRe = regexp.MustCompile(`(?i)\b[a-z]{1,6}[-/]?\d{2,}`)

func mostlyBangla(s string) bool {
	b, o := 0, 0
	for _, r := range s {
		if r >= 0x0980 && r <= 0x09ff {
			b++
		} else if r < 128 && (r|32) >= 'a' && (r|32) <= 'z' {
			o++
		}
	}
	return b > 0 && b >= o
}

func (a *App) loadHits(ctx context.Context, ids []string, docOf map[string]*Doc) ([]*Hit, error) {
	if len(ids) == 0 {
		return nil, nil
	}
	args := make([]any, len(ids))
	for i, x := range ids {
		args[i] = x
	}
	rows, err := a.db.QueryContext(ctx, `SELECT rf_chunk,version,i,first_span,last_span,search_text FROM chunks WHERE rf_chunk IN(?`+strings.Repeat(",?", len(ids)-1)+`)`, args...)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	by := map[string]*Hit{}
	for rows.Next() {
		var id string
		var ver int
		h := &Hit{}
		if err := rows.Scan(&id, &ver, &h.chunk, &h.first, &h.last, &h.search); err != nil {
			return nil, err
		}
		if d := docOf[id]; d != nil && d.Version == ver {
			h.doc = d
			by[id] = h
		}
	}
	out := []*Hit{}
	for _, id := range ids {
		if h := by[id]; h != nil {
			out = append(out, h)
		}
	}
	return out, rows.Err()
}

func (a *App) doRerank(ctx context.Context, q string, hits []*Hit) []*Hit {
	n := min(len(hits), 12)
	docs := make([]string, n)
	for i := range n {
		docs[i] = hits[i].search
	}
	b, _ := json.Marshal(map[string]any{"query": q, "documents": docs})
	c, cancel := context.WithTimeout(ctx, 600*time.Millisecond)
	defer cancel()
	r, _ := http.NewRequestWithContext(c, "POST", a.rerank+"/v1/rerank", bytes.NewReader(b))
	r.Header.Set("Content-Type", "application/json")
	res, err := a.hc.Do(r)
	if err != nil {
		return hits
	}
	defer res.Body.Close()
	var o struct {
		Results []struct {
			Index int     `json:"index"`
			Score float64 `json:"relevance_score"`
		} `json:"results"`
	}
	if json.NewDecoder(res.Body).Decode(&o) != nil || len(o.Results) != n {
		return hits
	}
	sort.SliceStable(o.Results, func(i, j int) bool { return o.Results[i].Score > o.Results[j].Score })
	out := make([]*Hit, 0, len(hits))
	for _, x := range o.Results {
		out = append(out, hits[x.Index])
	}
	return append(out, hits[n:]...)
}

func (a *App) evID(version, first, last int) string {
	m := hmac.New(sha256.New, a.key)
	fmt.Fprintf(m, "ev|%d|%d|%d", version, first, last)
	return strings.ToLower(base32.StdEncoding.WithPadding(base32.NoPadding).EncodeToString(m.Sum(nil)[:16]))
}

// release re-reads the current policy immediately before returning text, so a revocation during the request wins.
func (a *App) release(ctx context.Context, u *User, hits []*Hit) ([]Evidence, error) {
	sc, err := a.pol.scope(ctx, u, "excerpt")
	if err != nil {
		return nil, err
	}
	out := []Evidence{}
	for _, h := range hits {
		d := sc.Docs[h.doc.ID]
		if d == nil || d.Version != h.doc.Version {
			continue
		}
		e, err := a.evidence(ctx, d, h.first, h.last)
		if err != nil {
			return nil, err
		}
		if _, err = a.db.ExecContext(ctx, `INSERT IGNORE INTO evidence(id,version,first_span,last_span) VALUES(?,?,?,?)`, e.ID, d.Version, h.first, h.last); err != nil {
			return nil, err
		}
		out = append(out, *e)
	}
	if rev, err := a.pol.rev(ctx); err != nil || rev != sc.Rev { // changed while reading: check once more
		if err != nil {
			return nil, err
		}
		s2, err := a.pol.scope(ctx, u, "excerpt")
		if err != nil {
			return nil, err
		}
		keep := out[:0]
		for _, e := range out {
			if s2.ByH[e.Document] != nil {
				keep = append(keep, e)
			}
		}
		out = keep
	}
	return out, nil
}

func (a *App) evidence(ctx context.Context, d *Doc, first, last int) (*Evidence, error) {
	return a.evidenceV(ctx, d, d.Version, d.N, first, last)
}
func (a *App) evidenceV(ctx context.Context, d *Doc, ver, n, first, last int) (*Evidence, error) {
	rows, err := a.db.QueryContext(ctx, `SELECT txt,loc,src,conf,hidden FROM spans WHERE version=? AND i BETWEEN ? AND ? ORDER BY i`, ver, first, last)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	e := &Evidence{ID: a.evID(ver, first, last), Document: d.Handle, Title: d.Title, Version: n, Kind: "native"}
	var tx []string
	note := map[string]bool{}
	for rows.Next() {
		var t, src string
		var loc json.RawMessage
		var conf sql.NullFloat64
		var hid bool
		if err := rows.Scan(&t, &loc, &src, &conf, &hid); err != nil {
			return nil, err
		}
		tx = append(tx, t)
		var w map[string]any
		if err := json.Unmarshal(loc, &w); err != nil {
			return e, err
		}
		e.Where = append(e.Where, w)
		if src != "native" {
			e.Kind = src
		}
		if src == "ocr" {
			note["Machine transcription of a scan; check the page before quoting."] = true
		}
		if hid {
			note["This row is hidden in the original file."] = true
		}
	}
	for x := range note {
		e.Notes = append(e.Notes, x)
	}
	e.Text = strings.Join(tx, "\n")
	return e, rows.Err()
}

func (a *App) audit(ctx context.Context, u *User, tool, outcome string, rev int64, detail any) {
	b, _ := json.Marshal(detail)
	id := 0
	if u != nil {
		id = u.ID
	}
	_, _ = a.db.ExecContext(context.WithoutCancel(ctx), `INSERT INTO audit(usr,tool,outcome,rev,detail) VALUES(?,?,?,?,?)`, id, tool, outcome, rev, string(b))
}
