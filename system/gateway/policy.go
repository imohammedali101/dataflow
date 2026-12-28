package main

import (
	"crypto/sha256"
	"errors"
	"math"
	"sync"
	"sync/atomic"
)

var errDenied = errors.New("not_found") // the only answer for denied, deleted and nonexistent
var errLocked = errors.New("locked")

type User struct {
	ID      int
	Name    string
	Admin   bool
	expires int64
	hash    [32]byte // of the token this person came with; empty for people who exist only inside this program
}

// Scope is everything one person may do with one operation in one picture of the rights.
type Scope struct {
	docs    map[int]*Doc
	byH     map[string]*Doc
	until   int64
	bits    map[*Segment][]uint64 // permitted passages
	n       int                   // permitted passages in total
	tokens  int64
	waiting int          // permitted documents whose vectors have not arrived
	colls   map[int]bool // collections that this person may read as such, and therefore know by name
	atlas   atlasBox
	joints  sync.Map // with another set of rights: what both allow

	half [2]struct {
		once sync.Once
		sc   *Scope
	}
	sorted struct {
		once sync.Once
		docs []*Doc
	}
	counts  sync.Map // how often a word stands in permitted passages, and how misspelt ones were mended
	counted atomic.Int32
}
type scopeKey struct {
	user int
	op   string
}

// covers reports whether everything in o can still be read, in the same version.
func (s *Scope) covers(o *Scope) bool {
	for id, d := range o.docs {
		if x := s.docs[id]; x == nil || x.Version != d.Version {
			return false
		}
	}
	return true
}

func (n *Snap) auth(token string, now int64) (*User, error) {
	u := n.users[sha256.Sum256([]byte(token))]
	if u == nil || token == "" || u.expires != 0 && u.expires <= now {
		return nil, errDenied
	}
	return u, nil
}

// joint gives the documents that both sets allow. Everything that counts words, compares or advises works on this one, so that a person who may only read a document
// but not find it, or the other way round, learns nothing about it from an answer that does not name it.
func joint(a, b *Scope) *Scope {
	if a == nil || b == nil || a == b {
		return a
	}
	if x, ok := a.joints.Load(b); ok {
		return x.(*Scope)
	}
	s := a
	if !b.has(a) || !a.has(b) {
		s = newScope()
		for id, d := range a.docs {
			if b.docs[id] != nil {
				s.add(d)
			}
		}
		for id := range a.colls {
			if b.colls[id] {
				s.colls[id] = true
			}
		}
	}
	x, _ := a.joints.LoadOrStore(b, s)
	return x.(*Scope)
}

func newScope() *Scope {
	return &Scope{docs: map[int]*Doc{}, byH: map[string]*Doc{}, until: math.MaxInt64, bits: map[*Segment][]uint64{}, colls: map[int]bool{}}
}
func (s *Scope) add(d *Doc) {
	s.docs[d.ID], s.byH[d.Handle] = d, d
	if !d.vec {
		s.waiting++
	}
	if d.seg == nil {
		return
	}
	b := s.bits[d.seg]
	if b == nil {
		b = make([]uint64, (d.seg.n+63)/64)
		s.bits[d.seg] = b
	}
	for p := d.from; p < d.to; p++ {
		b[p>>6] |= 1 << (p & 63)
	}
	s.n += int(d.to - d.from)
	s.tokens += d.seg.tokens(d.from, d.to)
}

// scope applies the rules: deny by default; any deny on the document or its collection wins; a restricted document ignores
// rights on its collection, also for its owner; administrators get no implicit right to read.
func (n *Snap) scope(u *User, op string, now int64) (*Scope, error) {
	if n.locked != "" {
		return nil, errLocked
	}
	// The token is looked at again every time: switched off, replaced or run out, it opens nothing any more, also not for a question that is being answered.
	if u.hash != [32]byte{} {
		if x := n.users[u.hash]; x == nil || x.ID != u.ID || x.expires != 0 && x.expires <= now {
			return newScope(), nil
		}
	}
	k := scopeKey{u.ID, op}
	if v, ok := n.scopes.Load(k); ok && now < v.(*Scope).until {
		return v.(*Scope), nil
	}
	s := newScope()
	alive := func(exp int64) bool {
		if exp == 0 {
			return true
		}
		if exp > now {
			s.until = min(s.until, exp)
			return true
		}
		return false
	}
	type obj struct {
		doc bool
		id  int
	}
	allow, deny := map[obj]bool{}, map[obj]bool{}
	use := func(gs []grant) {
		for _, g := range gs {
			if (g.op == op || g.op == "*") && alive(g.expires) {
				if g.allow {
					allow[obj{g.doc, g.oid}] = true
				} else {
					deny[obj{g.doc, g.oid}] = true
				}
			}
		}
	}
	use(n.grants[subject{false, u.ID}])
	for _, m := range n.groups[u.ID] {
		if alive(m.expires) {
			use(n.grants[subject{true, m.grp}])
		}
	}
	for o := range allow {
		if !o.doc && !deny[o] {
			s.colls[o.id] = true
		}
	}
	if len(allow) > 0 {
		for id, d := range n.docs {
			o, c := obj{true, id}, obj{false, d.Collection}
			if deny[o] || deny[c] || !(allow[o] || !d.Restricted && allow[c]) {
				continue
			}
			s.add(d)
		}
	}
	n.scopes.Store(k, s)
	return s, nil
}
