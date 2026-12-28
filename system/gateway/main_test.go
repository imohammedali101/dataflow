package main

import (
	"bytes"
	"context"
	"crypto/sha256"
	"database/sql"
	"encoding/binary"
	"encoding/json"
	"errors"
	"fmt"
	"hash/crc32"
	"io"
	"maps"
	"math"
	"math/rand/v2"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"sync"
	"testing"
	"time"
)

func testDB(t *testing.T) (*sql.DB, string) {
	t.Helper()
	dir := t.TempDir()
	db, err := openDB(dir+"/kg.db", 4)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { db.Close() })
	if _, err := db.Exec(schema); err != nil {
		t.Fatal(err)
	}
	return db, dir
}
func must(t *testing.T, err error) {
	t.Helper()
	if err != nil {
		t.Fatal(err)
	}
}

// addDoc writes a document with passages and vectors, as the importer does.
func addDoc(t *testing.T, db *sql.DB, id int, col int, title string, texts []string, r *rand.Rand) {
	t.Helper()
	tx, err := db.Begin()
	must(t, err)
	ex := func(q string, a ...any) { _, err := tx.Exec(q, a...); must(t, err) }
	ver := int64(1)<<40 + int64(id)
	ex(`INSERT OR IGNORE INTO collections(id,name) VALUES(?,?)`, col, fmt.Sprint("c", col))
	ex(`INSERT INTO versions(id,doc,n,sha,state,lang) VALUES(?,?,1,?,'active','xx')`, ver, id, fmt.Sprint(id))
	for i, x := range texts {
		h := sha256.Sum256([]byte(x))
		th := h[:16]
		ex(`INSERT INTO chunks VALUES(?,?,?,?,?,?)`, ver, i, i, i, x, th)
		ex(`INSERT INTO spans VALUES(?,?,1,'text','native',NULL,?,'{"line":1}',0)`, ver, i, x)
		v := make([]byte, dim)
		for j := range v {
			v[j] = byte(int8(r.NormFloat64() * 30))
		}
		ex(`INSERT OR IGNORE INTO vecs VALUES(?,1,?)`, th, binary.LittleEndian.AppendUint32(v, crc32.ChecksumIEEE(v)))
	}
	ex(`INSERT INTO docs(id,handle,collection,title,doc_key,active_version,vec_ready) VALUES(?,?,?,?,?,?,?)`, id, fmt.Sprintf("h%05d", id), col, title, title, ver, ver)
	must(t, tx.Commit())
}

var vocab = strings.Fields("pump valve motor budget rice flood river school doctor contract invoice road bridge tax salary cotton jute train ferry harbour market price wage rent land seed water power gas steel ledger audit clinic nurse teacher ঢাকা বন্যা চুক্তি বেতন হাসপাতাল নদী")

func text(r *rand.Rand) string {
	w := make([]string, 8+r.IntN(30))
	for i := range w {
		w[i] = vocab[int(math.Abs(r.NormFloat64())*12)%len(vocab)]
	}
	return strings.Join(w, " ") + fmt.Sprintf(" EQ-%d", 1000+r.IntN(400))
}

func newTest(t *testing.T, db *sql.DB) *App {
	t.Helper()
	st, err := newStore(db, 1)
	must(t, err)
	a := &App{st: st, block: newBlock([]byte("k")), mean: make([]float32, dim)}
	a.chunkText, err = db.Prepare(`SELECT search_text FROM chunks WHERE version=? AND i=?`)
	must(t, err)
	a.lock2, err = db.Prepare(secondLock)
	must(t, err)
	return a
}
func setup(t *testing.T, db *sql.DB, docs int, hidden bool) *User {
	r := rand.New(rand.NewPCG(1, 2))
	h := rand.New(rand.NewPCG(3, 4))
	for i := 1; i <= docs; i++ {
		var T []string
		for range 1 + r.IntN(6) {
			T = append(T, text(r))
		}
		addDoc(t, db, i*2, 1, fmt.Sprintf("report %d.txt", i), T, r)
		if hidden {
			addDoc(t, db, i*2+1, 2, fmt.Sprintf("secret %d.txt", i), append([]string{T[0]}, text(h)), h)
		}
	}
	_, err := db.Exec(`INSERT INTO users(id,name,token_hash) VALUES(1,'a',x'00'); INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',1,'c',1,'*',1)`)
	must(t, err)
	return &User{ID: 1}
}
func scopeOf(t *testing.T, a *App, u *User) *Scope {
	t.Helper()
	n, err := a.st.snap(context.Background())
	must(t, err)
	sc, err := n.scope(u, "search", a.st.now())
	must(t, err)
	return sc
}
func list(H []Hit) string {
	var b bytes.Buffer
	for _, h := range H {
		fmt.Fprintf(&b, "%d.%d %.9f\n", h.doc.Version, h.p-h.doc.from, h.score)
	}
	return b.String()
}

// The central promise: a hidden document changes nothing, not even the last digit of a score.
func TestHiddenDocumentsChangeNothing(t *testing.T) {
	t.Parallel()
	d1, _ := testDB(t)
	d2, _ := testDB(t)
	u := setup(t, d1, 300, false)
	setup(t, d2, 300, true)
	a, b := newTest(t, d1), newTest(t, d2)
	s1, s2 := scopeOf(t, a, u), scopeOf(t, b, u)
	if s1.n == 0 || s1.n != s2.n || len(s2.docs) != 300 {
		t.Fatal("scope", s1.n, s2.n)
	}
	r := rand.New(rand.NewPCG(9, 9))
	for range 200 {
		q := make([]float32, dim)
		for i := range q {
			q[i] = float32(r.NormFloat64())
		}
		w := terms(text(r))
		if x, y := list(s1.near(q, a.mean, 50, 100)), list(s2.near(q, b.mean, 50, 100)); x != y || x == "" {
			t.Fatal("vectors differ", x, y)
		}
		if x, y := list(s1.literal(w, 50)), list(s2.literal(w, 50)); x != y || x == "" {
			t.Fatal("words differ")
		}
	}
	for _, d := range s1.docs {
		x, y := s1.similar(d, .1, 5, nil), s2.similar(s2.docs[d.ID], .1, 5, nil)
		if list(x) != list(y) || len(x) == 0 {
			t.Fatal("similar documents differ")
		}
	}
}

// Joining blocks and loading everything again must give the same answers as growing one document at a time.
func TestSameAnswersHoweverTheIndexWasBuilt(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	u := setup(t, db, 40, true)
	a := newTest(t, db)
	r := rand.New(rand.NewPCG(5, 5))
	scopeOf(t, a, u)
	for i := 200; i < 260; i++ {
		addDoc(t, db, i, 1, fmt.Sprintf("later %d", i), []string{text(r), text(r)}, r)
		if i%7 == 0 {
			_, err := db.Exec(`UPDATE docs SET deleted=1 WHERE id=?`, 2*(i-199))
			must(t, err)
		}
		scopeOf(t, a, u)
	}
	before := len(a.st.cur.Load().segs)
	q := make([]float32, dim)
	for i := range q {
		q[i] = float32(r.NormFloat64())
	}
	get := func(a *App) string {
		sc := scopeOf(t, a, u)
		return list(sc.near(q, a.mean, 40, 3000)) + list(sc.literal([]string{"pump", "bridge", "ঢাকা", "eq-1003"}, 40)) + fmt.Sprint(sc.n, sc.tokens, sc.seen("rice"))
	}
	x := get(a)
	for range 8 {
		a.st.compact()
	}
	if n := len(a.st.cur.Load().segs); n >= before || n > 24 {
		t.Fatal("blocks were not joined", before, n)
	}
	if y := get(a); x != y {
		t.Fatal("different after joining")
	}
	if y := get(newTest(t, db)); x != y {
		t.Fatal("different after a fresh load")
	}
}

// Kept blocks give the same answers as new ones; what is damaged, outdated or of another build is never used.
func TestKeptBlocks(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	u := setup(t, db, 60, true)
	dir := t.TempDir()
	r := rand.New(rand.NewPCG(8, 8))
	q := make([]float32, dim)
	for i := range q {
		q[i] = float32(r.NormFloat64())
	}
	start := func(build uint64) (*App, string) {
		a := newTest(t, db)
		a.st.cur.Store(&Snap{rev: -1, seq: -1, docs: map[int]*Doc{}})
		a.st.dir, a.st.writes, a.st.least, a.st.program = dir, true, 1, build
		sc := scopeOf(t, a, u)
		one := sc.docs[slices.Min(slices.Collect(maps.Keys(sc.docs)))]
		return a, list(sc.near(q, a.mean, 40, 3000)) + list(sc.literal([]string{"pump", "bridge", "ঢাকা", "eq-1003"}, 40)) + list(sc.similar(one, -1, 9, nil)) + fmt.Sprint(sc.n, sc.tokens, sc.seen("rice"), sc.mend([]string{"bridgee"}))
	}
	files := func() []string { f, _ := filepath.Glob(dir + "/*"); return f }
	_, x := start(1)
	f := files()
	if len(f) != 1 {
		t.Fatal("not kept", f)
	}
	if _, y := start(1); y != x || !slices.Equal(files(), f) {
		t.Fatal("different when taken over, or not taken over", files(), f)
	}
	if _, y := start(2); y != x || slices.Equal(files(), f) {
		t.Fatal("blocks of another build were used")
	}
	f = files()
	b, err := os.ReadFile(f[0])
	must(t, err)
	for _, at := range []int{3, len(b) / 2, len(b) - 3} {
		b[at] ^= 4
		must(t, os.WriteFile(f[0], b, 0o600))
		b[at] ^= 4
		if _, y := start(2); y != x || slices.Equal(files(), f) {
			t.Fatal("a damaged block was used", at)
		}
		f = files()
	}
	must(t, os.WriteFile(f[0], b[:len(b)/16*8], 0o600))
	if _, y := start(2); y != x {
		t.Fatal("a block that was cut off was used")
	}
	// while it runs: new, changed and deleted documents, joined and kept again
	a, _ := start(2)
	for i := 300; i < 340; i++ {
		addDoc(t, db, i, 1, fmt.Sprintf("later %d", i), []string{text(r), text(r)}, r)
		if i%4 == 0 {
			_, err := db.Exec(`UPDATE docs SET deleted=1 WHERE id=?`, 2*(i-299))
			must(t, err)
		}
		scopeOf(t, a, u)
		a.st.compact()
	}
	sc := scopeOf(t, a, u)
	got := list(sc.near(q, a.mean, 40, 3000)) + list(sc.literal([]string{"pump", "ঢাকা"}, 40))
	sc = scopeOf(t, newTest(t, db), u)
	if want := list(sc.near(q, a.mean, 40, 3000)) + list(sc.literal([]string{"pump", "ঢাকা"}, 40)); got != want {
		t.Fatal("different after joining kept blocks")
	}
	if n, m := len(files()), len(a.st.cur.Load().segs); n > m {
		t.Fatal("files of old blocks stay behind", n, m)
	}
}

func TestNearIsExactAmongLooked(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	u := setup(t, db, 200, true)
	a := newTest(t, db)
	sc := scopeOf(t, a, u)
	r := rand.New(rand.NewPCG(6, 6))
	q := make([]float32, dim)
	for i := range q {
		q[i] = float32(r.NormFloat64())
	}
	var all []Hit
	for _, d := range sc.docs {
		for p := d.from; p < d.to; p++ {
			s := int64(0)
			for i := range dim {
				s += int64(math.Round(float64(q[i])*4096)) * int64(d.seg.vecs[int(p)*dim+i])
			}
			all = append(all, Hit{doc: d, p: p, score: float64(s)})
		}
	}
	slices.SortFunc(all, hitOrder)
	if x, y := list(sc.near(q, a.mean, 20, 1<<20)), list(all[:20]); x != y {
		t.Fatalf("%s\n%s", x, y)
	}
}

func TestRules(t *testing.T) {
	t.Parallel()
	db, dir := testDB(t)
	r := rand.New(rand.NewPCG(1, 2))
	for i := 1; i <= 4; i++ {
		addDoc(t, db, i, 1+i/3, fmt.Sprint("d", i), []string{"x"}, r) // 1,2 in c1; 3,4 in c2
	}
	path := dir + "/rights.log"
	do := func(c Change) {
		t.Helper()
		must(t, change(db, path, c))
	}
	a := newTest(t, db)
	see := func(name string) string {
		t.Helper()
		var id int
		must(t, db.QueryRow(`SELECT id FROM users WHERE name=?`, name).Scan(&id))
		sc := scopeOf(t, a, &User{ID: id})
		var o []string
		for _, d := range sc.docs {
			o = append(o, d.Title)
		}
		slices.Sort(o)
		return strings.Join(o, " ")
	}
	want := func(name, w string) {
		t.Helper()
		if g := see(name); g != w {
			t.Fatalf("%s sees %q, want %q", name, g, w)
		}
	}
	for _, n := range []string{"ann", "bob"} {
		do(Change{Do: "user", User: n, Hash: strings.Repeat(map[string]string{"ann": "aa", "bob": "bb"}[n], 32)})
	}
	want("ann", "")
	do(Change{Do: "group", Group: "g"})
	do(Change{Do: "group", Group: "h"})
	do(Change{Do: "member", User: "ann", Group: "g"})
	do(Change{Do: "member", User: "ann", Group: "h"})
	do(Change{Do: "allow", Group: "g", Coll: "c1", Op: "*"})
	want("ann", "d1 d2")
	want("bob", "")
	do(Change{Do: "deny", Group: "h", Doc: "h00001", Coll: "c1", Op: "*"}) // two groups with opposite rules: the refusal wins
	want("ann", "d2")
	do(Change{Do: "undeny", Group: "h", Doc: "h00001", Coll: "c1"})
	do(Change{Do: "restrict", Doc: "h00002", Coll: "c1", DocKey: "d2"})
	want("ann", "d1")
	do(Change{Do: "allow", User: "ann", Doc: "h00002", Coll: "c1", Op: "search"})
	want("ann", "d1 d2")
	do(Change{Do: "revoke", Group: "g", Coll: "c1"})
	want("ann", "d2")
	do(Change{Do: "revoke", User: "ann", Doc: "h00002", Coll: "c1"}) // the last right
	want("ann", "")
	soon := time.Now().Add(2 * time.Second).UnixMilli()
	do(Change{Do: "allow", User: "bob", Coll: "c2", Op: "*", Expires: soon})
	want("bob", "d3 d4")
	time.Sleep(2100 * time.Millisecond)
	want("bob", "")
	do(Change{Do: "lock"})
	n, err := a.st.snap(context.Background())
	must(t, err)
	if _, err := n.scope(&User{ID: 1}, "search", 0); err != errLocked {
		t.Fatal("not locked")
	}
}

// An old backup must not bring back rights that were removed later.
func TestRestoreKeepsWhatWasTakenAway(t *testing.T) {
	t.Parallel()
	db, dir := testDB(t)
	r := rand.New(rand.NewPCG(1, 2))
	addDoc(t, db, 1, 1, "d1", []string{"x"}, r)
	path := dir + "/rights.log"
	do := func(c Change) { t.Helper(); must(t, change(db, path, c)) }
	do(Change{Do: "user", User: "ann", Hash: strings.Repeat("aa", 32)})
	do(Change{Do: "allow", User: "ann", Coll: "c1", Op: "*"})
	must(t, os.WriteFile(dir+"/evidence.key", make([]byte, 32), 0o600))
	must(t, backup(db, dir, dir+"/b1"))
	addDoc(t, db, 2, 1, "d2", []string{"new and secret"}, r)
	do(Change{Do: "restrict", Doc: "h00002", Coll: "c1", DocKey: "d2", Title: "d2"})
	do(Change{Do: "token", User: "ann", Hash: strings.Repeat("cc", 32)})
	do(Change{Do: "revoke", User: "ann", Coll: "c1"})
	do(Change{Do: "user", User: "eve", Hash: strings.Repeat("ee", 32)})
	// a change that gives rights and was cut off by a power failure before it reached the database
	j, err := openJournal(path)
	must(t, err)
	must(t, j.write(line{N: j.max + 1, C: &Change{Do: "allow", User: "eve", Coll: "c1", Op: "*"}}))
	_, err = j.f.WriteString("0123 {half a li")
	must(t, err)
	j.close()
	db.Close()
	must(t, restore(dir, dir+"/b1"))
	db, err = openDB(dir+"/kg.db", 2)
	must(t, err)
	defer db.Close()
	var g, u, res, tok int
	must(t, db.QueryRow(`SELECT (SELECT COUNT(*) FROM grants),(SELECT COUNT(*) FROM users),(SELECT restricted FROM docs WHERE doc_key='d2'),(SELECT COUNT(*) FROM users WHERE name='ann' AND token_hash=?)`, bytes.Repeat([]byte{0xcc}, 32)).Scan(&g, &u, &res, &tok))
	if g != 0 || u != 2 || res != 1 || tok != 1 {
		t.Fatal("after restore: grants, users, restricted, new token =", g, u, res, tok)
	}
	b, err := os.ReadFile(path)
	must(t, err)
	b[len(b)/2] ^= 1
	must(t, os.WriteFile(path, b, 0o600))
	_, err = bringUp(db, dir) // the database knows every change, so damage in the record stops nobody
	must(t, err)
	if m, _ := filepath.Glob(path + ".damaged-*"); len(m) != 1 {
		t.Fatal("the damaged file was not kept:", m)
	}
}

// Damage in the record of rights costs only the lines it has hit, and a change that nobody can read any more is never passed over in silence.
func TestDamagedRecord(t *testing.T) {
	t.Parallel()
	hit := func(path, word string) { // turns one letter in the first line that holds this word
		b, err := os.ReadFile(path)
		must(t, err)
		b[bytes.Index(b, []byte(word))] ^= 1
		must(t, os.WriteFile(path, b, 0o600))
	}
	db, dir := testDB(t)
	path := dir + "/rights.log"
	r := rand.New(rand.NewPCG(1, 2))
	addDoc(t, db, 1, 1, "d1", []string{"x"}, r)
	do := func(c Change) { t.Helper(); must(t, change(db, path, c)) }
	do(Change{Do: "user", User: "ann", Hash: strings.Repeat("aa", 32)})
	do(Change{Do: "group", Group: "early"})
	must(t, os.WriteFile(dir+"/evidence.key", make([]byte, 32), 0o600))
	must(t, backup(db, dir, dir+"/b1"))
	do(Change{Do: "allow", User: "ann", Coll: "c1", Op: "*"})
	must(t, check(db, dir))
	hit(path, "early")
	must(t, check(db, dir)) // the backup holds what this line said
	do(Change{Do: "revoke", User: "ann", Coll: "c1"})
	do(Change{Do: "lock"})
	do(Change{Do: "unlock"})
	hit(path, "revoke")
	if err := check(db, dir); err == nil || !strings.Contains(err.Error(), "number 4") {
		t.Fatal(err)
	}
	do(Change{Do: "group", Group: "late"}) // work goes on
	db.Close()
	must(t, restore(dir, dir+"/b1"))
	db, err := openDB(dir+"/kg.db", 2)
	must(t, err)
	var locked sql.NullString
	var g int
	must(t, db.QueryRow(`SELECT locked,(SELECT COUNT(*) FROM grps) FROM state`).Scan(&locked, &g))
	if !strings.Contains(locked.String, "number 4") || g != 2 {
		t.Fatal("a lost refusal was passed over:", locked.String, g)
	}
	j, err := openJournal(path)
	must(t, err)
	if x := j.gaps(0); len(x) != 1 || x[0] != 4 { // the line that the backup still had is back
		t.Fatal(x)
	}
	j.close()
	must(t, change(db, path, Change{Do: "unlock"}))
	must(t, backup(db, dir, dir+"/b2"))
	must(t, check(db, dir))
	// the last line, so badly that not even its number can be read
	do2 := func(c Change) { t.Helper(); must(t, change(db, path, c)) }
	do2(Change{Do: "user-off", User: "ann"})
	b, err := os.ReadFile(path)
	must(t, err)
	L := bytes.Split(bytes.TrimSuffix(b, []byte("\n")), []byte("\n"))
	copy(L[len(L)-1], bytes.Repeat([]byte("?"), 60))
	copy(L[len(L)-2], bytes.Repeat([]byte("?"), 60))
	must(t, os.WriteFile(path, append(bytes.Join(L, []byte("\n")), '\n'), 0o600))
	db.Close()
	must(t, restore(dir, dir+"/b2"))
	db, err = openDB(dir+"/kg.db", 2)
	must(t, err)
	defer db.Close()
	must(t, db.QueryRow(`SELECT locked FROM state`).Scan(&locked))
	if locked.String == "" {
		t.Fatal("the lost end of the record was not noticed")
	}
}

// Rights belong to a part of the text, not to the name of a section.
func TestSectionNames(t *testing.T) {
	t.Parallel()
	db, dir := testDB(t)
	path := dir + "/rights.log"
	u := setup(t, db, 3, false)
	_, err := db.Exec(`INSERT INTO imports(collection,path,root,sha,step) VALUES(1,'report 1.txt','r','s','active'); INSERT INTO users(id,name) VALUES(9,'bob')`)
	must(t, err)
	iso := func(name string, how ...string) error {
		c := Change{Do: "isolate", Doc: "h00002", DocKey: "report 1.txt", Title: "report 1.txt", Coll: "c1"}
		return isolate(db, &c, name, how, func() error { return change(db, path, c) })
	}
	cutOut := func() {
		_, err := db.Exec(`UPDATE sections SET seq='[]'; UPDATE imports SET step='active',err=NULL; UPDATE docs SET active_version=1 WHERE doc_key LIKE '§%'; INSERT OR REPLACE INTO versions(id,doc,n,sha,state) SELECT 1,id,1,'s','active' FROM docs WHERE doc_key LIKE '§%'`)
		must(t, err)
	}
	must(t, iso("Pay", "pages", "1"))
	cutOut()
	var kid string
	must(t, db.QueryRow(`SELECT handle FROM docs WHERE doc_key LIKE '§%'`).Scan(&kid))
	must(t, change(db, path, Change{Do: "allow", User: "bob", Doc: kid, Op: "*"}))
	sees := func() bool { return scopeOf(t, newTest(t, db), &User{ID: 9}).byH[kid] != nil }
	if !sees() {
		t.Fatal("the right does not work")
	}
	if iso("Pay", "pages", "1") == nil {
		t.Fatal("a name was used twice")
	}
	_, err = db.Exec(`UPDATE imports SET step='needs_review',err=?`, lostSection+`Pay" is not where it was`)
	must(t, err)
	must(t, iso("Pay", "pages", "1")) // the file has changed: the owner says again where it is
	cutOut()
	if !sees() {
		t.Fatal("moving a section took its rights")
	}
	// a deleted document takes its sections with it
	do := func(x string) { t.Helper(); must(t, change(db, path, Change{Do: x, Doc: "h00002", Name: "Pay"})) }
	a := newTest(t, db)
	if scopeOf(t, a, &User{ID: 9}).byH[kid] == nil {
		t.Fatal("before deleting")
	}
	do("delete")
	if scopeOf(t, a, &User{ID: 9}).byH[kid] != nil {
		t.Fatal("the section of a deleted document can still be read")
	}
	if n, err := picture(db); err != nil || len(n.docs) != 2 {
		t.Fatal("who does not agree with the service", len(n.docs), err)
	}
	do("undelete")
	if scopeOf(t, a, &User{ID: 9}).byH[kid] == nil {
		t.Fatal("undelete does not bring the section back")
	}
	do("rejoin")
	must(t, iso("Pay", "pages", "1"))
	cutOut()
	if sees() {
		t.Fatal("rights on an old section open a new one of the same name")
	}
	do("delete")
	must(t, change(db, path, Change{Do: "purge", Doc: "h00002"}))
	do("rejoin")
	var step string
	must(t, db.QueryRow(`SELECT step FROM imports`).Scan(&step))
	if err := iso("New", "pages", "1"); err != errErased || step != "purged" {
		t.Fatal("an erased document was taken in again:", step, err)
	}
	_ = u
}

func TestSheets(t *testing.T) {
	t.Parallel()
	U := []sheet{{N: 1, Kind: "sheet", Label: "Report"}, {N: 2, Kind: "sheet", Label: "Notes"}, {N: 3, Kind: "sheet", Label: "2"}, {N: 4, Kind: "sheet", Label: "2026"}}
	for s, want := range map[string]string{"1": "1-1", "1-3": "1-3", "report": "1-1", "2": "", "Pay": "", "2026": "4-4", "3": "3-3", "3-1": "", "0": ""} {
		a, b, err := span(U, true, s)
		if got := fmt.Sprintf("%d-%d", a, b); err != nil && want != "" || err == nil && got != want {
			t.Errorf("%s: %s %v, want %q", s, got, err, want)
		}
	}
	for f, want := range map[string]bool{"=Pay!B2": true, "=SUM(Pay!B2:B9)": true, "='Pay'!B2": true, "=MyPay!B2": false, "=Pay2!B2": false, "=B2": false, "=IF(1,pay!A1,0)": true} {
		if refersTo(f, "Pay") != want {
			t.Error(f, "want", want)
		}
	}
}

func TestOnlyThisComputer(t *testing.T) {
	t.Parallel()
	for h, want := range map[string]bool{"127.0.0.1:8800": true, "localhost": true, "LOCALHOST:1": true, "[::1]:8800": true, "": false, "evil.test": false, "evil.test:8800": false, "127.0.0.1.evil.test": false, "localhost.evil.test:80": false, "0.0.0.0": false} {
		if ours(h) != want {
			t.Error(h, !want)
		}
	}
}
func TestEvidenceID(t *testing.T) {
	t.Parallel()
	a := &App{block: newBlock([]byte("k"))}
	id := a.evID(1<<61+5, 70000, 70009)
	if v, f, l, ok := a.openID(strings.ToUpper(id)); !ok || v != 1<<61+5 || f != 70000 || l != 70009 {
		t.Fatal(v, f, l, ok)
	}
	n := 0
	for i := range id {
		b := []byte(id)
		if b[i]++; b[i] > 'z' {
			b[i] = 'a'
		}
		if _, _, _, ok := a.openID(string(b)); ok {
			n++
		}
	}
	for _, x := range []string{"", "x", "ভ", strings.Repeat("a", 26), strings.Repeat("a", 4000)} {
		if _, _, _, ok := a.openID(x); ok {
			n++
		}
	}
	if n > 0 {
		t.Fatal("forged ids accepted:", n)
	}
}

func TestWords(t *testing.T) {
	t.Parallel()
	has := func(s string, w ...string) {
		t.Helper()
		T := terms(s)
		for _, x := range w {
			if !slices.Contains(T, x) {
				t.Errorf("%q gives %q, missing %q", s, T, x)
			}
		}
	}
	has("EQ-1003, pumps", "eq-1003", "pump", "1003")
	has("record_EQ-1003.txt", "eq-1003")
	has("Tk 12,34,500.50", "1234500.5")
	has("১২,৩৪,৫০০.৫০ টাকা", "1234500.5", "টাকা")
	has("হাসপাতালের বেতন", "হাসপাতাল", "বেতন")
	has("2026-03-31", "2026-03-31", "2026")
	has("0.50 007", "0.5", "7")
	for _, x := range []string{"", " ", "।", "----", "\x00\xff", strings.Repeat("a-", 5000)} {
		terms(x)
	}
}

func TestSQLiteIsNewEnough(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	var v string
	must(t, db.QueryRow(`SELECT sqlite_version()`).Scan(&v))
	var a, b, c int
	fmt.Sscanf(v, "%d.%d.%d", &a, &b, &c)
	if a*1e6+b*1e3+c < 3051003 { // older versions can damage the file when two programs write (WAL-reset bug)
		t.Fatal("SQLite", v)
	}
	t.Log("SQLite", v)
}

// A hundred copies of one letter take one place, and the others are named with it. Copies the reader may not see are not.
func TestCopiesShareOnePlace(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	u := setup(t, db, 30, false)
	r := rand.New(rand.NewPCG(5, 5))
	same := "the pump of the harbour was sold for a price of 900 EQ-9999"
	for i := range 700 {
		addDoc(t, db, 1000+i, 1+i%2, fmt.Sprintf("copy %d.txt", i), []string{same}, r)
	}
	a := newTest(t, db)
	sc := scopeOf(t, a, u)
	h := sc.literal(terms("pump harbour price EQ-9999"), 10)
	if len(h) != 10 || len(h[0].twins) != 5 {
		t.Fatal(len(h), len(h[0].twins))
	}
	for _, d := range h[0].twins {
		if d.Collection != 1 {
			t.Fatal("a hidden copy is named")
		}
	}
	q := make([]float32, dim)
	for i, x := range h[0].doc.seg.vecs[int(h[0].p)*dim : int(h[0].p+1)*dim] {
		q[i] = float32(x)
	}
	if n := sc.near(q, a.mean, 10, 3000); len(n) != 10 || n[0].text() != h[0].text() {
		t.Fatal(len(n))
	}
}

// Rights taken away while an answer is being prepared: the answer is made again without them.
func TestRightsAreCheckedAtTheEnd(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	u := setup(t, db, 5, false)
	a := newTest(t, db)
	runs := 0
	n, _, err := settled(context.Background(), a, u, "excerpt", func(_ context.Context, sc *Scope) (int, any, error) {
		if runs++; runs == 1 {
			_, err := db.Exec(`UPDATE docs SET restricted=1 WHERE id=4`)
			must(t, err)
		}
		return len(sc.docs), nil, nil
	})
	if err != nil || n != 4 || runs != 2 {
		t.Fatal(n, runs, err)
	}
	_, err = db.Exec(`UPDATE state SET locked='test',rev=rev+1`)
	must(t, err)
	if _, _, err := settled(context.Background(), a, u, "excerpt", func(_ context.Context, sc *Scope) (int, any, error) { return 1, nil, nil }); err == nil {
		t.Fatal("answered while locked")
	}
}

// Newer versions and conflicting values are named in a search answer, but only between documents the reader may see.
func TestConnections(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	u := setup(t, db, 5, true)
	_, err := db.Exec(`INSERT INTO links(a,b,type,conf,why) VALUES(4,2,'version_of',.9,'{"x":1}'),(2,3,'conflicts_with',.9,'{"x":2}'),(2,6,'conflicts_with',.8,'{"x":3}'),(2,8,'shares_codes',.8,'{}')`)
	must(t, err)
	a := newTest(t, db)
	sc := scopeOf(t, a, u)
	ev := []Evidence{{Document: "h00002"}, {Document: "h00002"}, {Document: "h00004"}}
	must(t, a.connections(context.Background(), joint(sc, sc), ev))
	got := fmt.Sprintln(len(ev[0].Links), len(ev[1].Links), len(ev[2].Links), ev[0].Links[0].Document, ev[0].Links[1].Document)
	if got != "2 0 1 h00004 h00006\n" {
		t.Fatal(got)
	}
}

func TestCodes(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	r := rand.New(rand.NewPCG(1, 1))
	u := setup(t, db, 3, false)
	addDoc(t, db, 100, 1, "a.txt", []string{"pump EQ-7001 budget 500", "motor AB-12-7 idle"}, r)
	addDoc(t, db, 101, 2, "b.txt", []string{"hidden EQ-7003 budget 900"}, r)
	sc := scopeOf(t, newTest(t, db), u)
	for q, want := range map[string]string{
		"budget of EQ-7001": "true false [] []", "EQ 7001": "true true [] []", "eq7001?": "true true [] []", "ab-12-7": "true true [] []",
		"EQ-7003": "false true [eq-7003] [eq-7001]", "EQ-7004": "false true [eq-7004] [eq-7001]", "budget of EQ-7003": "false false [eq-7003] [eq-7001]",
		"budget 500": "false false [] []", "on 2026-03-31": "false false [] []"} {
		tr := &Trace{}
		_, code, only := sc.codes(tokens(q), tr)
		if got := fmt.Sprint(code, only, tr.Missing, tr.Alike); got != want {
			t.Errorf("%s: %s, want %s", q, got, want)
		}
	}
}

// A person's own questions are remembered, for that person only and in a limited number.
func TestRecent(t *testing.T) {
	t.Parallel()
	var r Recent
	b := &brainAnswer{T: "x"}
	r.put(1, "q", b)
	if r.get(1, "q") != b || r.get(2, "q") != nil || r.get(1, "Q") != nil {
		t.Fatal("wrong person or question")
	}
	for i := range 100 {
		r.put(1, fmt.Sprint(i), b)
	}
	for i := range 2 * recentPeople {
		r.put(i+10, "q", b)
	}
	if len(r.m) > recentPeople || len(r.m[1]) > recentEach {
		t.Fatal(len(r.m), len(r.m[1]))
	}
	r.m = map[int][]recentItem{1: {{"old", time.Now().Add(-recentFor), b}}}
	if r.get(1, "old") != nil {
		t.Fatal("kept too long")
	}
}

// A section with rights of its own hides its document at once, and a database restored from before learns of it again.
func TestIsolate(t *testing.T) {
	t.Parallel()
	db, dir := testDB(t)
	u := setup(t, db, 3, false)
	_, err := db.Exec(`INSERT INTO imports(collection,path,root,sha,step) VALUES(1,'report 1.txt','r','s','active')`)
	must(t, err)
	must(t, func() error { _, e := db.Exec(`VACUUM INTO ?`, dir+"/old.db"); return e }())
	c := Change{Do: "isolate", Doc: "h00002", DocKey: "report 1.txt", Title: "report 1.txt", Coll: "c1", Name: "Pay", Spec: `{"units":[1,1]}`, Child: "child"}
	must(t, change(db, dir+"/rights.log", c))
	seen := func(db *sql.DB) string {
		sc := scopeOf(t, newTest(t, db), u)
		var r, k int
		var s string
		must(t, db.QueryRow(`SELECT restricted,(SELECT restricted FROM docs WHERE handle='child'),(SELECT step FROM imports) FROM docs WHERE handle='h00002'`).Scan(&r, &k, &s))
		return fmt.Sprint(len(sc.docs), sc.byH["h00002"] == nil, sc.byH["child"] == nil, r, k, s)
	}
	if got := seen(db); got != "2 true true 0 1found" {
		t.Fatal(got)
	}
	must(t, change(db, dir+"/rights.log", Change{Do: "unrestrict", Doc: "h00002"}))
	if got := seen(db); got != "2 true true 0 1found" {
		t.Fatal("unrestrict opened it:", got)
	}
	old, err := openDB(dir+"/old.db", 2)
	must(t, err)
	defer old.Close()
	j, err := openJournal(dir + "/rights.log")
	must(t, err)
	_, err = catchUp(old, j)
	j.close()
	must(t, err)
	if got := seen(old); got != "2 true true 0 1found" {
		t.Fatal("restored:", got)
	}
	if approve(db, "h00002") == nil {
		t.Fatal("approved")
	}
}

// Whatever the order of restricting, isolating and opening: until a section is cut out, nobody sees its document.
func TestIsolateInEveryOrder(t *testing.T) {
	t.Parallel()
	for _, order := range [][]string{{"restrict", "isolate"}, {"restrict", "isolate", "unrestrict"}, {"isolate", "restrict", "unrestrict"}, {"isolate", "unrestrict"}} {
		db, dir := testDB(t)
		u := setup(t, db, 2, false)
		do := func(c Change) { t.Helper(); must(t, change(db, dir+"/rights.log", c)) }
		do(Change{Do: "user", User: "boss", Hash: strings.Repeat("ab", 32)})
		do(Change{Do: "allow", User: "boss", Doc: "h00002", Coll: "c1", Op: "*"})
		var b User
		must(t, db.QueryRow(`SELECT id FROM users WHERE name='boss'`).Scan(&b.ID))
		for _, x := range order {
			do(Change{Do: x, Doc: "h00002", DocKey: "report 1.txt", Title: "report 1.txt", Coll: "c1", Name: "Pay", Spec: `{"units":[1,1]}`, Child: "child"})
		}
		a := newTest(t, db)
		if scopeOf(t, a, u).byH["h00002"] != nil || scopeOf(t, a, &b).byH["h00002"] != nil {
			t.Fatal(order, "the uncut document can be seen")
		}
		_, err := db.Exec(`UPDATE sections SET seq='[]'`) // as the importer does when the section is out
		must(t, err)
		open := scopeOf(t, a, u).byH["h00002"] != nil
		if open != (order[len(order)-1] == "unrestrict") || scopeOf(t, a, &b).byH["h00002"] == nil {
			t.Fatal(order, "after cutting: open =", open)
		}
	}
}

// A token that is switched off, replaced or runs out while a question is being answered opens nothing any more.
func TestTokenEndsDuringAQuestion(t *testing.T) {
	t.Parallel()
	for name, end := range map[string]string{"off": `UPDATE users SET disabled=1`, "new token": `UPDATE users SET token_hash=x'` + strings.Repeat("cd", 32) + `'`, "run out": `UPDATE users SET token_expires=1`, "right gone": `DELETE FROM grants`} {
		db, _ := testDB(t)
		setup(t, db, 4, false)
		h := sha256.Sum256([]byte("tok"))
		_, err := db.Exec(`UPDATE users SET token_hash=?`, h[:])
		must(t, err)
		a := newTest(t, db)
		n, err := a.st.snap(context.Background())
		must(t, err)
		u, err := n.auth("tok", a.st.now())
		must(t, err)
		calls := 0
		out, _, err := settled(context.Background(), a, u, "excerpt", func(_ context.Context, sc *Scope) (int, any, error) {
			if calls++; calls == 1 {
				_, err := db.Exec(end)
				must(t, err)
			}
			return len(sc.docs), nil, nil
		})
		must(t, err)
		if out != 0 || calls != 2 {
			t.Fatal(name, "documents still readable:", out, "calls:", calls)
		}
		// the same for a search: neither passages nor hints about codes and words
		tr := &Trace{}
		ev, _, err := a.search(context.Background(), u, []Question{{Q: "EQ-1001"}}, 5, defaults, tr)
		must(t, err)
		if len(ev) != 0 || len(tr.Alike) != 0 {
			t.Fatal(name, ev, tr.Alike)
		}
	}
}

// Hints such as similar codes come from the rights at the end of the search, not from those at its beginning.
func TestAdviceFollowsTheRights(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	r := rand.New(rand.NewPCG(1, 2))
	addDoc(t, db, 1, 1, "open", []string{"budget of EQ-5000 rice"}, r)
	addDoc(t, db, 2, 1, "later closed", []string{"budget of EQ-7001 rice"}, r)
	_, err := db.Exec(`INSERT INTO users(id,name,token_hash) VALUES(1,'a',x'00'); INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',1,'c',1,'*',1)`)
	must(t, err)
	a := newTest(t, db)
	a.pause = 300 * time.Millisecond
	go func() { time.Sleep(100 * time.Millisecond); _, _ = db.Exec(`UPDATE docs SET restricted=1 WHERE id=2`) }()
	tr := &Trace{}
	_, _, err = a.search(context.Background(), &User{ID: 1}, []Question{{Q: "EQ-7003"}, {Q: "EQ-5000"}}, 5, defaults, tr)
	must(t, err)
	if len(tr.Alike) != 0 {
		t.Fatal("a code of a closed document was named:", tr.Alike)
	}
}

// Importer and gateway read numbers by the same rule.
func TestNumbersAsTheImporterReadsThem(t *testing.T) {
	t.Parallel()
	b, err := os.ReadFile("testdata/numbers.json")
	must(t, err)
	var L [][2]*string
	must(t, json.Unmarshal(b, &L))
	for _, x := range L {
		got := asked(*x[0])
		if (got == nil) != (x[1] == nil) || got != nil && got.Cmp(num(*x[1])) != 0 {
			t.Errorf("asked %q: %v", *x[0], got)
		}
	}
	for q, want := range map[string]string{"12,50": "12,50 12 50", "1,2,3": "1,2,3 1 2 3", "12,34,500.50": "1234500.5", "১২,৫০": "12,50 12 50", "1,250": "1250"} {
		if got := strings.Join(terms(q), " "); got != want {
			t.Errorf("%s: %s, want %s", q, got, want)
		}
	}
}

func addTable(t *testing.T, db *sql.DB, doc int, sha string, tabs ...string) {
	t.Helper()
	ver := int64(1)<<40 + int64(doc)
	_, err := db.Exec(`UPDATE versions SET sha=? WHERE id=?`, sha, ver)
	must(t, err)
	for i, x := range tabs {
		_, err = db.Exec(`INSERT INTO tabs VALUES(?,?,'t','["Item","Cost","Day"]',x'01')`, ver, i)
		must(t, err)
		_, err = db.Exec(`INSERT INTO cells VALUES(?,?,0,?)`, ver, i, x)
		must(t, err)
	}
}

func TestTables(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	r := rand.New(rand.NewPCG(1, 2))
	for i := 1; i <= 5; i++ {
		addDoc(t, db, i, 1, fmt.Sprint("d", i), []string{fmt.Sprint("x", i)}, r)
	}
	T := func(item string, cost ...string) string {
		c := func(i int) string { return cost[i] }
		return fmt.Sprintf(`{"s":[0,1],"c":[["%s","%s2"],["%s","%s"],["2026-01-05","2026-03-01"]],"n":[null,["",""],null]}`, item, item, c(0), c(1))
	}
	addTable(t, db, 1, "one", T("a", "9000", "12000"))                    // what is left of a file
	addTable(t, db, 2, "one", T("b", "5", "6"))                           // the section that was cut out of it
	addTable(t, db, 3, "two", T("c", "100", "200"), T("c", "100", "200")) // two equal tables in one file: both count
	addTable(t, db, 4, "two", T("c", "100", "200"), T("c", "100", "200")) // a copy of that file: does not count again
	addTable(t, db, 5, "three", T("c", "100", "200"))                     // another file with the same table: counts
	_, err := db.Exec(`INSERT INTO users(id,name,token_hash) VALUES(1,'a',x'00'); INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',1,'c',1,'*',1)`)
	must(t, err)
	a := newTest(t, db)
	sc := scopeOf(t, a, &User{ID: 1})
	ask := func(in TableIn) *TableOut {
		t.Helper()
		o, err := a.table(context.Background(), sc, sc.byH["h00001"], in)
		must(t, err)
		return o
	}
	if o := ask(TableIn{Op: "sum", Column: "Cost", All: true}); o.Value != "21911" || len(o.Files) != 5 {
		t.Fatal(o.Value, len(o.Files), o.Note)
	}
	for v, want := range map[string]string{"10,000": "1", "১০,০০০": "1", "9000": "1", "10000.0": "1"} {
		if o := ask(TableIn{Op: "count", Filters: []Filter{{"Cost", "gt", v}}}); o.Value != want {
			t.Errorf("more than %s: %s, want %s", v, o.Value, want)
		}
	}
	if o := ask(TableIn{Op: "count", Filters: []Filter{{"Day", "ge", "2026-02-01"}}}); o.Value != "1" {
		t.Error("dates:", o.Value)
	}
	if o := ask(TableIn{Op: "count", Filters: []Filter{{"Item", "gt", "5"}}}); o.Value != "0" || !strings.Contains(o.Note, "left out") {
		t.Error("words are not larger than numbers:", o.Value, o.Note)
	}
	if o := ask(TableIn{Op: "count", Filters: []Filter{{"Item", "eq", "A"}}}); o.Value != "1" {
		t.Error("capital letters:", o.Value)
	}
	bad := func(d string, in TableIn) string {
		_, err := a.table(context.Background(), sc, sc.byH[d], in)
		var b badInput
		if !errors.As(err, &b) {
			t.Errorf("%v was accepted: %v", in, err)
		}
		return string(b)
	}
	bad("h00001", TableIn{Op: "count", Filters: []Filter{{"Cost", "gt", "12,50"}}})
	bad("h00001", TableIn{Op: "count", Filters: make([]Filter, 21)})
	// two columns of one name, one without a name, times, sums that stand in the table, hidden rows
	addDoc(t, db, 6, 1, "d6", []string{"y"}, r)
	addTable(t, db, 6, "six", `{"s":[0,1,2,3],"h":[1],"c":[["a","b","c","Grand Total:"],["1","2","3",null],["10","20","30","60"],["100","200","300","600"],["2026-03-30","2026-03-31 14:00:00","2026-04-01",null]],"n":[null,["","","",null],["","","",""],["","","",""],null]}`)
	_, err = db.Exec(`UPDATE tabs SET cols='["Item","","Amount","Amount","Day"]' WHERE version=?; UPDATE docs SET title='d6!' WHERE id=6`, int64(1)<<40+6)
	must(t, err)
	sc = scopeOf(t, a, &User{ID: 1})
	six := func(in TableIn) *TableOut {
		t.Helper()
		o, err := a.table(context.Background(), sc, sc.byH["h00006"], in)
		must(t, err)
		return o
	}
	if m := bad("h00006", TableIn{Op: "sum", Column: "Amount"}); !strings.Contains(m, "Amount #3 or Amount #4") {
		t.Error(m)
	}
	bad("h00006", TableIn{Op: "sum"})
	for c, want := range map[string]string{"Amount #4": "1200", "#3": "120", "#2": "6"} {
		if o := six(TableIn{Op: "sum", Column: c}); o.Value != want || strings.Join(o.Columns, "|") != "Item|#2|Amount #3|Amount #4|Day" || c != "#2" && !strings.Contains(o.Note, `"Grand Total:". To leave them out, add the filter: Item ne Grand Total:`) || !strings.Contains(o.Note, "1 of the rows used are hidden") {
			t.Error(c, o.Value, o.Note, o.Columns)
		}
	}
	if o := six(TableIn{Op: "sum", Column: "#3", Filters: []Filter{{"Item", "ne", "Grand Total:"}}}); o.Value != "60" || strings.Contains(o.Note, "totals") {
		t.Error(o.Value, o.Note)
	}
	for op, want := range map[string]string{"le": "2", "eq": "1", "gt": "1", "lt": "1", "ge": "2", "ne": "2"} {
		if o := six(TableIn{Op: "count", Filters: []Filter{{"Day", op, "2026-03-31"}}}); o.Value != want {
			t.Error("a day is all of it:", op, o.Value)
		}
	}
	if o := six(TableIn{Op: "count", Filters: []Filter{{"Day", "gt", "2026-03-31 13:00:00"}}}); o.Value != "2" {
		t.Error("with a time:", o.Value)
	}
	for s, want := range map[string]bool{"total": true, "grand total": true, "subtotal:": true, "sub-total (a)": true, "sum": true, "মোট": true, "সর্বমোট:": true, "total solar ltd": false, "summit": false, "totally": false, "মোটর": false, "total for march": true} {
		if looksLikeTotal.MatchString(s) != want {
			t.Error(s, "want", want)
		}
	}
	// duplicates that differ in a space count once; versions are named
	_, err = db.Exec(`INSERT INTO links VALUES(3,5,0,0,'duplicate',1,'{}'),(1,3,0,0,'version_of',.9,'{}')`)
	must(t, err)
	if o := ask(TableIn{Op: "sum", Column: "Cost", All: true}); o.Value != "21617" || !strings.Contains(o.Note, "counted once") || !strings.Contains(o.Note, "d1 and d3") {
		t.Error(o.Value, o.Note)
	}
}

// A draft must not pass because of its form: long or many quotations, cut numbers, both signs.
func TestCheckAnswer(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	r := rand.New(rand.NewPCG(1, 2))
	addDoc(t, db, 1, 1, "d1", []string{"The profit of the plant was 500 taka in March. The cost was 1,500 crore."}, r)
	_, err := db.Exec(`INSERT INTO users(id,name,token_hash) VALUES(1,'a',x'00'); INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',1,'c',1,'*',1)`)
	must(t, err)
	a := newTest(t, db)
	sc := scopeOf(t, a, &User{ID: 1})
	id := a.evID(int64(1)<<40+1, 0, 0)
	many := ""
	for i := range 230 {
		many += fmt.Sprintf(`"an invented sentence of the kind %c%c" `, 'a'+i/26, 'a'+i%26)
	}
	for s, want := range map[string]int{
		`It says "` + strings.Repeat("completely invented words ", 40) + `".`: 1,
		"It says \"completely invented words\nover two lines\".":              1,
		many: 230,
		"The profit was 500 taka. The result was -500 taka.":  1,
		"Between -500 and 500 taka.":                          1,
		`It says "The profit of the plant was 5".`:            1,
		`It says "The profit of the plant was 500 taka".`:     0,
		`It says "cost was 1" and "cost was 1,500 crore".`:    1, // 1 is not in the source either
		`Pipes of 5" and 6" were bought for 500 taka of old.`: 2,
	} {
		o, err := a.check(context.Background(), sc, CheckIn{Answer: s, IDs: []string{id}})
		must(t, err)
		if o.Problems != want {
			t.Errorf("%.60s: %d problems, want %d: %v", s, o.Problems, want, o.Claims)
		}
	}
}

// One person's hard question must not take the search by meaning away from everybody.
func TestHardQuestionHurtsNobodyElse(t *testing.T) {
	t.Parallel()
	hang := make(chan struct{})
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		b, _ := io.ReadAll(r.Body)
		if strings.Contains(string(b), "hard") {
			<-hang
		}
		json.NewEncoder(w).Encode(brainAnswer{V: make([]float32, dim)})
	}))
	defer srv.Close()
	defer close(hang)
	db, _ := testDB(t)
	a := newTest(t, db)
	a.brain, a.hc, a.memory = srv.URL, &http.Client{}, nil
	as := func(id int) context.Context { return context.WithValue(context.Background(), ctxKey{}, &User{ID: id}) }
	var wg sync.WaitGroup
	for i := range 5 {
		wg.Go(func() {
			if _, err := a.ask(as(1), fmt.Sprint("hard ", i), "", false, nil); err == nil {
				t.Error("answered")
			}
		})
	}
	for i := range 45 { // longer than the hard questions may take
		if _, err := a.ask(as(2), fmt.Sprint("easy ", i), "", false, nil); err != nil {
			t.Fatal("somebody else lost the search by meaning:", err)
		}
		time.Sleep(100 * time.Millisecond)
	}
	wg.Wait()
	srv.CloseClientConnections()
}

func TestTakingBack(t *testing.T) {
	t.Parallel()
	db, dir := testDB(t)
	_, err := db.Exec(`INSERT INTO users(name) VALUES('ann'); INSERT INTO collections(name) VALUES('c'); INSERT INTO grps(name) VALUES('g')`)
	must(t, err)
	do := func(c Change) error {
		if c.Do == "revoke" || c.Do == "undeny" {
			if err := there(db, &c); err != nil {
				return err
			}
		}
		return change(db, dir+"/rights.log", c)
	}
	must(t, do(Change{Do: "deny", User: "ann", Coll: "c", Op: "search"}))
	must(t, do(Change{Do: "deny", User: "ann", Coll: "c", Op: "open"}))
	must(t, do(Change{Do: "undeny", User: "ann", Coll: "c", Op: "open"}))
	n := 0
	must(t, db.QueryRow(`SELECT COUNT(*) FROM grants WHERE op='search'`).Scan(&n))
	if n != 1 {
		t.Fatal("too much was taken back")
	}
	for _, c := range []Change{{Do: "undeny", User: "ann", Coll: "c", Op: "open"}, {Do: "revoke", User: "ann", Coll: "c", Op: "*"}, {Do: "undeny", Group: "g", Coll: "c", Op: "*"}} {
		if do(c) == nil {
			t.Error("nothing was there to take back:", c)
		}
	}
	must(t, do(Change{Do: "undeny", User: "ann", Coll: "c", Op: "*"}))
	if groupName("@team") != "team" || groupName("group:team") != "team" || groupName("team") != "team" {
		t.Error("groups")
	}
}

// Why two documents belong together is told from the side of the one that was asked about.
func TestLinksFromBothSides(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	u := setup(t, db, 2, false)
	_, err := db.Exec(`INSERT INTO links VALUES(4,2,0,0,'conflicts_with',.8,'{"row":"rope","this":"40","other":"41"}'),(4,2,0,0,'references',.9,'{"code":"X","direction":"this document cites the other"}'),(4,2,0,0,'shares_codes',.1,'broken')`)
	must(t, err)
	a := newTest(t, db)
	sc := scopeOf(t, a, u)
	for h, want := range map[string]string{"h00004": "40 41 this document cites the other", "h00002": "41 40 the other document cites this"} {
		R, err := a.related(context.Background(), sc, sc.byH[h])
		must(t, err)
		if got := fmt.Sprint(R[1].Why["this"], " ", R[1].Why["other"], " ", R[0].Why["direction"]); got != want {
			t.Errorf("%s: %s, want %s", h, got, want)
		}
		ev := []Evidence{{Document: h}}
		must(t, a.connections(context.Background(), joint(sc, sc), ev))
		if got := fmt.Sprint(ev[0].Links[0].Why["this"], " ", ev[0].Links[0].Why["other"]); got != want[:5] {
			t.Errorf("in answers, %s: %s, want %s", h, got, want[:5])
		}
	}
}

// Text of new documents comes in beside the answers. Rights count at once, and a version that has been closed never fills the gap.
func TestNewTextComesInBesideTheAnswers(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	u := setup(t, db, 3, false)
	a := newTest(t, db)
	ctx := context.Background()
	_, err := a.st.snap(ctx)
	must(t, err)
	a.st.lazy = true
	ver := func(doc, n int, state, was string) {
		t.Helper()
		v := int64(1)<<41 + int64(doc*10+n)
		tx, err := db.Begin()
		must(t, err)
		for _, q := range []string{fmt.Sprintf(`UPDATE versions SET state='%s' WHERE doc=%d AND state='active'`, was, doc), fmt.Sprintf(`INSERT INTO versions(id,doc,n,sha,state,lang) VALUES(%d,%d,%d,'z','%s','xx')`, v, doc, n, state),
			fmt.Sprintf(`INSERT INTO chunks VALUES(%d,0,0,0,'zebra crossing',x'%032d')`, v, v), fmt.Sprintf(`INSERT INTO spans VALUES(%d,0,1,'text','native',NULL,'zebra crossing','{}',0)`, v), fmt.Sprintf(`UPDATE docs SET active_version=%d,vec_ready=NULL WHERE id=%d`, v, doc)} {
			_, err := tx.Exec(q)
			must(t, err)
		}
		must(t, tx.Commit())
	}
	ver(2, 2, "active", "superseded")
	ver(4, 2, "active", "sealed")
	sc := scopeOf(t, a, u)
	if d := sc.byH["h00002"]; d == nil || d.N != 1 {
		t.Fatal("the version before must stay until the new one is there")
	}
	if sc.byH["h00004"] != nil {
		t.Fatal("a closed version was still shown")
	}
	_, err = db.Exec(`UPDATE docs SET restricted=1 WHERE id=2`)
	must(t, err)
	if scopeOf(t, a, u).byH["h00002"] != nil {
		t.Fatal("rights must count at once")
	}
	_, err = db.Exec(`UPDATE docs SET restricted=0 WHERE id=2`)
	must(t, err)
	must(t, a.st.bring(ctx))
	sc = scopeOf(t, a, u)
	if sc.byH["h00002"].N != 2 || sc.byH["h00004"].N != 1 || len(sc.literal([]string{"zebra"}, 9)) == 0 || len(a.st.cur.Load().todo) != 0 {
		t.Fatal("the new text is not there")
	}
	// closed while its text is being brought in
	ver(6, 2, "active", "superseded")
	_ = scopeOf(t, a, u)
	_, err = db.Exec(`UPDATE docs SET restricted=1 WHERE id=6`)
	must(t, err)
	must(t, a.st.bring(ctx))
	if scopeOf(t, a, u).byH["h00006"] != nil {
		t.Fatal("a document closed meanwhile came back")
	}
}

// After going back to an old copy, a closed file is recognised by its content, documents that the system had closed itself stay closed, and the record of another installation is not mixed in.
func TestRestoreKnowsClosedContent(t *testing.T) {
	t.Parallel()
	db, dir := testDB(t)
	r := rand.New(rand.NewPCG(1, 2))
	addDoc(t, db, 1, 1, "d1", []string{"x"}, r)
	addDoc(t, db, 2, 1, "copy", []string{"y"}, r)
	do := func(c Change) { t.Helper(); must(t, change(db, dir+"/rights.log", c)) }
	do(Change{Do: "user", User: "ann", Hash: strings.Repeat("aa", 32)})
	must(t, os.WriteFile(dir+"/evidence.key", make([]byte, 32), 0o600))
	must(t, backup(db, dir, dir+"/b1"))
	addDoc(t, db, 3, 1, "young", []string{"secret"}, r)
	do(Change{Do: "restrict", Doc: "h00003", Coll: "c1", DocKey: "young", Title: "young", Shas: []string{"sha-young"}})
	_, err := db.Exec(`UPDATE docs SET restricted=1 WHERE id=2`) // done by the importer, so not in the record of rights
	must(t, err)
	db.Close()
	must(t, restore(dir, dir+"/b1"))
	db, err = openDB(dir+"/kg.db", 2)
	must(t, err)
	var a, b, c int
	must(t, db.QueryRow(`SELECT (SELECT COUNT(*) FROM known k JOIN docs d ON d.id=k.doc WHERE d.handle='h00003' AND d.restricted AND k.sha IN('sha-young','3')),(SELECT restricted FROM docs WHERE handle='h00002'),(SELECT restricted FROM docs WHERE handle='h00001')`).Scan(&a, &b, &c))
	if a != 2 || b != 1 || c != 0 {
		t.Fatal(a, b, c)
	}
	db.Close()
	// another installation with changes of its own
	db2, dir2 := testDB(t)
	for i, n := range []string{"eve", "mallory", "oscar", "peggy"} {
		must(t, change(db2, dir2+"/rights.log", Change{Do: "user", User: n, Hash: fmt.Sprintf("%064x", i+1)}))
	}
	db2.Close()
	must(t, restore(dir2, dir+"/b1"))
	db, err = openDB(dir2+"/kg.db", 2)
	must(t, err)
	defer db.Close()
	must(t, db.QueryRow(`SELECT COUNT(*),SUM(name='ann') FROM users`).Scan(&a, &b))
	if a != 1 || b != 1 {
		t.Fatal("two records were mixed:", a, b)
	}
	must(t, change(db, dir2+"/rights.log", Change{Do: "group", Group: "g"}))
	must(t, check(db, dir2))
	// a copy that cannot be brought up to date leaves everything as it was
	must(t, os.Rename(dir+"/b1/kg.db", dir+"/b1/kg.bak"))
	if restore(dir2, dir+"/b1") == nil {
		t.Fatal("restored from half a copy")
	}
	if _, err := os.Stat(dir2 + "/kg.db"); err != nil {
		t.Fatal("the running database is gone")
	}
}

// An old record that names somebody the database does not know must not keep the system from starting.
func TestRecordWithGaps(t *testing.T) {
	t.Parallel()
	db, dir := testDB(t)
	j, err := openJournal(dir + "/rights.log")
	must(t, err)
	for i, c := range []Change{{Do: "deny", User: "bob", Coll: "nowhere", Op: "*"}, {Do: "member-remove", User: "eve", Group: "staff"}} {
		must(t, j.write(line{N: int64(i + 1), C: &c}))
	}
	j.close()
	_, err = bringUp(db, dir)
	must(t, err)
	var n int
	must(t, db.QueryRow(`SELECT COUNT(*) FROM users WHERE disabled AND token_hash IS NULL`).Scan(&n))
	if n != 2 {
		t.Fatal(n)
	}
}

func TestPurge(t *testing.T) {
	db, dir := testDB(t)
	t.Setenv("KG_DATA", dir)
	r := rand.New(rand.NewPCG(1, 2))
	addDoc(t, db, 1, 1, "d1", []string{"alpha secret"}, r)
	addDoc(t, db, 2, 1, "§h00001/Pay", []string{"beta secret"}, r)
	addDoc(t, db, 3, 1, "d3", []string{"gamma"}, r)
	_, err := db.Exec(`INSERT INTO imports(collection,path,root,sha,step) VALUES(1,'d1','r','1','active'); INSERT INTO sections VALUES(1,'Pay',2,'{}','[]')`)
	must(t, err)
	if command([]string{"purge", "h00001"}) == nil || command([]string{"purge", "h00002"}) == nil {
		t.Fatal("purged without deleting first, or only a section")
	}
	must(t, backup(db, dir, dir+"/b1"))
	must(t, change(db, dir+"/rights.log", Change{Do: "delete", Doc: "h00001", Coll: "c1"}))
	must(t, command([]string{"purge", "h00001"}))
	var s string
	must(t, db.QueryRow(`SELECT (SELECT COUNT(*) FROM spans)||' '||(SELECT COUNT(*) FROM chunks)||' '||(SELECT COUNT(*) FROM vecs)||' '||(SELECT step FROM imports)||' '||(SELECT group_concat(sha) FROM (SELECT sha FROM erase ORDER BY sha))||' '||(SELECT SUM(deleted) FROM docs)`).Scan(&s))
	if s != "1 1 1 purged 1,2 2" {
		t.Fatal(s)
	}
	must(t, change(db, dir+"/rights.log", Change{Do: "undelete", Doc: "h00001", Coll: "c1"}))
	must(t, db.QueryRow(`SELECT step||COALESCE(sha,'-')||(SELECT SUM(deleted) FROM docs) FROM imports`).Scan(&s))
	if s != "waiting-0" {
		t.Fatal(s)
	}
	// Going back to a copy from before the purge must not bring the text back.
	must(t, change(db, dir+"/rights.log", Change{Do: "delete", Doc: "h00001", Coll: "c1"}))
	must(t, change(db, dir+"/rights.log", Change{Do: "purge", Doc: "h00001", Coll: "c1", DocKey: "d1", Title: "d1"}))
	db.Close()
	must(t, restore(dir, dir+"/b1"))
	db, err = openDB(dir+"/kg.db", 2)
	must(t, err)
	defer db.Close()
	must(t, db.QueryRow(`SELECT (SELECT COUNT(*) FROM spans)||' '||(SELECT step FROM imports)||' '||(SELECT SUM(deleted) FROM docs)`).Scan(&s))
	if s != "1 purged 2" {
		t.Fatal("restored:", s)
	}
}

func TestBetween(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	for i, x := range []string{"Opening", "Secret part begins", "a", "The end", "Secret part begins", "b", "Closing time"} {
		_, err := db.Exec(`INSERT INTO spans VALUES(7,?,1,'text','native',NULL,?,'{}',0)`, i, x)
		must(t, err)
	}
	for q, good := range map[[2]string]bool{{"opening", "the end"}: true, {"Secret part", "The end"}: false, {"Opening", "Secret part"}: false, {"nothing", "The end"}: false, {"Closing", "The end"}: false, {"Closing", "time"}: true} {
		if _, _, err := between(db, 7, q[0], q[1]); (err == nil) != good {
			t.Error(q, err)
		}
	}
}

func TestSignsAreChecked(t *testing.T) {
	t.Parallel()
	for s, want := range map[string]string{"fell to -5 degrees": "5", "between 3-5": "", "loss (1,200)": "1200", "change = -0.50": "0.5", "EQ-5": ""} {
		if got := strings.Join(slices.Sorted(maps.Keys(negatives(s))), ","); got != want {
			t.Errorf("%s: %s, want %s", s, got, want)
		}
	}
}

// The test question of every minute: silent while a person without rights gets nothing, and an alarm as soon as a way in exists.
func TestWatchNoticesALeak(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	setup(t, db, 20, true)
	a := newTest(t, db)
	nobody := &User{ID: -1, Name: "nobody"}
	look := func() bool {
		n, err := a.st.snap(context.Background())
		must(t, err)
		return a.leaks(context.Background(), n, nobody)
	}
	for range 20 {
		if look() {
			t.Fatal("false alarm")
		}
	}
	_, err := db.Exec(`INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',-1,'d',5,'excerpt',1)`)
	must(t, err)
	if !look() {
		t.Fatal("a leak was not noticed")
	}
}
