package main

import (
	"bytes"
	"encoding/json"
	"io"
	"log"
	"net/http"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

// queryMark tells the embedding front-end that a text is a search question. It is removed before the model sees it.
// Between the two signs stands a random word made for one request, so only the searches of that request share a vector.
// Without it, a fast answer would tell a person that somebody else has just asked the same question.
const queryMark, markEnd = "\u241f?", "\u241f"

// embedProxy sits between RAGFlow and the model server. It adds the prefixes the model was trained with, and it lets
// a search question overtake import work: passages go in small batches and wait while any question is running.
func embedProxy(env func(k, d string) string) {
	up, qp, dp := env("EMBED_UPSTREAM", "http://embed:80"), env("QUERY_PREFIX", ""), env("DOC_PREFIX", "")
	uq := env("EMBED_QUESTIONS", up) // a second model process for questions only: in a shared one a question waits for the passages in hand
	hc := &http.Client{Timeout: 5 * time.Minute, Transport: &http.Transport{MaxIdleConnsPerHost: 8}}
	var asking atomic.Int32
	var lastAsk atomic.Int64 // when the last question came, in milliseconds
	var bulk sync.Mutex
	type item struct {
		Index int             `json:"index"`
		Obj   string          `json:"object"`
		Emb   json.RawMessage `json:"embedding"`
	}
	type reply struct {
		Data  []item `json:"data"`
		Usage struct {
			P int `json:"prompt_tokens"`
			T int `json:"total_tokens"`
		} `json:"usage"`
	}
	call := func(r *http.Request, up, model string, in []string) (*reply, int, error) {
		b, _ := json.Marshal(map[string]any{"model": model, "input": in, "encoding_format": "float"})
		q, _ := http.NewRequestWithContext(r.Context(), "POST", up+"/v1/embeddings", bytes.NewReader(b))
		q.Header.Set("Content-Type", "application/json")
		res, err := hc.Do(q)
		if err != nil {
			return nil, 502, err
		}
		defer res.Body.Close()
		var o reply
		raw, _ := io.ReadAll(res.Body)
		if res.StatusCode != 200 {
			return nil, res.StatusCode, io.ErrUnexpectedEOF
		}
		if err := json.Unmarshal(raw, &o); err != nil || len(o.Data) != len(in) {
			return nil, 502, io.ErrUnexpectedEOF
		}
		return &o, 200, nil
	}
	cache := &once[reply]{m: map[string]*entry[reply]{}}
	http.HandleFunc("POST /v1/embeddings", func(w http.ResponseWriter, r *http.Request) {
		var body struct {
			Model string          `json:"model"`
			Input json.RawMessage `json:"input"`
		}
		if json.NewDecoder(io.LimitReader(r.Body, 32<<20)).Decode(&body) != nil {
			http.Error(w, "bad request", 400)
			return
		}
		var in []string
		var one string
		if json.Unmarshal(body.Input, &one) == nil {
			in = []string{one}
		} else if json.Unmarshal(body.Input, &in) != nil || len(in) == 0 {
			http.Error(w, "bad request", 400)
			return
		}
		out := reply{}
		if q, ok := strings.CutPrefix(strings.TrimSpace(in[0]), queryMark); ok && len(in) == 1 {
			asking.Add(1)
			lastAsk.Store(time.Now().UnixMilli())
			defer asking.Add(-1)
			key := q
			if _, rest, ok := strings.Cut(q, markEnd); ok {
				q = rest
			}
			o := cache.get(key, func() *reply { // several searches of one request share one vector; kept in memory only
				o, _, err := call(r, uq, body.Model, []string{qp + q})
				if err != nil {
					return nil
				}
				return o
			})
			if o == nil {
				http.Error(w, "embedding failed", 502)
				return
			}
			out = *o
		} else {
			bulk.Lock()
			defer bulk.Unlock()
			for i := 0; i < len(in); i += 2 {
				// Passages wait while people search, but never longer than 15 s, so an import slows down and does not stop.
				for t := time.Now(); r.Context().Err() == nil && time.Since(t) < 15*time.Second && (asking.Load() > 0 || time.Now().UnixMilli()-lastAsk.Load() < 2000); {
					time.Sleep(5 * time.Millisecond)
				}
				part := append([]string{}, in[i:min(i+2, len(in))]...)
				for j := range part {
					part[j] = dp + part[j]
				}
				o, code, err := call(r, up, body.Model, part)
				if err != nil {
					http.Error(w, "embedding failed", code) // the whole request fails; nothing is ever silently skipped
					return
				}
				for _, d := range o.Data {
					d.Index += i
					out.Data = append(out.Data, d)
				}
				out.Usage.P += o.Usage.P
				out.Usage.T += o.Usage.T
			}
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]any{"object": "list", "model": body.Model, "data": out.Data, "usage": out.Usage})
	})
	http.HandleFunc("GET /healthz", func(w http.ResponseWriter, r *http.Request) { w.Write([]byte("ok")) })
	log.Println("embedding front-end ready")
	log.Fatal(http.ListenAndServe(":80", nil))
}
