package main

import (
	"context"
	"crypto/rand"
	"crypto/sha256"
	"database/sql"
	"encoding/base32"
	"encoding/hex"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"net/http"
	"os"
	"path/filepath"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"syscall"
	"time"
	"unicode"
)

const usage = `kg: rights and care of the knowledge system

People and groups
  user NAME [-until DATE]            create a user, or renew one; prints a new token once
  token NAME [-until DATE]           replace a lost or leaked token; the old one stops at once. An end date stays unless
                                     you give another one or -forever
  user-off NAME | user-on NAME       switch a user off or on
  group NAME                         create a group
  member NAME GROUP [-until DATE]    put a user in a group
  member-remove NAME GROUP
Rights (WHO = user name or group:NAME, WHAT = collection name or doc:HANDLE)
  allow WHO WHAT [-op search|excerpt|open|download] [-until DATE]
  deny WHO WHAT                      a refusal always wins
  revoke WHO WHAT [-op ...]          take back an allowance
  undeny WHO WHAT [-op ...]          take back a refusal
  restrict HANDLE                    only people with a right on this very document can still see it
  unrestrict HANDLE
  isolate HANDLE NAME pages 5-7      give pages or slides of a document rights of their own
  isolate HANDLE NAME sheet "PAY"    the same for a sheet of a workbook
  isolate HANDLE NAME from TEXT to TEXT   the same for everything between two texts. The section becomes a restricted
                                     document; for everybody without a right on it, it does not exist
  rejoin HANDLE NAME                 put an isolated section back into its document
  delete HANDLE | undelete HANDLE    remove a document from every answer, or bring it back
  purge HANDLE                       erase the text of a deleted document for good
  lock | unlock                      stop or resume all answers
Words
  word BANGLA ENGLISH                a pair of words that belongs together, used when a question is translated
  word-remove BANGLA ENGLISH | words
Looking
  docs [TEXT]    cite HANDLE    who HANDLE    rights NAME    users    status    audit [COUNT]    check
  problems                           files that could not be read, need a look, are in use or have disappeared
  approve HANDLE                     accept a reading that was held back for review
  retry [-all]                       read all failed files once more; -all: every file, for example after a new version of the reading program
  test                               60 test questions, made from random documents
Copies
  backup FOLDER                      one consistent copy, checked after writing
  restore FOLDER                     stop the system first; rights taken away since the backup stay taken away
`

func command(args []string) error {
	dir := env("KG_DATA", "/data")
	cmd, rest := args[0], args[1:]
	fs := flag.NewFlagSet(cmd, flag.ContinueOnError)
	until := fs.String("until", "", "2027-01-31 or 2027-01-31T17:00")
	op := fs.String("op", "*", "")
	forever := fs.Bool("forever", false, "")
	admin := fs.Bool("admin", false, "")
	whole := fs.Bool("all", false, "")
	var pos []string
	for len(rest) > 0 { // options may stand anywhere
		if err := fs.Parse(rest); err != nil {
			return err
		}
		if rest = fs.Args(); len(rest) > 0 {
			pos, rest = append(pos, rest[0]), rest[1:]
		}
	}
	arg := func(i int) string {
		if i < len(pos) {
			return pos[i]
		}
		return ""
	}
	need := map[string]int{"user": 1, "token": 1, "user-off": 1, "user-on": 1, "group": 1, "collection": 1, "member": 2, "member-remove": 2, "allow": 2, "deny": 2, "revoke": 2, "undeny": 2, "restrict": 1, "unrestrict": 1, "delete": 1, "undelete": 1, "purge": 1, "word": 2, "word-remove": 2, "who": 1, "cite": 1, "rights": 1, "backup": 1, "restore": 1, "approve": 1, "isolate": 4, "rejoin": 2}
	if len(pos) < need[cmd] {
		return fmt.Errorf("%s needs %d argument(s)\n\n%s", cmd, need[cmd], usage)
	}
	if cmd == "restore" {
		return restore(dir, arg(0))
	}
	if cmd == "help" || cmd == "-h" || cmd == "--help" {
		fmt.Print(usage)
		return nil
	}
	if cmd == "healthy" {
		r, err := (&http.Client{Timeout: 8 * time.Second}).Get("http://127.0.0.1:8800/healthz")
		if err != nil {
			return err
		}
		r.Body.Close()
		if r.StatusCode != 200 {
			return errors.New("not healthy")
		}
		return nil
	}
	setClock()
	db, err := openDB(dir+"/kg.db", 4)
	if err != nil {
		return err
	}
	defer db.Close()
	if _, err := ensureSchema(db); err != nil {
		return err
	}
	c := Change{Do: cmd, Op: *op, Admin: *admin}
	if *until != "" {
		for _, f := range []string{"2006-01-02", "2006-01-02T15:04", time.RFC3339} {
			if t, e := time.ParseInLocation(f, *until, time.Local); e == nil {
				c.Expires = t.UnixMilli()
			}
		}
		if len(*until) == 10 && c.Expires != 0 { // until a day means: to its end
			c.Expires = time.UnixMilli(c.Expires).AddDate(0, 0, 1).UnixMilli()
		}
		if c.Expires == 0 {
			return errors.New("-until needs a date such as 2027-01-31")
		}
		if c.Expires <= time.Now().UnixMilli() {
			return errors.New("-until lies in the past")
		}
		fmt.Fprintln(os.Stderr, "valid until", time.UnixMilli(c.Expires).Format(clockFormat))
	}
	setDoc := func(h string) error {
		c.Doc = strings.TrimPrefix(h, "doc:")
		err := db.QueryRow(`SELECT d.doc_key,d.title,c.name FROM docs d JOIN collections c ON c.id=d.collection WHERE d.handle=?`, c.Doc).Scan(&c.DocKey, &c.Title, &c.Coll)
		if errors.Is(err, sql.ErrNoRows) {
			return errors.New("no document has this handle; find it with: docs TEXT")
		}
		if err != nil {
			return err
		}
		rows, err := db.Query(`SELECT sha FROM versions WHERE doc=(SELECT id FROM docs WHERE handle=?1) UNION SELECT sha FROM known WHERE doc=(SELECT id FROM docs WHERE handle=?1) UNION SELECT sha FROM imports WHERE sha IS NOT NULL AND (collection,path)=(SELECT collection,doc_key FROM docs WHERE handle=?1) ORDER BY 1`, c.Doc)
		if err != nil {
			return err
		}
		defer rows.Close()
		for rows.Next() {
			var x string
			if err := rows.Scan(&x); err != nil {
				return err
			}
			c.Shas = append(c.Shas, x)
		}
		return rows.Err()
	}
	save := func() error { return change(db, dir+"/rights.log", c) }
	switch cmd {
	case "user", "token":
		c.User = arg(0)
		if groupName(c.User) != c.User || strings.TrimSpace(c.User) == "" {
			return errors.New("a user name cannot be empty or start with @ or group:")
		}
		var off bool
		var end sql.NullInt64
		err := db.QueryRow(`SELECT disabled,token_expires FROM users WHERE name=?`, c.User).Scan(&off, &end)
		switch {
		case errors.Is(err, sql.ErrNoRows):
			if cmd == "token" {
				return errors.New("nobody has this name; make the person known first: user " + c.User)
			}
		case err != nil:
			return err
		case off:
			return errors.New("this person is switched off; first: user-on " + c.User)
		case end.Valid && c.Expires == 0 && !*forever: // an end date never disappears without being asked
			if c.Expires = end.Int64; c.Expires <= time.Now().UnixMilli() {
				return errors.New("the token of this person ended on " + time.UnixMilli(end.Int64).Format(clockFormat) + ": give a new date with -until, or -forever")
			}
			fmt.Fprintln(os.Stderr, "still valid only until", time.UnixMilli(c.Expires).Format(clockFormat), "(change it with -until or -forever)")
		}
		b := make([]byte, 32)
		if _, err := rand.Read(b); err != nil {
			return err
		}
		tok := "kg_" + strings.ToLower(base32.StdEncoding.WithPadding(base32.NoPadding).EncodeToString(b))
		h := sha256.Sum256([]byte(tok))
		c.Hash = hex.EncodeToString(h[:])
		if err := save(); err != nil {
			return err
		}
		fmt.Println(tok)
		return nil
	case "user-off", "user-on":
		c.User = arg(0)
		return save()
	case "group":
		c.Group = groupName(arg(0))
		return save()
	case "collection":
		c.Coll = arg(0)
		return save()
	case "member", "member-remove":
		c.User, c.Group = arg(0), groupName(arg(1))
		return save()
	case "allow", "deny", "revoke", "undeny":
		if g := groupName(arg(0)); g != arg(0) {
			c.Group = g
		} else {
			c.User = arg(0)
		}
		if strings.HasPrefix(arg(1), "doc:") {
			if err := setDoc(arg(1)); err != nil {
				return err
			}
		} else {
			c.Coll = arg(1)
		}
		if cmd == "revoke" || cmd == "undeny" {
			if err := there(db, &c); err != nil {
				return err
			}
		}
		if err := save(); err != nil || cmd != "deny" || c.Doc == "" {
			return err
		}
		return stillOpen(db, c.Doc)
	case "restrict", "unrestrict", "delete", "undelete":
		if err := setDoc(arg(0)); err != nil {
			return err
		}
		if err := save(); err != nil {
			return err
		}
		if err := who(db, c.Doc); err != nil || cmd != "restrict" && cmd != "delete" {
			return err
		}
		return stillOpen(db, c.Doc)
	case "isolate":
		if err := setDoc(arg(0)); err != nil {
			return err
		}
		return isolate(db, &c, arg(1), pos[2:], save)
	case "rejoin":
		if err := setDoc(arg(0)); err != nil {
			return err
		}
		c.Name = arg(1)
		var n int
		if err := db.QueryRow(`SELECT COUNT(*) FROM sections WHERE name=? AND doc=(SELECT id FROM docs WHERE handle=?)`, c.Name, c.Doc).Scan(&n); err != nil || n == 0 {
			return errors.Join(err, errors.New("this document has no isolated section with this name"))
		}
		if err := db.QueryRow(`SELECT COUNT(*) FROM imports WHERE step='purged' AND (collection,path)=(SELECT collection,doc_key FROM docs WHERE handle=?)`, c.Doc).Scan(&n); err != nil || n > 0 {
			return errors.Join(err, errErased)
		}
		return save()
	case "lock", "unlock":
		return save()
	case "purge":
		if err := setDoc(arg(0)); err != nil {
			return err
		}
		var del bool
		if err := db.QueryRow(`SELECT deleted FROM docs WHERE handle=?`, c.Doc).Scan(&del); err != nil {
			return err
		}
		if strings.HasPrefix(c.DocKey, "§") {
			return errors.New("a section cannot be erased by itself, because the file it was cut from still contains it: remove the part from the file, or delete and purge the whole document")
		}
		if !del {
			return errors.New("delete the document first; purge cannot be undone")
		}
		if err := errors.Join(save(), wipe(db, dir)); err != nil {
			return err
		}
		fmt.Println("The text and the stored copy of the file are erased here, and the file is not taken in again. The file in your own folder and older backups still contain it.")
		return nil
	case "word", "word-remove":
		a, b := normText(strings.ToLower(arg(0))), normText(strings.ToLower(arg(1)))
		q := `INSERT OR IGNORE INTO glossary VALUES(?,?)`
		if cmd == "word-remove" {
			q = `DELETE FROM glossary WHERE a=? AND b=?`
		}
		_, err := db.Exec(q, a, b)
		return err
	case "words":
		return show(db, `SELECT a,b FROM glossary ORDER BY a`)
	case "eval":
		return eval(arg(0), arg(1), arg(2), arg(3))
	case "cite-all": // first passage of every document, for tests
		return citeAll(db, dir, arg(0) == "all")
	case "cite":
		return cite(db, dir, strings.TrimPrefix(arg(0), "doc:"))
	case "who":
		return who(db, strings.TrimPrefix(arg(0), "doc:"))
	case "rights":
		return rights(db, arg(0))
	case "docs":
		return show(db, `SELECT d.handle,c.name,d.title,CASE WHEN d.deleted THEN 'deleted' WHEN EXISTS(SELECT 1 FROM sections x JOIN docs p ON p.id=x.doc WHERE x.child=d.id AND p.deleted) THEN 'deleted with its document' WHEN EXISTS(SELECT 1 FROM sections WHERE (doc=d.id OR doc IN(SELECT doc FROM sections WHERE child=d.id)) AND seq IS NULL) THEN 'hidden until its section is cut out' WHEN d.restricted THEN 'restricted' WHEN d.active_version IS NULL THEN 'no text' ELSE '' END FROM docs d JOIN collections c ON c.id=d.collection WHERE d.title LIKE '%'||?||'%' OR d.doc_key LIKE '%'||?||'%' OR d.handle=? ORDER BY c.name,d.title LIMIT 200`, arg(0), arg(0), arg(0))
	case "users":
		return show(db, `SELECT u.name,CASE WHEN u.disabled THEN 'off' WHEN u.token_expires IS NOT NULL THEN 'until '||`+local(`u.token_expires`)+` ELSE 'on' END,COALESCE((SELECT group_concat('@'||g.name,' ') FROM members m JOIN grps g ON g.id=m.grp WHERE m.usr=u.id),'') FROM users u ORDER BY u.name`)
	case "audit":
		ad, err := openDB(dir+"/audit.db", 1)
		if err != nil {
			return err
		}
		defer ad.Close()
		n := arg(0)
		if n == "" {
			n = "50"
		}
		return show(ad, `SELECT `+local(`at`)+`,usr,tool,outcome,substr(detail,1,300) FROM audit ORDER BY id DESC LIMIT CAST(? AS INTEGER)`, n)
	case "test":
		a, err := newApp(4)
		if err != nil {
			return err
		}
		asked, found, err := a.selfTest(context.Background(), 60)
		if err != nil {
			return err
		}
		fmt.Printf("%d of %d test questions brought their passage back\n", found, asked)
		if found*10 < asked*9 {
			return errors.New("fewer than 9 in 10: something is wrong with the index or the question model")
		}
		return nil
	case "problems":
		return show(db, `SELECT CASE WHEN gone THEN 'gone' ELSE step END,i.path,trim(`+inWords("i.err")+`||CASE WHEN d.restricted AND d.why<>'' THEN '; '||d.why||CASE WHEN `+direct+` THEN '. Somebody still has a right on this very document: who '||d.handle ELSE '' END ELSE '' END,'; '),COALESCE(d.handle,'') FROM imports i LEFT JOIN docs d ON d.collection=i.collection AND d.doc_key=i.path WHERE step IN('waiting','needs_review','failed') OR gone AND step<>'purged' OR step='active' AND err<>'' OR step<>'purged' AND d.restricted AND NOT d.deleted AND d.why<>'' ORDER BY 1,2 LIMIT 500`)
	case "retry":
		which := `step='failed'`
		if *whole {
			which = `step IN('failed','active','needs_review')`
		} else if arg(0) != "" {
			return errors.New("usage: retry [-all]")
		}
		r, err := db.Exec(`UPDATE imports SET step='found',attempts=0,err=NULL WHERE NOT gone AND sha IS NOT NULL AND ` + which)
		if err != nil {
			return err
		}
		n, _ := r.RowsAffected()
		fmt.Println(n, "file(s) will be read again")
		return nil
	case "approve":
		return approve(db, strings.TrimPrefix(arg(0), "doc:"))
	case "status":
		return status(db)
	case "check":
		return check(db, dir)
	case "backup":
		return backup(db, dir, arg(0))
	}
	return fmt.Errorf("unknown command %q\n\n%s", cmd, usage)
}

// groupName accepts @team and group:team. PowerShell swallows a word that begins with @.
func groupName(s string) string {
	return strings.TrimPrefix(strings.TrimPrefix(s, "@"), "group:")
}

// there makes sure that there is something to take back. A slip of the pen must not look like success.
func there(db *sql.DB, c *Change) error {
	st, who, tab := "u", c.User, "users"
	if c.Group != "" {
		st, who, tab = "g", c.Group, "grps"
	}
	ot, what, q := "c", c.Coll, "SELECT id FROM collections WHERE name=?5"
	if c.Doc != "" {
		ot, what, q = "d", c.Doc, "SELECT id FROM docs WHERE handle=?5"
	}
	var hit int
	var all sql.NullString
	if err := db.QueryRow(`SELECT COALESCE(SUM(?1 IN('*',op)),0),group_concat(CASE op WHEN '*' THEN 'everything' ELSE op END,', ') FROM grants WHERE stype=?2 AND sid=(SELECT id FROM `+tab+` WHERE name=?3) AND otype=?4 AND oid=(`+q+`) AND effect=?6`, c.Op, st, who, ot, what, c.Do == "revoke").Scan(&hit, &all); err != nil {
		return err
	}
	word := map[string]string{"revoke": "allowance", "undeny": "refusal"}[c.Do]
	switch {
	case hit > 0:
		return nil
	case all.String == "":
		return fmt.Errorf("nothing was changed: there is no %s of this kind. See: rights NAME", word)
	}
	return fmt.Errorf("nothing was changed: the %s is for %s. Take it back without -op, then give anew what should remain", word, all.String)
}

// inWords turns the short reasons of the reader into words that tell the owner what to do.
func inWords(col string) string {
	q := "CASE COALESCE(" + col + ",'')"
	for _, r := range [][2]string{
		{"empty", "the file is empty"},
		{"unsupported", "this kind of file cannot be read: save it as PDF, Word (docx), Excel (xlsx), csv or text"},
		{"type_mismatch", "the content does not fit the file name, perhaps a broken download"},
		{"encrypted", "protected with a password: save a copy without it"},
		{"corrupt", "the file is damaged"},
		{"too_large", "larger than 200 MB: split it"},
		{"too_large_expanded", "unpacks to far more than its size, which can be an attack: not opened"},
		{"too_many_pages", "more than 3,000 pages: split it"},
		{"too_many_rows", "more than 300,000 rows or paragraphs: split it"},
		{"unsafe_xml", "holds instructions that ordinary documents do not have, which can be an attack: not opened"},
		{"unsafe_archive", "holds file names that point outside, which can be an attack: not opened"},
		{"time_limit", "reading took too long"},
		{"memory_limit", "reading needed too much memory: split it"},
		{"legacy_font", "written with an old Bangla font (such as Bijoy), so the stored letters are not real Bangla: convert it to Unicode"},
		{"unclosed_quote", "a quotation mark in the table is never closed, so the rows behind it cannot be told apart: correct the file"},
		{"row_too_long", "a single row or value is longer than 60,000 letters: split it"},
		{"uneven_rows", "rows have different numbers of columns: check the table, then approve or correct the file"},
	} {
		q += " WHEN '" + r[0] + "' THEN '" + r[0] + ": " + r[1] + "'"
	}
	return q + " ELSE COALESCE(" + col + ",'') END"
}

// setClock takes over the time zone of the computer. The containers know only UTC, and a day of the owner is not a day in UTC.
func setClock() {
	if m, err := strconv.Atoi(os.Getenv("KG_OFFSET")); err == nil && m > -1000 && m < 1000 {
		time.Local = time.FixedZone("local", m*60)
	}
}

// local writes a moment (milliseconds) in the owner's time.
func local(col string) string {
	_, s := time.Now().Zone()
	return fmt.Sprintf("datetime(%s/1000,'unixepoch','%+d seconds')", col, s)
}

const clockFormat = "2006-01-02 15:04 (UTC-07:00)"

func show(db *sql.DB, q string, a ...any) error {
	rows, err := db.Query(q, a...)
	if err != nil {
		return err
	}
	defer rows.Close()
	cols, _ := rows.Columns()
	for rows.Next() {
		v, p := make([]sql.NullString, len(cols)), make([]any, len(cols))
		for i := range v {
			p[i] = &v[i]
		}
		if err := rows.Scan(p...); err != nil {
			return err
		}
		s := make([]string, len(v))
		for i := range v {
			s[i] = v[i].String
		}
		fmt.Println(strings.TrimRight(strings.Join(s, "\t"), "\t"))
	}
	return rows.Err()
}

func picture(db *sql.DB) (*Snap, error) {
	tx, err := db.Begin()
	if err != nil {
		return nil, err
	}
	defer tx.Rollback()
	n := &Snap{docs: map[int]*Doc{}}
	if err := n.loadRights(tx); err != nil {
		return nil, err
	}
	rows, err := tx.Query(`SELECT id,handle,title,collection,restricted FROM docs WHERE NOT deleted AND active_version IS NOT NULL AND NOT EXISTS(SELECT 1 FROM sections WHERE (doc=docs.id OR doc IN(SELECT doc FROM sections WHERE child=docs.id)) AND seq IS NULL) AND NOT EXISTS(SELECT 1 FROM sections x JOIN docs p ON p.id=x.doc WHERE x.child=docs.id AND p.deleted)`)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	for rows.Next() {
		d := &Doc{}
		if err := rows.Scan(&d.ID, &d.Handle, &d.Title, &d.Collection, &d.Restricted); err != nil {
			return nil, err
		}
		n.docs[d.ID] = d
	}
	return n, rows.Err()
}

var ops = []string{"search", "excerpt", "open", "download"}

// who uses the same function as the server, so it cannot disagree with it.
func who(db *sql.DB, handle string) error {
	n, err := picture(db)
	if err != nil {
		return err
	}
	var U []*User
	for _, u := range n.users {
		U = append(U, u)
	}
	slices.SortFunc(U, func(a, b *User) int { return strings.Compare(a.Name, b.Name) })
	any := false
	for _, u := range U {
		var can []string
		for _, op := range ops {
			sc, err := n.scope(u, op, time.Now().UnixMilli())
			if err != nil {
				return err
			}
			if sc.byH[handle] != nil {
				can = append(can, op)
			}
		}
		if can != nil {
			any = true
			fmt.Printf("%s\t%s\n", u.Name, strings.Join(can, " "))
		}
	}
	if !any {
		fmt.Println("nobody can see this document")
	}
	return nil
}
func rights(db *sql.DB, name string) error {
	n, err := picture(db)
	if err != nil {
		return err
	}
	for _, u := range n.users {
		if u.Name != name {
			continue
		}
		for _, op := range ops {
			sc, err := n.scope(u, op, time.Now().UnixMilli())
			if err != nil {
				return err
			}
			fmt.Printf("%s\t%d documents\n", op, len(sc.docs))
		}
		return show(db, `SELECT CASE effect WHEN 1 THEN 'allow' ELSE 'deny' END,CASE stype WHEN 'g' THEN '@'||(SELECT name FROM grps WHERE id=sid) ELSE 'directly' END,CASE otype WHEN 'c' THEN 'collection '||(SELECT name FROM collections WHERE id=grants.oid) ELSE 'document '||(SELECT title||' ('||handle||')' FROM docs WHERE id=grants.oid) END,op,COALESCE('until '||`+local(`expires`)+`,'') FROM grants WHERE stype='u' AND sid=? OR stype='g' AND sid IN(SELECT grp FROM members WHERE usr=?)`, u.ID, u.ID)
	}
	return errors.New("no active user has this name")
}

func status(db *sql.DB) error {
	q := `SELECT 'documents',COUNT(*) FROM docs WHERE active_version IS NOT NULL AND NOT deleted UNION ALL SELECT 'passages',COUNT(*) FROM chunks WHERE version IN(SELECT active_version FROM docs WHERE NOT deleted) UNION ALL SELECT 'documents without meaning search yet',COUNT(*) FROM docs WHERE active_version IS NOT NULL AND NOT deleted AND vec_ready IS NOT active_version UNION ALL SELECT 'files '||step,COUNT(*) FROM imports GROUP BY step UNION ALL SELECT 'users',COUNT(*) FROM users WHERE NOT disabled`
	if err := show(db, q); err != nil {
		return err
	}
	var fs syscall.Statfs_t
	if err := syscall.Statfs(env("KG_DATA", "/data"), &fs); err == nil {
		free := float64(fs.Bavail) * float64(fs.Bsize) / (1 << 30)
		fmt.Printf("free disk space\t%.0f GB\n", free)
		if free < 6 {
			fmt.Println("ATTENTION: the disk is almost full. New files wait until there is room.")
		}
	}
	return show(db, `SELECT 'files that are no longer in their folder',COUNT(*) FROM imports WHERE gone AND step<>'purged' HAVING COUNT(*)>0 UNION ALL
		SELECT CASE k WHEN 'repair_texts' THEN 'last self-check of originals and texts' ELSE 'last self-check of vectors' END,`+local(`json_extract(v,'$.at')`)+`||', repaired: '||json_extract(v,'$.repaired') FROM meta WHERE k LIKE 'repair_%' UNION ALL
		SELECT 'last test questions',`+local(`json_extract(v,'$.at')`)+`||', '||json_extract(v,'$.found')||' of '||json_extract(v,'$.asked')||' found' FROM meta WHERE k='self_test' UNION ALL
		SELECT 'ATTENTION: a folder could not be read',substr(k,8)||': '||json_extract(v,'$.problem') FROM meta WHERE k LIKE 'folder:%' AND json_extract(v,'$.problem')<>'' UNION ALL
		SELECT 'ATTENTION: LOCKED',locked||' (unlock to continue)' FROM state WHERE locked IS NOT NULL`)
}

// purge erases the text of a deleted document and of its isolated sections, with everything derived from it. The entry with its rights stays, so that it stays
// deleted, and so do its checksums, so that the same or nearly the same content does not come back under another name.
func purge(tx *sql.Tx, id int64) error {
	for _, q := range []string{
		`PRAGMA secure_delete=ON`,
		`CREATE TEMP TABLE bye AS SELECT id FROM docs WHERE id=?1 OR id IN(SELECT child FROM sections WHERE doc=?1) OR collection=(SELECT collection FROM docs WHERE id=?1) AND doc_key LIKE '§'||(SELECT handle FROM docs WHERE id=?1)||'/%'`,
		`CREATE TEMP TABLE byv AS SELECT id,sha FROM versions WHERE doc IN(SELECT id FROM bye)`,
		`CREATE TEMP TABLE byt AS SELECT DISTINCT th FROM chunks WHERE version IN(SELECT id FROM byv)`,
		`DELETE FROM chunks WHERE version IN(SELECT id FROM byv)`,
		`DELETE FROM vecs WHERE th IN(SELECT th FROM byt) AND NOT EXISTS(SELECT 1 FROM chunks c WHERE c.th=vecs.th)`,
		`DELETE FROM spans WHERE version IN(SELECT id FROM byv)`, `DELETE FROM tabs WHERE version IN(SELECT id FROM byv)`,
		`DELETE FROM cells WHERE version IN(SELECT id FROM byv)`, `DELETE FROM pics WHERE version IN(SELECT id FROM byv)`,
		`DELETE FROM sums WHERE version IN(SELECT id FROM byv)`, `DELETE FROM approved WHERE doc IN(SELECT id FROM bye)`,
		`DELETE FROM ft WHERE doc IN(SELECT id FROM bye)`, `DELETE FROM links WHERE a IN(SELECT id FROM bye) OR b IN(SELECT id FROM bye)`,
		`UPDATE versions SET state='purged',meta=NULL WHERE doc IN(SELECT id FROM bye)`, `UPDATE docs SET active_version=NULL,vec_ready=NULL,deleted=1 WHERE id IN(SELECT id FROM bye)`,
		`INSERT OR IGNORE INTO erase(sha) SELECT sha FROM byv UNION SELECT sha FROM known WHERE doc=?1 UNION SELECT sha FROM imports WHERE sha IS NOT NULL AND (collection,path) IN(SELECT collection,doc_key FROM docs WHERE id=?1)`, // the importer removes the stored originals
		// in a restored system that is older than the file, the entry is made now, so that the file is not read when it is found
		`INSERT INTO imports(collection,path,root,step,gone) SELECT collection,doc_key,'','purged',1 FROM docs WHERE id=?1 ON CONFLICT DO UPDATE SET step='purged',err=NULL`,
		`INSERT OR REPLACE INTO meta(k,v) VALUES('wipe','1')`, // removed when the copies beside the database are gone too
		`DROP TABLE bye`, `DROP TABLE byv`, `DROP TABLE byt`} {
		a := []any{id}
		if !strings.Contains(q, "?1") {
			a = nil
		}
		if _, err := tx.Exec(q, a...); err != nil {
			return err
		}
	}
	return nil
}

// wipe removes the copies of erased text that lie beside the current data. The service makes the blocks of the index again when it needs them.
func wipe(db *sql.DB, dir string) error {
	if _, err := db.Exec(`PRAGMA wal_checkpoint(TRUNCATE)`); err != nil {
		return err
	}
	kept, _ := filepath.Glob(dir + "/index/*.idx")
	old, _ := filepath.Glob(dir + "/before-restore-*")
	for _, f := range append(kept, old...) {
		if err := os.Remove(f); err != nil && !os.IsNotExist(err) {
			return err
		}
	}
	_, err := db.Exec(`DELETE FROM meta WHERE k='wipe'`)
	return err
}

// cite lists the passages of a document with their evidence ids, for the owner of this computer.
func cite(db *sql.DB, dir, h string) error {
	key, err := secret(dir + "/evidence.key")
	if err != nil {
		return err
	}
	a := &App{block: newBlock(key)}
	rows, err := db.Query(`SELECT c.version,c.first_span,c.last_span,c.search_text FROM chunks c JOIN versions v ON v.id=c.version JOIN docs d ON d.id=v.doc WHERE d.handle=? ORDER BY v.n,c.i`, h)
	if err != nil {
		return err
	}
	defer rows.Close()
	for rows.Next() {
		var v int64
		var f, l int
		var t string
		if err := rows.Scan(&v, &f, &l, &t); err != nil {
			return err
		}
		fmt.Printf("%s\t%s\n", a.evID(v, f, l), cut(strings.ReplaceAll(t, "\n", " "), 200))
	}
	return rows.Err()
}

func citeAll(db *sql.DB, dir string, all bool) error {
	key, err := secret(dir + "/evidence.key")
	if err != nil {
		return err
	}
	a := &App{block: newBlock(key)}
	rows, err := db.Query(`SELECT version,first_span,last_span FROM chunks WHERE i=0 OR ?`, all)
	if err != nil {
		return err
	}
	defer rows.Close()
	for rows.Next() {
		var v int64
		var f, l int
		if err := rows.Scan(&v, &f, &l); err != nil {
			return err
		}
		if all {
			fmt.Printf("%d\t%d\t%d\t%s\n", v, f, l, a.evID(v, f, l))
		} else {
			fmt.Printf("%d\t%s\n", v, a.evID(v, f, l))
		}
	}
	return rows.Err()
}

func integrity(db *sql.DB) error {
	var s string
	if err := db.QueryRow(`PRAGMA integrity_check(1)`).Scan(&s); err != nil {
		return err
	}
	if s != "ok" {
		return errors.New("database damaged: " + s)
	}
	return nil
}

func check(db *sql.DB, dir string) error {
	if err := integrity(db); err != nil {
		return err
	}
	j, err := openJournal(dir + "/rights.log")
	if err != nil {
		return err
	}
	defer j.close()
	var have int64
	if err := db.QueryRow(`SELECT COALESCE((SELECT v FROM meta WHERE k='journal'),0)`).Scan(&have); err != nil {
		return err
	}
	var saved int64 // a backup of this moment contains the effect of everything up to here
	if err := db.QueryRow(`SELECT COALESCE((SELECT v FROM meta WHERE k='backup'),0)`).Scan(&saved); err != nil {
		return err
	}
	j.max = max(j.max, have)
	if lost := j.gaps(saved); len(lost) > 0 {
		return fmt.Errorf("the record of rights cannot be read any more for %d change(s), number %s. They are in force: the database has them. Make a new backup now. If you ever go back to an older one, the system stays locked until you have looked at the rights", len(lost), some(lost))
	}
	fmt.Println("database ok, rights journal ok")
	return nil
}

func copyFile(from, to string) error {
	a, err := os.Open(from)
	if err != nil {
		return err
	}
	defer a.Close()
	b, err := os.OpenFile(to, os.O_WRONLY|os.O_CREATE|os.O_TRUNC, 0o600)
	if err != nil {
		return err
	}
	_, e1 := io.Copy(b, a)
	return errors.Join(e1, b.Sync(), b.Close())
}
func sum(path string) (string, error) {
	f, err := os.Open(path)
	if err != nil {
		return "", err
	}
	defer f.Close()
	h := sha256.New()
	_, err = io.Copy(h, f)
	return hex.EncodeToString(h.Sum(nil)), err
}

var copied = []string{"rights.log", "evidence.key"}

func backup(db *sql.DB, dir, to string) error {
	tmp := to + ".part"
	if _, err := os.Stat(to); err == nil {
		return errors.New("this folder exists already; choose a new name")
	}
	if err := os.RemoveAll(tmp); err != nil {
		return err
	}
	if err := os.MkdirAll(tmp, 0o700); err != nil {
		return err
	}
	if _, err := db.Exec(`VACUUM INTO ?`, tmp+"/kg.db"); err != nil {
		return err
	}
	for _, f := range copied {
		if err := copyFile(dir+"/"+f, tmp+"/"+f); err != nil && !errors.Is(err, os.ErrNotExist) {
			return err
		}
	}
	x, err := openDB(tmp+"/kg.db", 1)
	if err != nil {
		return err
	}
	const mark = `INSERT OR REPLACE INTO meta SELECT 'backup',v FROM meta WHERE k='journal'`
	_, err = x.Exec(mark)
	if err = errors.Join(err, integrity(x), x.Close()); err != nil {
		return err
	}
	list := map[string]string{}
	m, _ := filepath.Glob(tmp + "/*")
	for _, f := range m {
		if n := filepath.Base(f); !strings.HasSuffix(n, "-wal") && !strings.HasSuffix(n, "-shm") {
			if list[n], err = sum(f); err != nil {
				return err
			}
		} else {
			os.Remove(f)
		}
	}
	b, _ := json.MarshalIndent(map[string]any{"made": time.Now().UTC().Format(time.RFC3339), "sha256": list}, "", " ")
	if err := os.WriteFile(tmp+"/manifest.json", b, 0o600); err != nil {
		return err
	}
	if err := os.Rename(tmp, to); err != nil { // a folder with its final name is always complete
		return err
	}
	if _, err := db.Exec(mark); err != nil {
		return err
	}
	fmt.Println("backup complete:", to)
	return nil
}

func restore(dir, from string) error {
	b, err := os.ReadFile(from + "/manifest.json")
	if err != nil {
		return fmt.Errorf("not a complete backup: %w", err)
	}
	var m struct {
		Sum map[string]string `json:"sha256"`
	}
	if json.Unmarshal(b, &m) != nil || m.Sum["kg.db"] == "" {
		return errors.New("not a complete backup")
	}
	for f, s := range m.Sum {
		if h, err := sum(from + "/" + filepath.Base(f)); err != nil || h != s {
			return fmt.Errorf("the backup is damaged: %s", f)
		}
	}
	// Everything is prepared beside the running data. Only when it is complete and in order does it take the place of the old.
	fresh := dir + "/kg.db.new"
	for _, x := range []string{"", "-wal", "-shm"} {
		if err := os.Remove(fresh + x); err != nil && !errors.Is(err, os.ErrNotExist) {
			return err
		}
	}
	defer os.Remove(fresh)
	if err := copyFile(from+"/kg.db", fresh); err != nil {
		return err
	}
	here, err := openJournal(dir + "/rights.log")
	if err != nil {
		return err
	}
	defer here.close()
	j := here // the longer record of the same system wins: it knows what was taken away after the backup
	if m.Sum["rights.log"] != "" {
		t := dir + "/rights.log.copy" // the backup itself is never opened for writing
		if err := copyFile(from+"/rights.log", t); err != nil {
			return err
		}
		defer os.Remove(t)
		b, err := openJournal(t)
		if err != nil {
			return err
		}
		defer b.close()
		if !here.same(b) {
			fmt.Println("The backup comes from another installation. Its rights are taken as they were there; the changes made here are not mixed into them.")
			j = b
		} else if err := here.join(b); err != nil {
			return err
		}
	}
	db, err := openDB(fresh, 2)
	if err != nil {
		return err
	}
	defer db.Close()
	if _, err := ensureSchema(db); err != nil {
		return err
	}
	k, err := catchUp(db, j)
	if err != nil {
		return err
	}
	if j == here {
		if n, err := carry(dir+"/kg.db", db); err != nil {
			fmt.Println("The database that is replaced could not be read, so documents that the system itself had restricted since the backup are found again only when they are read:", err)
		} else if n > 0 {
			fmt.Printf("%d more document(s) stay restricted as they were\n", n)
		}
	}
	if _, err := db.Exec(`PRAGMA wal_checkpoint(TRUNCATE)`); err != nil {
		return err
	}
	if err := db.Close(); err != nil {
		return err
	}
	if kept, _ := filepath.Glob(dir + "/index/*.idx"); j.purge { // the blocks may hold words of a document that has been erased again
		for _, f := range kept {
			os.Remove(f)
		}
	}
	stamp := time.Now().UTC().Format("20060102-150405.000")
	aside := func(f string) error { // the old data is kept beside the new
		err := os.Rename(dir+"/"+f, dir+"/before-restore-"+stamp+"-"+f)
		if errors.Is(err, os.ErrNotExist) {
			return nil
		}
		return err
	}
	for _, f := range []string{"kg.db-wal", "kg.db-shm"} {
		if err := aside(f); err != nil {
			return err
		}
	}
	// a second name for the old file, then one single step: at no moment is there no database
	if err := os.Link(dir+"/kg.db", dir+"/before-restore-"+stamp+"-kg.db"); err != nil && !errors.Is(err, os.ErrNotExist) {
		return err
	}
	if err := os.Rename(fresh, dir+"/kg.db"); err != nil {
		return err
	}
	if j != here {
		if err := errors.Join(aside("rights.log"), os.Rename(dir+"/rights.log.copy", dir+"/rights.log")); err != nil {
			return err
		}
	}
	if m.Sum["evidence.key"] != "" {
		if err := errors.Join(copyFile(from+"/evidence.key", dir+"/evidence.key.new"), os.Rename(dir+"/evidence.key.new", dir+"/evidence.key")); err != nil {
			return err
		}
	}
	fmt.Printf("restored; %d later change(s) of rights were applied again\n", k)
	return nil
}

// same reports whether two records belong to the same system: what stands in both is then equal.
func (j *Journal) same(o *Journal) bool {
	at := map[int64]string{}
	for _, l := range j.lines {
		at[l.N] = l.At
	}
	for _, l := range o.lines {
		if t, ok := at[l.N]; ok && t != l.At {
			return false
		}
	}
	return true
}

// join takes over what only the other record of the same system knows, for example because this one was damaged or is older.
func (j *Journal) join(o *Journal) error {
	have, more := map[int64]bool{}, j.max < o.max
	for _, l := range j.lines {
		have[l.N] = true
	}
	for _, l := range o.lines {
		if !have[l.N] {
			j.lines, more = append(j.lines, l), true
		}
	}
	for n := range o.done {
		if !j.done[n] {
			j.done[n], more = true, true
		}
	}
	j.max = max(j.max, o.max)
	if !more {
		return nil
	}
	return j.rewrite()
}

// carry closes in the restored database what the replaced one had closed by itself, such as copies of restricted files, and hands over the content of every closed document.
func carry(old string, db *sql.DB) (n int64, err error) {
	if _, err := os.Stat(old); err != nil {
		return 0, nil
	}
	x, err := openDB(old, 1)
	if err != nil {
		return 0, err
	}
	defer x.Close()
	if _, err := ensureSchema(x); err != nil {
		return 0, err
	}
	rows, err := x.Query(`SELECT d.handle,d.restricted,v.sha,d.why FROM docs d JOIN (SELECT doc,sha FROM versions UNION SELECT doc,sha FROM known) v ON v.doc=d.id WHERE d.restricted OR d.deleted OR EXISTS(SELECT 1 FROM sections WHERE doc=d.id) OR EXISTS(SELECT 1 FROM grants WHERE otype='d' AND oid=d.id AND effect=0)`)
	if err != nil {
		return 0, err
	}
	defer rows.Close()
	tx, err := db.Begin()
	if err != nil {
		return 0, err
	}
	defer tx.Rollback()
	for rows.Next() {
		var h, sha string
		var res bool
		var why sql.NullString
		if err := rows.Scan(&h, &res, &sha, &why); err != nil {
			return 0, err
		}
		if _, err := tx.Exec(`INSERT OR IGNORE INTO known(sha,doc) SELECT ?,id FROM docs WHERE handle=?`, sha, h); err != nil {
			return 0, err
		}
		if res {
			r, err := tx.Exec(`UPDATE docs SET restricted=1,why=? WHERE handle=? AND NOT restricted`, why, h)
			if err != nil {
				return 0, err
			}
			k, _ := r.RowsAffected()
			n += k
		}
	}
	if err := errors.Join(rows.Err(), rows.Close()); err != nil {
		return 0, err
	}
	return n, tx.Commit()
}

// bringUp makes sure the database knows every change of rights before anybody is served.
func bringUp(db *sql.DB, dir string) (int, error) {
	if _, err := ensureSchema(db); err != nil {
		return 0, err
	}
	j, err := openJournal(dir + "/rights.log")
	if err != nil {
		return 0, err
	}
	defer j.close()
	k, err := catchUp(db, j)
	if left := 0; err == nil {
		if err = db.QueryRow(`SELECT COUNT(*) FROM meta WHERE k='wipe'`).Scan(&left); err == nil && left > 0 { // the last erasing was interrupted
			err = wipe(db, dir)
		}
	}
	return k, err
}

// what the importer writes when it cannot place a section with certainty
const lostSection = `the isolated section "`

// approve makes the newest reading of a document current although the importer held it back.
func approve(db *sql.DB, h string) error {
	tx, err := db.Begin()
	if err != nil {
		return err
	}
	defer tx.Rollback()
	var doc, ver int64
	var state string
	if err := tx.QueryRow(`SELECT d.id,v.id,v.state FROM docs d JOIN versions v ON v.doc=d.id WHERE d.handle=? ORDER BY v.n DESC LIMIT 1`, h).Scan(&doc, &ver, &state); err != nil {
		return errors.New("no document has this handle")
	}
	var why sql.NullString
	if err := tx.QueryRow(`SELECT i.err FROM docs d LEFT JOIN imports i ON i.collection=d.collection AND i.path=d.doc_key WHERE d.id=?`, doc).Scan(&why); err != nil {
		return err
	}
	if strings.Contains(why.String, lostSection) {
		return errors.New(why.String)
	}
	if state != "needs_review" {
		return fmt.Errorf("the newest reading of this document is %q; only one that needs review can be approved", state)
	}
	var n int
	if err := tx.QueryRow(`SELECT COUNT(*) FROM chunks WHERE version=?`, ver).Scan(&n); err != nil {
		return err
	}
	if n == 0 {
		return errors.New("no text was found in this file, so there is nothing to approve")
	}
	// The importer makes it current: the same way, and with the same checks, as every other document.
	for _, q := range []string{
		`INSERT OR IGNORE INTO approved(doc,sha) SELECT doc,sha FROM versions WHERE id=?1`,
		`UPDATE imports SET step='found',attempts=0,prio=-1,err=NULL WHERE (collection,path)=(SELECT collection,doc_key FROM docs WHERE id=(SELECT doc FROM versions WHERE id=?1)) AND sha=(SELECT sha FROM versions WHERE id=?1)`} {
		if _, err := tx.Exec(q, ver); err != nil {
			return err
		}
	}
	if err := tx.Commit(); err != nil {
		return err
	}
	fmt.Println("Accepted. It can be found as soon as it has been read again.")
	return nil
}

// stillOpen names other documents with the same or nearly the same content that people can still see.
func stillOpen(db *sql.DB, h string) error {
	rows, err := db.Query(`SELECT DISTINCT d.handle,d.title FROM docs d,docs me WHERE me.handle=?1 AND NOT d.deleted AND NOT d.restricted AND d.id<>me.id AND d.active_version IS NOT NULL AND (`+alike+`) ORDER BY 2 LIMIT 100`, h)
	if err != nil {
		return err
	}
	defer rows.Close()
	for i := 0; rows.Next(); i++ {
		var h, t string
		if err := rows.Scan(&h, &t); err != nil {
			return err
		}
		if i == 0 {
			fmt.Println("\nThese documents have the same or nearly the same content and are still open. Close them too, if that is what you want:")
		}
		fmt.Printf("  %s  %s\n", h, t)
	}
	if err := errors.Join(rows.Err(), rows.Close()); err != nil {
		return err
	}
	if rows, err = db.Query(`SELECT DISTINCT d.handle,d.title FROM docs d,docs me WHERE me.handle=?1 AND NOT d.deleted AND d.restricted AND d.id<>me.id AND d.active_version IS NOT NULL AND `+direct+` AND (`+alike+`) ORDER BY 2 LIMIT 100`, h); err != nil {
		return err
	}
	defer rows.Close()
	for i := 0; rows.Next(); i++ {
		var h, t string
		if err := rows.Scan(&h, &t); err != nil {
			return err
		}
		if i == 0 {
			fmt.Println("\nThese documents have the same or nearly the same content. They are restricted, but somebody has a right on the very document (see: who HANDLE). Take it back too, if that is what you want:")
		}
		fmt.Printf("  %s  %s\n", h, t)
	}
	return rows.Err()
}

// direct: somebody was allowed to read this very document. alike: it repeats another one.
const direct = `EXISTS(SELECT 1 FROM grants g WHERE g.otype='d' AND g.oid=d.id AND g.effect=1 AND (g.expires IS NULL OR g.expires>unixepoch('subsec')*1000))`
const alike = `d.id IN(SELECT b FROM links WHERE a=me.id AND type IN('duplicate','changed_copy','near_duplicate','version_of','translation_of') UNION SELECT a FROM links WHERE b=me.id AND type IN('duplicate','changed_copy','near_duplicate','version_of','translation_of')) OR d.id IN(SELECT doc FROM versions WHERE state IN('active','superseded') AND sha IN(SELECT sha FROM versions WHERE doc=me.id))`

// isolate prepares a section with rights of its own: it shows what will be cut out and names other documents with the same content.
func isolate(db *sql.DB, c *Change, name string, how []string, save func() error) error {
	if c.Name = strings.TrimSpace(name); c.Name == "" || strings.ContainsAny(c.Name, "/\n") {
		return errors.New("the section needs a name without a slash")
	}
	if strings.HasPrefix(c.DocKey, "§") {
		return errors.New("this document is itself an isolated section")
	}
	var id, ver int64
	var step, why, sha sql.NullString
	var there bool
	if err := db.QueryRow(`SELECT d.id,COALESCE((SELECT id FROM versions WHERE doc=d.id AND state<>'writing' ORDER BY n DESC LIMIT 1),0),i.step,i.err,EXISTS(SELECT 1 FROM sections WHERE doc=d.id AND name=?2),COALESCE((SELECT sha FROM versions WHERE doc=d.id AND state<>'writing' ORDER BY n DESC LIMIT 1),i.sha) FROM docs d LEFT JOIN imports i ON i.collection=d.collection AND i.path=d.doc_key WHERE d.handle=?1`, c.Doc, c.Name).Scan(&id, &ver, &step, &why, &there, &sha); err != nil {
		return err
	}
	if step.String == "purged" {
		return errErased
	}
	if there && !strings.Contains(why.String, lostSection+c.Name+`"`) { // the old part would become open again, and its readers would see the new one
		return errors.New("a section with this name exists already in this document. Take another name, or put the old one back first: rejoin")
	}
	// A page number or a sentence has a meaning only in the very file that the owner has seen. If another version is read next, the document stays hidden until the owner has said it again.
	spec := map[string]any{"sha": sha.String}
	if len(how) < 2 {
		return errors.New("say where the section is: pages 5-7, sheet \"NAME\", or from TEXT to TEXT")
	}
	switch how[0] {
	case "pages", "page", "slides", "slide", "sheets", "sheet":
		U, err := units(db, id, ver)
		if err != nil {
			return err
		}
		a, b, err := span(U, strings.HasPrefix(how[0], "sheet"), how[1])
		if err != nil {
			return err
		}
		spec["units"] = []int{a, b}
		if ver != 0 {
			if err := within(db, id, ver, a, b, U); err != nil {
				return err
			}
		}
	case "from":
		if len(how) != 4 || how[2] != "to" || strings.TrimSpace(how[1]) == "" || strings.TrimSpace(how[3]) == "" {
			return errors.New(`write from "first words" to "last words"`)
		}
		var err error
		if spec["from"], spec["to"], err = between(db, ver, how[1], how[3]); err != nil {
			return err
		}
	default:
		return errors.New("say where the section is: pages 5-7, sheet \"NAME\", or from TEXT to TEXT")
	}
	b, _ := json.Marshal(spec)
	c.Spec = string(b)
	r := make([]byte, 16)
	if _, err := rand.Read(r); err != nil {
		return err
	}
	c.Child = b32.EncodeToString(r)
	if err := save(); err != nil {
		return err
	}
	var h string
	if err := db.QueryRow(`SELECT handle FROM docs WHERE id=(SELECT child FROM sections WHERE doc=? AND name=?)`, id, c.Name).Scan(&h); err != nil {
		return err
	}
	fmt.Printf("The whole document is hidden from now on, and comes back without the section as soon as it has been read again.\nThe section is the document %s\nAllow somebody to read it with: allow NAME doc:%s\n", h, h)
	fmt.Println("Exact copies of the file are restricted as well. Other documents that repeat a whole paragraph of the section follow after the reading; see: problems")
	return stillOpen(db, c.Doc)
}

var errErased = errors.New("this document has been erased; nothing of it is left to work with")

// sheet is a page, slide or sheet as it was read.
type sheet struct {
	N      int                          `json:"n"`
	Kind   string                       `json:"kind"`
	Label  string                       `json:"label"`
	Hidden bool                         `json:"hidden"`
	Cells  map[string][]json.RawMessage `json:"cells"` // of a sheet: value, formula, format
}

func units(db *sql.DB, doc, ver int64) ([]sheet, error) {
	var out []sheet
	rows, err := db.Query(`SELECT meta FROM versions WHERE meta IS NOT NULL AND (id=? OR id IN(SELECT active_version FROM docs WHERE id IN(SELECT child FROM sections WHERE doc=?)))`, ver, doc)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	for rows.Next() {
		var b []byte
		if err := rows.Scan(&b); err != nil {
			return nil, err
		}
		var m struct {
			Units []sheet `json:"units"`
		}
		if json.Unmarshal(b, &m) != nil {
			continue
		}
		for _, u := range m.Units {
			if !slices.ContainsFunc(out, func(x sheet) bool { return x.N == u.N }) {
				out = append(out, u)
			}
		}
	}
	slices.SortFunc(out, func(a, b sheet) int { return a.N - b.N })
	return out, rows.Err()
}

var fromTo = regexp.MustCompile(`^(\d{1,6})(?:-(\d{1,6}))?$`)

// span understands 5, 5-7 and the name of a sheet.
func span(U []sheet, named bool, s string) (a, b int, err error) {
	at := -1
	if named {
		at = slices.IndexFunc(U, func(u sheet) bool { return strings.EqualFold(u.Label, strings.TrimSpace(s)) })
	}
	m := fromTo.FindStringSubmatch(strings.TrimSpace(s))
	if m != nil {
		a, _ = strconv.Atoi(m[1])
		if b, _ = strconv.Atoi(m[2]); m[2] == "" {
			b = a
		}
	}
	if at >= 0 {
		n := U[at].N
		if m != nil && (a != n || b != n) && slices.ContainsFunc(U, func(u sheet) bool { return u.N == a }) {
			return 0, 0, fmt.Errorf("%q is the name of sheet number %d, but there is also a sheet number %s. Rename the sheet, or isolate it with from TEXT to TEXT", s, n, s)
		}
		return n, n, nil
	}
	if m == nil && named {
		var names []string
		for _, u := range U {
			names = append(names, fmt.Sprintf("%d %q", u.N, u.Label))
		}
		return 0, 0, errors.New("no sheet has this name. The sheets are: " + strings.Join(names, ", "))
	}
	if a < 1 || b < a {
		return 0, 0, errors.New("write pages 5 or pages 5-7")
	}
	return a, b, nil
}

// within shows which pages, slides or sheets will be cut out. Sheets are counted with the hidden ones, so the owner has to see the name.
func within(db *sql.DB, doc, ver int64, a, b int, U []sheet) error {
	const from = ` FROM spans WHERE (version=?1 OR version IN(SELECT active_version FROM docs WHERE id IN(SELECT child FROM sections WHERE doc=?2))) AND unit BETWEEN ?3 AND ?4`
	var n int
	if err := db.QueryRow(`SELECT COUNT(*)`+from, ver, doc, a, b).Scan(&n); err != nil {
		return err
	}
	if n == 0 {
		return errors.New("there is no text on these pages")
	}
	fmt.Printf("%d piece(s) of text will be isolated:\n", n)
	var names []string
	for _, u := range U {
		if u.N < a || u.N > b {
			continue
		}
		var first, last sql.NullString
		if err := db.QueryRow(`SELECT (SELECT txt`+from+` ORDER BY version=?1 DESC,i LIMIT 1),(SELECT txt`+from+` ORDER BY version=?1,i DESC LIMIT 1)`, ver, doc, u.N, u.N).Scan(&first, &last); err != nil {
			return err
		}
		if u.Kind == "sheet" {
			names = append(names, u.Label)
		} else if u.N > a+4 && u.N < b { // of many pages, the first and last ones are enough
			continue
		}
		hid := ""
		if u.Hidden {
			hid = " (hidden)"
		}
		name := ""
		if u.Label != strconv.Itoa(u.N) {
			name = fmt.Sprintf(" %q", u.Label)
		}
		fmt.Printf("  %s %d%s%s: %s ... %s\n", u.Kind, u.N, name, hid, cut(first.String, 60), cut(last.String, 60))
	}
	// Other sheets may show values of this one. The cells of a table belong to the open part, so the owner has to decide.
	var uses []string
	blind := false
	for _, u := range U {
		if u.N >= a && u.N <= b {
			continue
		}
		blind = blind || u.Kind == "sheet" && u.Cells == nil
		for at, c := range u.Cells {
			var f string
			if len(c) < 2 || json.Unmarshal(c[1], &f) != nil {
				continue
			}
			if slices.ContainsFunc(names, func(s string) bool { return refersTo(f, s) }) {
				uses = append(uses, fmt.Sprintf("%s!%s", u.Label, at))
			}
		}
	}
	if slices.Sort(uses); len(uses) > 0 {
		fmt.Printf("ATTENTION: %d cell(s) on other sheets take values from there and stay open, for example %s. Isolate those sheets too, or change the file.\n", len(uses), strings.Join(uses[:min(len(uses), 5)], ", "))
	}
	if blind {
		fmt.Println("ATTENTION: a part of this workbook is isolated already, so its formulas could not be looked at again. Check yourself whether other sheets take values from there.")
	}
	return nil
}

// refersTo: does a formula mention this sheet? Pay!B2, 'Pay 2026'!B2, Sum(Jan:Pay!B2)
func refersTo(formula, sheet string) bool {
	f, s := strings.ToLower(formula), strings.ToLower(sheet)
	if strings.Contains(f, "'"+strings.ReplaceAll(s, "'", "''")+"'!") {
		return true
	}
	for i := 0; ; {
		k := strings.Index(f[i:], s+"!")
		if k < 0 {
			return false
		}
		if i += k; i == 0 || !unicode.IsLetter(rune(f[i-1])) && !unicode.IsDigit(rune(f[i-1])) && f[i-1] != '_' && f[i-1] != '.' && f[i-1] < 128 {
			return true
		}
		i++
	}
}

// between shows what lies between two texts, and refuses if either occurs more than once: the wrong half of a document would stay open.
// It returns checksums of the two whole paragraphs, so that no words of the part are written down anywhere else.
func between(db *sql.DB, ver int64, from, to string) (one, two string, err error) {
	rows, err := db.Query(`SELECT txt,COALESCE(json_extract(loc,'$.chars[0]'),0) FROM spans WHERE version=? ORDER BY i`, ver)
	if err != nil {
		return "", "", err
	}
	defer rows.Close()
	fold := func(s string) string { return normText(strings.ToLower(s)) }
	from, to = fold(from), fold(to)
	var a, b, all []string
	first, last := -1, -1
	for rows.Next() {
		var at int
		var t string
		if err := rows.Scan(&t, &at); err != nil {
			return "", "", err
		}
		if at > 0 && len(all) > 0 { // a long paragraph is stored in several pieces
			all[len(all)-1] += t
		} else {
			all = append(all, t)
		}
	}
	if err := rows.Err(); err != nil {
		return "", "", err
	}
	if len(all) == 0 {
		return "", "", errors.New("this document has not been read yet. Restrict it now, and isolate the part when it has been read")
	}
	for i, t := range all {
		f := fold(t)
		if strings.Contains(f, from) {
			if a = append(a, t); first < 0 {
				first = i
			}
		}
		if first >= 0 && strings.Contains(f, to) {
			b, last = append(b, t), i
		}
	}
	for _, x := range []struct {
		what string
		at   []string
	}{{"first", a}, {"second", b}} {
		if len(x.at) == 0 {
			return "", "", fmt.Errorf("the %s text does not occur in the document where it should", x.what)
		}
		if len(x.at) > 1 {
			return "", "", fmt.Errorf("the %s text occurs %d times, for example in %q and %q: write more of it, so that it fits only one place", x.what, len(x.at), cut(x.at[0], 80), cut(x.at[1], 80))
		}
	}
	fmt.Printf("%d piece(s) of text will be isolated,\n  from: %s\n  to:   %s\n", last-first+1, cut(all[first], 120), cut(all[last], 120))
	sum := func(s string) string { h := sha256.Sum256([]byte(normText(s))); return hex.EncodeToString(h[:16]) }
	return sum(all[first]), sum(all[last]), nil
}
