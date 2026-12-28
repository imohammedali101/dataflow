package main

import (
	"bufio"
	"cmp"
	"crypto/sha256"
	"database/sql"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"syscall"
	"time"
)

// The rights journal is a second, separate record of every change of rights. A database restored from an old backup is
// brought up to date from it before anybody is served, so a restore cannot give back a right that was taken away.
//
// Each change is written here first, then to the database, then confirmed here. When a database is behind the journal, all
// changes are repeated in order; a change that gives more rights is repeated only if it was confirmed.
// Names, handles and paths are used instead of numbers, because numbers can mean something else after a restore.
type Change struct {
	Do      string   `json:"do"`
	User    string   `json:"user,omitempty"`
	Group   string   `json:"group,omitempty"`
	Coll    string   `json:"collection,omitempty"`
	Doc     string   `json:"doc,omitempty"`
	DocKey  string   `json:"doc_key,omitempty"` // together with Coll and Title: enough to protect a file again before it is read again
	Title   string   `json:"title,omitempty"`
	Op      string   `json:"op,omitempty"`
	Hash    string   `json:"token_hash,omitempty"`
	Expires int64    `json:"expires,omitempty"`
	Admin   bool     `json:"admin,omitempty"`
	Name    string   `json:"section,omitempty"` // an isolated section: its name, where it is, and the document that will hold it
	Spec    string   `json:"spec,omitempty"`
	Child   string   `json:"child,omitempty"`
	Shas    []string `json:"content,omitempty"` // checksums of everything this document has contained: a restored system recognises the same file under another name
}
type line struct {
	N    int64   `json:"n"`
	At   string  `json:"at"`
	C    *Change `json:"change,omitempty"`
	Done bool    `json:"done,omitempty"`
	Lost bool    `json:"lost,omitempty"` // stands for a change that could not be read any more
}

var tightens = map[string]bool{"deny": true, "revoke": true, "restrict": true, "delete": true, "user-off": true, "token": true, "member-remove": true, "lock": true, "isolate": true, "purge": true}

type Journal struct {
	f     *os.File
	path  string
	lines []line // the changes, in the order of their numbers
	done  map[int64]bool
	max   int64
	purge bool // while changes were repeated, a document was erased
}

func lineSum(b []byte) string { h := sha256.Sum256(b); return hex.EncodeToString(h[:8]) }

var lineNo = regexp.MustCompile(`"n":(\d{1,15})`)

// lockFile opens the journal for this program alone. The file may have been replaced while waiting for it.
func lockFile(path string) (*os.File, error) {
	for {
		f, err := os.OpenFile(path, os.O_RDWR|os.O_CREATE, 0o600)
		if err != nil {
			return nil, err
		}
		if err := syscall.Flock(int(f.Fd()), syscall.LOCK_EX); err != nil {
			f.Close()
			return nil, err
		}
		a, e1 := f.Stat()
		b, e2 := os.Stat(path)
		if e1 == nil && e2 == nil && os.SameFile(a, b) {
			return f, nil
		}
		f.Close()
	}
}

type badLine struct {
	text  string
	after int64 // the largest number before it
}

// openJournal reads the whole record. Every line carries its own checksum, so damage costs only the lines it has hit: the damaged file is put aside,
// the others are kept, and it is written down which changes are lost.
func openJournal(path string) (*Journal, error) {
	f, err := lockFile(path)
	if err != nil {
		return nil, err
	}
	j := &Journal{f: f, path: path, done: map[int64]bool{}}
	r, good, bad := bufio.NewReader(f), int64(0), []badLine{}
	for {
		s, err := r.ReadString('\n')
		if err == io.EOF { // a last line without its end was cut off by a power failure; its change never reached the database
			break
		}
		if err != nil {
			f.Close()
			return nil, err
		}
		good += int64(len(s))
		sum, body, _ := strings.Cut(strings.TrimSuffix(s, "\n"), " ")
		var l line
		if sum != lineSum([]byte(body)) || json.Unmarshal([]byte(body), &l) != nil || !l.Done && !l.Lost && l.C == nil {
			bad = append(bad, badLine{s, j.max})
			continue
		}
		j.take(l)
	}
	if len(bad) > 0 {
		return j, j.salvage(bad)
	}
	if err := f.Truncate(good); err != nil {
		f.Close()
		return nil, err
	}
	_, err = f.Seek(good, io.SeekStart)
	return j, err
}
func (j *Journal) take(l line) {
	switch {
	case l.Done:
		j.done[l.N] = true
	case !l.Lost:
		j.lines = append(j.lines, l)
	}
	j.max = max(j.max, l.N)
}

// salvage puts the damaged file aside and writes a sound one with everything that can still be read.
func (j *Journal) salvage(bad []badLine) error {
	last := j.max
	for _, b := range bad {
		if b.after < last { // damage in the middle shows itself: a number is missing there
			continue
		}
		n := j.max + 1 // at the end, where not even the number can be read: at least one change may be missing
		if m := lineNo.FindStringSubmatch(b.text); m != nil {
			if k, _ := strconv.ParseInt(m[1], 10, 64); k > 0 && k <= last+int64(len(bad)) {
				n = k
			}
		}
		j.max = max(j.max, n)
	}
	aside := j.path + ".damaged-" + time.Now().UTC().Format("20060102-150405.000")
	if err := copyFile(j.path, aside); err != nil {
		j.f.Close()
		return err
	}
	fmt.Fprintf(os.Stderr, "The record of rights was damaged in %d line(s). Everything that can be read was kept; the damaged file is %s\n", len(bad), aside)
	return j.rewrite()
}

// rewrite replaces the file by one that holds what is in memory. At no moment is there no file or half a file.
func (j *Journal) rewrite() error {
	old := j.f
	defer old.Close()
	f, err := os.OpenFile(j.path+".new", os.O_RDWR|os.O_CREATE|os.O_TRUNC, 0o600)
	if err != nil {
		return err
	}
	if err := syscall.Flock(int(f.Fd()), syscall.LOCK_EX); err != nil {
		f.Close()
		return err
	}
	slices.SortStableFunc(j.lines, func(a, b line) int { return cmp.Compare(a.N, b.N) })
	w := bufio.NewWriter(f)
	put := func(l line) { b, _ := json.Marshal(l); fmt.Fprintf(w, "%s %s\n", lineSum(b), b) }
	for _, l := range j.lines {
		if put(l); j.done[l.N] {
			put(line{N: l.N, Done: true})
		}
	}
	if n := len(j.lines); n == 0 || j.lines[n-1].N < j.max {
		put(line{N: j.max, Lost: true})
	}
	if err := errors.Join(w.Flush(), f.Sync()); err != nil {
		f.Close()
		return err
	}
	if err := os.Rename(j.path+".new", j.path); err != nil {
		f.Close()
		return err
	}
	j.f = f
	return nil
}

// gaps lists the changes after a number that the record does not hold.
func (j *Journal) gaps(after int64) (out []int64) {
	have := map[int64]bool{}
	for _, l := range j.lines {
		have[l.N] = true
	}
	for n := after + 1; n <= j.max; n++ {
		if !have[n] {
			out = append(out, n)
		}
	}
	return
}
func (j *Journal) close() { j.f.Close() }
func (j *Journal) write(l line) error {
	l.At = time.Now().UTC().Format(time.RFC3339Nano)
	b, _ := json.Marshal(l)
	if _, err := fmt.Fprintf(j.f, "%s %s\n", lineSum(b), b); err != nil {
		return err
	}
	return j.f.Sync()
}

func applied(tx *sql.Tx) (n int64, err error) {
	err = tx.QueryRow(`SELECT COALESCE((SELECT v FROM meta WHERE k='journal'),0)`).Scan(&n)
	return
}

// catchUp repeats what the database has missed. It returns the number of repeated changes.
func catchUp(db *sql.DB, j *Journal) (int, error) {
	tx, err := db.Begin()
	if err != nil {
		return 0, err
	}
	defer tx.Rollback()
	have, err := applied(tx)
	if err != nil {
		return 0, err
	}
	k := 0
	for _, l := range j.lines {
		if l.N > have && (tightens[l.C.Do] || j.done[l.N]) {
			if err := apply(tx, *l.C, true); err != nil {
				return 0, fmt.Errorf("rights journal, change %d: %w", l.N, err)
			}
			j.purge = j.purge || l.C.Do == "purge"
			k++
		}
	}
	if j.max <= have {
		return 0, nil
	}
	if lost := j.gaps(have); len(lost) > 0 { // perhaps something was forbidden, and nobody knows any more what
		if _, err := tx.Exec(`UPDATE state SET locked=?,rev=rev+1`, fmt.Sprintf("%d change(s) of rights could not be read from their record (number %s). Look at the rights: users, rights NAME, docs. Then: unlock", len(lost), some(lost))); err != nil {
			return 0, err
		}
	}
	if _, err := tx.Exec(`INSERT OR REPLACE INTO meta VALUES('journal',?)`, j.max); err != nil {
		return 0, err
	}
	return k, tx.Commit()
}

func some(n []int64) string {
	s := strings.Trim(fmt.Sprint(n[:min(len(n), 10)]), "[]")
	if len(n) > 10 {
		s += " ..."
	}
	return s
}

// change makes one change of rights: journal, database, confirmation.
func change(db *sql.DB, path string, c Change) error {
	j, err := openJournal(path)
	if err != nil {
		return err
	}
	defer j.close()
	if _, err := catchUp(db, j); err != nil {
		return err
	}
	tx, err := db.Begin()
	if err != nil {
		return err
	}
	defer tx.Rollback()
	have, err := applied(tx)
	if err != nil {
		return err
	}
	if err := apply(tx, c, false); err != nil {
		return err
	}
	n := max(have, j.max) + 1
	if _, err := tx.Exec(`INSERT OR REPLACE INTO meta VALUES('journal',?)`, n); err != nil {
		return err
	}
	jerr := j.write(line{N: n, C: &c})
	if jerr != nil && !tightens[c.Do] {
		return jerr
	}
	if err := tx.Commit(); err != nil {
		return err
	}
	if jerr == nil {
		jerr = j.write(line{N: n, Done: true})
	}
	if jerr != nil {
		return fmt.Errorf("the change is active, but it could not be written to the rights journal (%w): repeat it before the next restore", jerr)
	}
	return nil
}

var errNoSuch = errors.New("no such")

// apply makes a change in the database. Repeating a change has no further effect.
func apply(tx *sql.Tx, c Change, again bool) error {
	one := func(what, name, q string, a ...any) (int64, error) {
		var id int64
		err := tx.QueryRow(q, a...).Scan(&id)
		if errors.Is(err, sql.ErrNoRows) {
			return 0, fmt.Errorf("%w %s: %s", errNoSuch, what, name)
		}
		return id, err
	}
	// While old changes are repeated, a name that is missing is put in place: a person without a token, who can do nothing. A gap must not keep the system from starting.
	made := func(q string, find func() (int64, error)) (int64, error) {
		id, err := find()
		if again && errors.Is(err, errNoSuch) {
			if _, err := tx.Exec(q); err != nil {
				return 0, err
			}
			return find()
		}
		return id, err
	}
	quote := func(s string) string { return "'" + strings.ReplaceAll(s, "'", "''") + "'" }
	usr := func() (int64, error) {
		return made(`INSERT INTO users(name,disabled) VALUES(`+quote(c.User)+`,1)`, func() (int64, error) { return one("user", c.User, `SELECT id FROM users WHERE name=?`, c.User) })
	}
	grp := func() (int64, error) {
		return made(`INSERT INTO grps(name) VALUES(`+quote(c.Group)+`)`, func() (int64, error) { return one("group", c.Group, `SELECT id FROM grps WHERE name=?`, c.Group) })
	}
	col := func() (int64, error) {
		return made(`INSERT INTO collections(name) VALUES(`+quote(c.Coll)+`)`, func() (int64, error) {
			return one("collection", c.Coll, `SELECT id FROM collections WHERE name=?`, c.Coll)
		})
	}
	place := func() (int64, error) {
		id, err := one("document", c.Doc, `SELECT id FROM docs WHERE handle=?`, c.Doc)
		if !again || !errors.Is(err, errNoSuch) {
			return id, err
		}
		// The restored database is older than this document. Its rights are put in place now, before its file is read again.
		if _, err := tx.Exec(`INSERT OR IGNORE INTO collections(name) VALUES(?)`, c.Coll); err != nil {
			return 0, err
		}
		k, err := col()
		if err != nil {
			return 0, err
		}
		if id, err = one("document", c.Doc, `SELECT id FROM docs WHERE collection=? AND doc_key=?`, k, c.DocKey); err == nil {
			return id, nil
		}
		r, err := tx.Exec(`INSERT INTO docs(handle,collection,title,doc_key) VALUES(?,?,?,?)`, c.Doc, k, c.Title, c.DocKey)
		if err != nil {
			return 0, err
		}
		return r.LastInsertId()
	}
	doc := func() (int64, error) {
		id, err := place()
		if err != nil {
			return 0, err
		}
		for _, h := range c.Shas {
			if _, err := tx.Exec(`INSERT OR IGNORE INTO known(sha,doc) VALUES(?,?)`, h, id); err != nil {
				return 0, err
			}
		}
		return id, nil
	}
	exp := sql.NullInt64{Int64: c.Expires, Valid: c.Expires != 0}
	run := func(q string, a ...any) error { _, err := tx.Exec(q, a...); return err }
	rule := func(f func(st string, sid int64, ot string, oid int64) error) error {
		st, who := "u", usr
		if c.Group != "" {
			st, who = "g", grp
		}
		s, err := who()
		if err != nil {
			return err
		}
		ot, what := "c", col
		if c.Doc != "" {
			ot, what = "d", doc
		}
		o, err := what()
		if err != nil {
			return err
		}
		return f(st, s, ot, o)
	}
	put := func(effect int) error {
		return rule(func(st string, s int64, ot string, o int64) error {
			if err := run(`DELETE FROM grants WHERE stype=? AND sid=? AND otype=? AND oid=? AND op=? AND effect=?`, st, s, ot, o, c.Op, effect); err != nil {
				return err
			}
			return run(`INSERT INTO grants(stype,sid,otype,oid,op,effect,expires) VALUES(?,?,?,?,?,?,?)`, st, s, ot, o, c.Op, effect, exp)
		})
	}
	drop := func(effect int) error {
		return rule(func(st string, s int64, ot string, o int64) error {
			return run(`DELETE FROM grants WHERE stype=? AND sid=? AND otype=? AND oid=? AND effect=? AND (?6 IN('*','') OR op=?6)`, st, s, ot, o, effect, c.Op)
		})
	}
	flag := func(q string) error {
		id, err := doc()
		if err != nil {
			return err
		}
		return run(q, id)
	}
	hash, _ := hex.DecodeString(c.Hash)
	switch c.Do {
	case "user":
		return run(`INSERT INTO users(name,token_hash,is_admin,token_expires) VALUES(?,?,?,?) ON CONFLICT(name) DO UPDATE SET token_hash=excluded.token_hash,token_expires=excluded.token_expires,disabled=0`, c.User, hash, c.Admin, exp)
	case "token", "user-off", "user-on":
		id, err := usr()
		if err != nil {
			return err
		}
		if c.Do == "token" {
			return run(`UPDATE users SET token_hash=?,token_expires=? WHERE id=?`, hash, exp, id)
		}
		return run(`UPDATE users SET disabled=? WHERE id=?`, c.Do == "user-off", id)
	case "group":
		return run(`INSERT OR IGNORE INTO grps(name) VALUES(?)`, c.Group)
	case "collection":
		return run(`INSERT OR IGNORE INTO collections(name) VALUES(?)`, c.Coll)
	case "member", "member-remove":
		u, err := usr()
		if err != nil {
			return err
		}
		g, err := grp()
		if err != nil {
			return err
		}
		if c.Do == "member" {
			return run(`INSERT OR REPLACE INTO members(grp,usr,expires) VALUES(?,?,?)`, g, u, exp)
		}
		return run(`DELETE FROM members WHERE grp=? AND usr=?`, g, u)
	case "allow":
		return put(1)
	case "deny":
		return put(0)
	case "revoke":
		return drop(1)
	case "undeny":
		return drop(0)
	case "restrict":
		return flag(`UPDATE docs SET restricted=1,why=NULL WHERE id=?`)
	case "unrestrict":
		return flag(`UPDATE docs SET restricted=0,why=NULL WHERE id=?`)
	case "isolate":
		id, err := doc()
		if err != nil {
			return err
		}
		k, err := one("document", c.Doc, `SELECT collection FROM docs WHERE id=?`, id)
		if err != nil {
			return err
		}
		if err := run(`INSERT OR IGNORE INTO docs(handle,collection,title,doc_key,restricted) VALUES(?,?,?,?,1)`, c.Child, k, c.Title+" § "+c.Name, "§"+c.Doc+"/"+c.Name); err != nil {
			return err
		}
		child, err := one("section", c.Name, `SELECT id FROM docs WHERE collection=? AND doc_key=?`, k, "§"+c.Doc+"/"+c.Name)
		if err != nil {
			return err
		}
		// Until the section has been cut out, nobody sees any of it: neither the document, nor its older versions, nor the section.
		return errors.Join(
			// An open copy of the same file would still show the section.
			run(`UPDATE docs SET restricted=1,why='a copy of a document with an isolated section: restricted too' WHERE id<>?1 AND NOT restricted AND id IN(SELECT doc FROM versions WHERE state IN('active','superseded') AND sha IN(SELECT sha FROM versions WHERE doc=?1 UNION SELECT sha FROM known WHERE doc=?1))`, id),
			run(`UPDATE docs SET restricted=1,deleted=0 WHERE id=?`, child),
			run(`INSERT OR REPLACE INTO sections(doc,name,child,spec,seq) VALUES(?,?,?,?,NULL)`, id, c.Name, child, c.Spec),
			run(`DELETE FROM cuts WHERE child=?`, child),
			run(`UPDATE versions SET state='sealed' WHERE state='superseded' AND (doc=?1 OR doc IN(SELECT child FROM sections WHERE doc=?1))`, id),
			// The name may have been used before, for another part of the text. Whoever gets a right now must not find the old one.
			run(`DELETE FROM ft WHERE doc=?`, child), run(`DELETE FROM links WHERE a=?1 OR b=?1`, child),
			run(`UPDATE docs SET active_version=NULL,vec_ready=NULL WHERE id=?`, child),
			run(`UPDATE versions SET state='sealed' WHERE doc=? AND state='active'`, child),
			run(`UPDATE imports SET step='found',attempts=0,prio=-1,err=NULL WHERE (collection,path)=(SELECT collection,doc_key FROM docs WHERE id=?1) AND sha IS NOT NULL AND step<>'purged'`, id))
	case "rejoin":
		id, err := doc()
		if err != nil {
			return err
		}
		return errors.Join(
			run(`DELETE FROM grants WHERE otype='d' AND oid=(SELECT child FROM sections WHERE doc=? AND name=?)`, id, c.Name), // rights belong to this part of the text, not to its name
			run(`UPDATE docs SET deleted=1 WHERE id=(SELECT child FROM sections WHERE doc=? AND name=?)`, id, c.Name),
			run(`DELETE FROM cuts WHERE child=(SELECT child FROM sections WHERE doc=? AND name=?)`, id, c.Name),
			run(`DELETE FROM sections WHERE doc=? AND name=?`, id, c.Name),
			run(`UPDATE imports SET step='found',attempts=0,err=NULL WHERE (collection,path)=(SELECT collection,doc_key FROM docs WHERE id=?1) AND sha IS NOT NULL AND step<>'purged'`, id))
	case "delete":
		return flag(`UPDATE docs SET deleted=1 WHERE id=?`)
	case "purge":
		id, err := doc()
		if err != nil {
			return err
		}
		return purge(tx, id)
	case "undelete":
		return errors.Join(flag(`UPDATE docs SET deleted=0 WHERE id=?1 OR id IN(SELECT x.child FROM sections x JOIN versions v ON v.doc=x.child AND v.state='purged' WHERE x.doc=?1)`), // a document that had been erased is taken from its folder again
			flag(`DELETE FROM sig WHERE version IN(SELECT v.id FROM versions v JOIN docs d ON d.id=v.doc,docs me WHERE me.id=? AND v.state='purged' AND (d.id=me.id OR d.collection=me.collection AND d.doc_key LIKE '§'||me.handle||'/%'))`),
			flag(`UPDATE imports SET step='waiting',sha=NULL,size=NULL,mtime=NULL,attempts=0,err='comes back from the folder' WHERE step='purged' AND (collection,path)=(SELECT collection,doc_key FROM docs WHERE id=?)`))
	case "lock":
		return run(`UPDATE state SET locked=?,rev=rev+1`, "closed by the owner")
	case "unlock":
		return run(`UPDATE state SET locked=NULL,rev=rev+1`)
	}
	return fmt.Errorf("unknown change %q", c.Do)
}
