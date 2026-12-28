package main

import (
	"encoding/json"
	"net/http"
	"os"
	"sort"
	"time"
)

// journal appends one access change to a file that lives outside every database backup and flushes it to disk.
// After an old backup is restored, every tightening in this file is applied again before the gateway may serve.
// Documents are named by their permanent random handle, because numeric ids can be reused after a restore.
func (a *App) journal(r *http.Request, c policyChange, tight bool) error {
	e := map[string]any{"at": time.Now().UTC().Format(time.RFC3339Nano), "tightens": tight, "change": c}
	rev, err := a.pol.rev(r.Context())
	if err != nil {
		return err
	}
	e["rev"] = rev + 1
	if c.Action == "restrict" || c.Action == "unrestrict" || c.Action == "delete" || c.Object == "d" {
		var h string
		if err := a.db.QueryRowContext(r.Context(), `SELECT handle FROM docs WHERE id=?`, c.OID).Scan(&h); err != nil {
			return err
		}
		e["handle"] = h
	}
	b, _ := json.Marshal(e)
	f, err := os.OpenFile(a.jpath, os.O_APPEND|os.O_WRONLY|os.O_CREATE, 0o600)
	if err != nil {
		return err
	}
	defer f.Close()
	if _, err = f.Write(append(b, '\n')); err != nil {
		return err
	}
	return f.Sync()
}

type policyChange struct {
	Action  string `json:"action"` // grant, revoke, restrict, unrestrict, delete
	Subject string `json:"subject,omitempty"`
	SID     int    `json:"sid,omitempty"`
	Object  string `json:"object,omitempty"`
	OID     int    `json:"oid"`
	Op      string `json:"op,omitempty"`
	Effect  int    `json:"effect,omitempty"`
	Expires *string `json:"expires,omitempty"`
}

// admin applies one policy change and bumps the revision in the same transaction.
func (a *App) admin(w http.ResponseWriter, r *http.Request) {
	u := user(r.Context())
	if !u.Admin {
		http.Error(w, "not_found", 404)
		return
	}
	var c policyChange
	if json.NewDecoder(r.Body).Decode(&c) != nil {
		http.Error(w, "bad request", 400)
		return
	}
	// The journal is written first. If the change itself then fails, the worst case after a restore is too little access, never too much.
	tight := c.Action == "revoke" || c.Action == "restrict" || c.Action == "delete" || c.Action == "grant" && c.Effect == 0
	jerr := a.journal(r, c, tight)
	if jerr != nil && !tight {
		http.Error(w, "unavailable", 503)
		return
	}
	tx, err := a.db.BeginTx(r.Context(), nil)
	if err != nil {
		http.Error(w, "unavailable", 503)
		return
	}
	defer tx.Rollback()
	switch c.Action {
	case "grant":
		_, err = tx.Exec(`INSERT INTO grants(stype,sid,otype,oid,op,effect,expires) VALUES(?,?,?,?,?,?,?)`, c.Subject, c.SID, c.Object, c.OID, c.Op, c.Effect, c.Expires)
	case "revoke":
		_, err = tx.Exec(`DELETE FROM grants WHERE stype=? AND sid=? AND otype=? AND oid=?`, c.Subject, c.SID, c.Object, c.OID)
	case "restrict":
		_, err = tx.Exec(`UPDATE docs SET restricted=1 WHERE id=?`, c.OID)
	case "unrestrict":
		_, err = tx.Exec(`UPDATE docs SET restricted=0 WHERE id=?`, c.OID)
	case "delete":
		_, err = tx.Exec(`UPDATE docs SET deleted=1 WHERE id=?`, c.OID)
	default:
		http.Error(w, "bad request", 400)
		return
	}
	if err == nil {
		_, err = tx.Exec(`UPDATE policy_rev SET rev=rev+1 WHERE id=1`)
	}
	if err == nil {
		b, _ := json.Marshal(c)
		_, err = tx.Exec(`INSERT INTO audit(usr,tool,outcome,detail) VALUES(?,'policy','ok',?)`, u.ID, string(b))
	}
	if err == nil {
		err = tx.Commit()
	}
	if err != nil {
		http.Error(w, "unavailable", 503)
		return
	}
	if jerr != nil { // the restriction is active, but the operator must know it would not survive a restore
		http.Error(w, "applied, but the policy journal could not be written", 500)
		return
	}
	w.Write([]byte("ok"))
}

func listDocs(sc *Scope, after string) ListOut {
	L := make([]DocItem, 0, len(sc.Docs))
	for _, d := range sc.Docs {
		L = append(L, DocItem{d.Handle, d.Title, d.N})
	}
	k := func(d DocItem) string { return d.Title + "\x00" + d.Document }
	sort.Slice(L, func(i, j int) bool { return k(L[i]) < k(L[j]) })
	i := 0
	if after != "" {
		i = sort.Search(len(L), func(i int) bool { return k(L[i]) > after })
	}
	o := ListOut{Documents: L[i:min(i+50, len(L))]}
	if i+50 < len(L) {
		o.Next = k(L[i+49])
	}
	return o
}
