package main

import (
	"context"
	"crypto/sha256"
	"database/sql"
	"errors"
	"sync"
	"time"
)

var errDenied = errors.New("not_found") // the only answer for denied, deleted and nonexistent

type User struct {
	ID    int
	Admin bool
	Rev   int64
}
type Doc struct {
	ID, Version, N, Collection, Domain int
	Handle, Title, RFDoc, Dataset      string
	Bangla                             bool // most letters of the document are Bengali
}

// Scope is everything one user may do with one operation at one policy revision.
type Scope struct {
	Rev   int64
	Until time.Time
	Docs  map[int]*Doc
	ByRF  map[string]*Doc
	ByH   map[string]*Doc
}
type Policy struct {
	db *sql.DB
	mu sync.Mutex
	c  map[scopeKey]*Scope
}
type scopeKey struct {
	user int
	op   string
}

func (p *Policy) auth(ctx context.Context, token string) (*User, error) {
	h := sha256.Sum256([]byte(token))
	u := &User{}
	err := p.db.QueryRowContext(ctx, `SELECT u.id,u.is_admin,r.rev FROM users u JOIN policy_rev r ON r.id=1 WHERE u.token_hash=? AND NOT u.disabled AND (u.token_expires IS NULL OR u.token_expires>UTC_TIMESTAMP())`, h[:]).Scan(&u.ID, &u.Admin, &u.Rev)
	if err != nil {
		return nil, errDenied
	}
	return u, nil
}
func (p *Policy) rev(ctx context.Context) (r int64, err error) {
	err = p.db.QueryRowContext(ctx, `SELECT rev FROM policy_rev WHERE id=1`).Scan(&r)
	return
}

// Rules: deny by default; any deny on the document or its collection wins; a restricted document
// ignores collection grants, including for its owner; administrators get no implicit read access.
const scopeSQL = `
WITH g AS (
  SELECT otype,oid,effect,expires FROM grants WHERE op IN(?,'*') AND (expires IS NULL OR expires>UTC_TIMESTAMP()) AND (
    (stype='u' AND sid=?) OR (stype='g' AND sid IN(SELECT grp FROM members WHERE usr=? AND (expires IS NULL OR expires>UTC_TIMESTAMP())))))
SELECT d.id,v.id,v.n,d.collection,c.domain,d.handle,d.title,v.rf_doc,c.rf_dataset,COALESCE(v.lang='bn',0)
FROM docs d JOIN versions v ON v.id=d.active_version JOIN collections c ON c.id=d.collection
WHERE NOT d.deleted AND v.state='active'
 AND NOT EXISTS(SELECT 1 FROM g WHERE effect=0 AND ((otype='d' AND oid=d.id) OR (otype='c' AND oid=d.collection)))
 AND (EXISTS(SELECT 1 FROM g WHERE effect=1 AND otype='d' AND oid=d.id)
   OR (NOT d.restricted AND EXISTS(SELECT 1 FROM g WHERE effect=1 AND otype='c' AND oid=d.collection)))`

func (p *Policy) scope(ctx context.Context, u *User, op string) (*Scope, error) {
	rev, err := p.rev(ctx)
	if err != nil {
		return nil, err // policy store down: refuse
	}
	k := scopeKey{u.ID, op}
	p.mu.Lock()
	s := p.c[k]
	p.mu.Unlock()
	if s != nil && s.Rev == rev && time.Now().Before(s.Until) {
		return s, nil
	}
	s = &Scope{Rev: rev, Until: time.Now().Add(time.Hour), Docs: map[int]*Doc{}, ByRF: map[string]*Doc{}, ByH: map[string]*Doc{}}
	var exp sql.NullTime
	if err = p.db.QueryRowContext(ctx, `SELECT MIN(e) FROM (SELECT expires e FROM grants WHERE expires>UTC_TIMESTAMP() UNION ALL SELECT expires FROM members WHERE expires>UTC_TIMESTAMP()) x`).Scan(&exp); err != nil {
		return nil, err
	}
	if exp.Valid && exp.Time.Before(s.Until) {
		s.Until = exp.Time
	}
	rows, err := p.db.QueryContext(ctx, scopeSQL, op, u.ID, u.ID)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	for rows.Next() {
		d := &Doc{}
		var rf sql.NullString
		if err = rows.Scan(&d.ID, &d.Version, &d.N, &d.Collection, &d.Domain, &d.Handle, &d.Title, &rf, &d.Dataset, &d.Bangla); err != nil {
			return nil, err
		}
		d.RFDoc = rf.String
		s.Docs[d.ID], s.ByH[d.Handle] = d, d
		if d.RFDoc != "" {
			s.ByRF[d.RFDoc] = d
		}
	}
	if err = rows.Err(); err != nil {
		return nil, err
	}
	p.mu.Lock()
	p.c[k] = s
	p.mu.Unlock()
	return s, nil
}
