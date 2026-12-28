package main

import (
	"cmp"
	"context"
	"crypto/sha256"
	"database/sql"
	"encoding/json"
	"errors"
	"fmt"
	"maps"
	"math/big"
	"regexp"
	"slices"
	"strconv"
	"strings"
)

type Filter struct {
	Column string `json:"column"`
	Op     string `json:"op" jsonschema:"eq, ne, gt, ge, lt, le or contains"`
	Value  string `json:"value"`
}
type TableIn struct {
	Document  string   `json:"document"`
	Table     int      `json:"table,omitempty" jsonschema:"number of the table in the document, starting at 0"`
	Op        string   `json:"op" jsonschema:"describe, sum, avg, min, max or count"`
	Column    string   `json:"column,omitempty"`
	Filters   []Filter `json:"filters,omitempty"`
	GroupBy   string   `json:"group_by,omitempty" jsonschema:"another column: one result for each of its values, largest first, for questions such as which site had the most"`
	All       bool     `json:"all_files_with_same_columns,omitempty" jsonschema:"calculate over every table you may read that has exactly the same columns as this one: one call instead of one for each file"`
	FilesFrom int      `json:"files_from,omitempty" jsonschema:"names the used files from this position on; without it the first 10"`
}
type TableOut struct {
	Table    string        `json:"table"`
	Columns  []string      `json:"columns"`
	Value    string        `json:"value,omitempty"`
	RowsUsed int           `json:"rows_used"`
	Skipped  int           `json:"rows_without_a_value"`
	Groups   []Group       `json:"groups,omitempty"`
	Files    []DocRef      `json:"files_used"`
	Total    int           `json:"tables_used"`
	Calc     string        `json:"id_for_check_answer,omitempty" jsonschema:"only for check_answer: put it among its evidence_ids, and it proves the values of this calculation. It is no citation: in an answer cite evidence_ids"`
	Evidence []string      `json:"evidence_ids,omitempty"`
	Note     string        `json:"note,omitempty"`
	used     []string      // every document that was counted
	looked   map[int]int64 // every document the answer depends on, with its version
	of       string        // the document that was asked for
	named    []string      // documents that are only named in the note
	sig      string        // what the columns are, if the calculation went over all files that have them
}
type Group struct {
	Name     string `json:"name"`
	Value    string `json:"value"`
	Rows     int    `json:"rows"`
	Evidence string `json:"evidence_id"`
	v        *big.Rat
}
type badInput string

func (b badInput) Error() string { return string(b) }

func num(s string) *big.Rat {
	if len(s) > 400 { // no exponents or endless digits from a file may cost time here
		return nil
	}
	if strings.ContainsAny(s, "eE/") {
		return nil
	}
	r, ok := new(big.Rat).SetString(s)
	if !ok {
		return nil
	}
	return r
}

// asked reads a number the way a person writes it, by the same rule as the importer: 10,000, 12,34,500.5 and ১০,০০০ are numbers, 12,50 is not.
func asked(s string) *big.Rat {
	s = strings.TrimSpace(strings.Map(func(r rune) rune {
		if r >= '০' && r <= '৯' {
			return '0' + r - '০'
		}
		if r == '−' { // the true minus sign
			return '-'
		}
		return r
	}, s))
	sign := ""
	if strings.HasPrefix(s, "-") || strings.HasPrefix(s, "+") {
		sign, s = s[:1], s[1:]
	}
	if power.MatchString(s) {
		r, _ := new(big.Rat).SetString(sign + s)
		return r
	}
	if strings.HasPrefix(s, ".") {
		s = "0" + s
	}
	if !digits.MatchString(s) && !grouped.MatchString(s) {
		return nil
	}
	return num(sign + strings.ReplaceAll(s, ",", ""))
}

var digits = regexp.MustCompile(`^\d+(?:\.\d+)?$`)
var power = regexp.MustCompile(`^\d(?:\.\d+)?[eE][-+]\d{1,2}$`)
var aDay = regexp.MustCompile(`^\d{4}-\d\d-\d\d$`)
var isDate = regexp.MustCompile(`^\d{4}-\d\d-\d\d`)

// content is a sum over what a table says, so that the same table in two copies of a file is recognised.
func (a *App) content(ctx context.Context, version int64, t int) (string, error) {
	h := sha256.New()
	err := a.parts(ctx, version, t, func(p *cells) error {
		b, err := json.Marshal([2][]json.RawMessage{p.Text, p.Num})
		h.Write(b)
		return err
	})
	return string(h.Sum(nil)), err
}

// cells is one part of a table, column by column. Columns stay unread until they are needed.
type cells struct {
	Span []int             `json:"s"`
	Text []json.RawMessage `json:"c"`
	Num  []json.RawMessage `json:"n"`
	Hid  []int             `json:"h"` // rows that are hidden in the original file
	read map[int]column    // every column is unpacked once, however many filters ask for it
}
type column struct {
	text, num []*string
	low       []string // normalised, in small letters: made once for all filters
}

func (x *column) lower(r int) string { return x.low[r] }

func (c *cells) column(i int) (x column, err error) {
	if i >= len(c.Text) {
		return column{text: make([]*string, len(c.Span))}, nil
	}
	if x, ok := c.read[i]; ok {
		return x, nil
	}
	defer func() {
		if err == nil {
			if c.read == nil {
				c.read = map[int]column{}
			}
			c.read[i] = x
		}
	}()
	if err = json.Unmarshal(c.Text[i], &x.text); err == nil && i < len(c.Num) {
		err = json.Unmarshal(c.Num[i], &x.num)
	}
	if err == nil && len(x.text) != len(c.Span) {
		err = errors.New("bad snapshot")
	}
	return
}

// folded gives a column with its texts ready for comparing.
func (c *cells) folded(i int) (column, error) {
	x, err := c.column(i)
	if err != nil || x.low != nil {
		return x, err
	}
	x.low = make([]string, len(x.text))
	for r, t := range x.text {
		if t != nil {
			x.low[r] = strings.ToLower(normText(*t))
		}
	}
	if i < len(c.Text) {
		c.read[i] = x
	}
	return x, nil
}
func (x column) number(r int) *big.Rat {
	if r >= len(x.num) || x.num[r] == nil || x.text[r] == nil {
		return nil
	}
	if *x.num[r] == "" {
		return num(*x.text[r])
	}
	return num(*x.num[r])
}

const evidences = 5 // rows that are cited for one result

// tally adds up one group of rows.
type tally struct {
	sum, best *big.Rat
	n         int
	ev        []string
}

func (t *tally) add(op string, v *big.Rat, ev func() string) {
	t.n++
	if op != "min" && op != "max" {
		if op != "count" {
			t.sum.Add(t.sum, v)
		}
		if len(t.ev) < evidences {
			t.ev = append(t.ev, ev())
		}
		return
	}
	c := 1
	if t.best != nil {
		c = v.Cmp(t.best)
		if op == "min" {
			c = -c
		}
	}
	if c > 0 { // the rows that hold the smallest or largest value are the evidence for it
		t.best, t.ev = v, t.ev[:0]
	}
	if c >= 0 && len(t.ev) < evidences {
		t.ev = append(t.ev, ev())
	}
}
func (t *tally) value(op string) *big.Rat {
	switch {
	case op == "count":
		return big.NewRat(int64(t.n), 1)
	case op == "sum":
		return t.sum
	case op == "avg" && t.n > 0:
		return new(big.Rat).Quo(t.sum, big.NewRat(int64(t.n), 1))
	}
	return t.best
}
func dec(r *big.Rat) string {
	if r == nil {
		return ""
	}
	s := r.FloatString(12)
	if strings.Contains(s, ".") {
		s = strings.TrimRight(strings.TrimRight(s, "0"), ".")
	}
	return s
}

// names gives every column a name that means only this one: a column without a heading is #2, and of two columns with one name the second is "Amount #4".
func names(cols []string, fold func(string) string) []string {
	out, n := slices.Clone(cols), map[string]int{}
	for _, c := range cols {
		n[fold(c)]++
	}
	for i, c := range cols {
		if strings.TrimSpace(c) == "" {
			out[i] = fmt.Sprintf("#%d", i+1)
		} else if n[fold(c)] > 1 {
			out[i] = fmt.Sprintf("%s #%d", c, i+1)
		}
	}
	return out
}

// find looks for a column by its name, or by its number written as #4. If the name fits several, the caller has to say which.
func findColumn(cols, shown []string, c string, fold func(string) string) (int, error) {
	if strings.TrimSpace(c) == "" {
		return -1, nil
	}
	var at []string
	k := -1
	for i, x := range cols {
		if fold(x) == fold(c) {
			at, k = append(at, shown[i]), i
		}
	}
	if len(at) > 1 {
		return -1, badInput(fmt.Sprintf("%d columns are named %q: write %s", len(at), c, strings.Join(at, " or ")))
	}
	if k < 0 {
		k = slices.IndexFunc(shown, func(x string) bool { return fold(x) == fold(c) })
	}
	if n, err := strconv.Atoi(strings.TrimPrefix(strings.TrimSpace(c), "#")); k < 0 && strings.HasPrefix(strings.TrimSpace(c), "#") && err == nil && n >= 1 && n <= len(cols) {
		k = n - 1
	}
	return k, nil
}

// maybeTotal is a quick look that spares most rows the exact one. It may say yes too often, never no too often.
func maybeTotal(s string) bool {
	for i := 0; i < len(s); i++ {
		switch c := s[i]; {
		case c >= 0x80:
			return true
		case (c == 'F' || c == 'f') && i+1 < len(s) && s[i+1]|0x20 == 'o' || c == '/': // carried forward, b/f
			return true
		case (c|0x20 == 't' || c|0x20 == 's') && i+2 < len(s) && (s[i+1]|0x20 == 'o' && s[i+2]|0x20 == 't' || s[i+1]|0x20 == 'u' && s[i+2]|0x20 == 'm'):
			return true
		}
	}
	return false
}

// looksLikeTotal finds rows that already are a sum. Added to the others, they would count everything twice. A warning too many does no harm, one too few does.
var looksLikeTotal = regexp.MustCompile(`^(?:(?:grand|sub|net|overall|running|page)[ -]?)?(?:totals?|sum)(?:\s*$|\s*[^\p{L}\p{N}\s]|\s+(?:\d|(?:of|for|in|all|net|gross|amounts?|costs?|values?|price|budget|expen\w+|income|revenue|sales|salar\w+|wages?|tax|vat|payable|due|paid|quantity|qty|hours|days|units?|pieces|pcs|taka|tk|bdt|usd|sum|per|this|to)\b))|^(?:সর্ব|উপ)?মোট(?:$|[^\p{L}\p{M}])|^সর্বমোট|^সাকুল্যে|\btotals?\s*[:=]?$`)

func (a *App) table(ctx context.Context, sc *Scope, d *Doc, in TableIn) (*TableOut, error) {
	var name, cj string
	var sig []byte
	err := a.st.db.QueryRowContext(ctx, `SELECT name,cols,sig FROM tabs WHERE version=? AND t=?`, d.Version, in.Table).Scan(&name, &cj, &sig)
	if errors.Is(err, sql.ErrNoRows) {
		return nil, badInput("this document has no such table")
	}
	if err != nil {
		return nil, err
	}
	o := &TableOut{Table: name, Files: []DocRef{}, of: d.Handle}
	var cols []string
	if json.Unmarshal([]byte(cj), &cols) != nil {
		return nil, errors.New("bad snapshot")
	}
	fold := func(s string) string { return normText(strings.ToLower(s)) }
	o.Columns = names(cols, fold)
	have := map[string]bool{}
	for i, c := range o.Columns { // a heading can be a whole page: it is cut, and still means only this column
		if x := cut(c, 200); x != c {
			if c = x; have[fold(c)] {
				c = fmt.Sprintf("%s #%d", c, i+1)
			}
		}
		o.Columns[i], have[fold(c)] = c, true
	}
	if len(in.Filters) > 20 {
		return nil, badInput("at most 20 filters")
	}
	say := func(f string, a ...any) { o.Note = strings.TrimSpace(o.Note + " " + fmt.Sprintf(f, a...)) }
	type src struct {
		d *Doc
		t int
	}
	S := []src{{d, in.Table}}
	looked := S // everything the answer depends on, also copies that were not counted
	var many int
	if err := a.st.db.QueryRowContext(ctx, `SELECT COUNT(*) FROM tabs WHERE version=?`, d.Version).Scan(&many); err != nil {
		return nil, err
	}
	if many > 1 && !in.All {
		say("This is table %d of 0 to %d in this document; the others are not included.", in.Table, many-1)
	}
	if k := slices.IndexFunc(cols, func(c string) bool { return asked(c) != nil && !numbered(cols) }); k >= 0 {
		say("The first row was taken as the heading, and one column is therefore called %q. If that is a value, it is missing from the result.", cols[k])
	}
	if in.All {
		// Through the documents of this person, never through all files with these columns: otherwise the time would tell how many there are that this person may not see.
		S, o.sig = nil, string(sig)
		for id, x := range sc.docs {
			if id == d.ID || mayFind(ctx, id) {
				for t, g := range x.sigs {
					if g == o.sig {
						S = append(S, src{x, t})
					}
				}
			}
		}
		slices.SortFunc(S, func(a, b src) int {
			if c := strings.Compare(a.d.Title, b.d.Title); c != 0 {
				return c
			}
			return cmp.Or(a.d.ID-b.d.ID, a.t-b.t)
		})
		// An exact copy of a file must not be counted twice. Only copies this reader may see are compared. The table itself is compared as well, because
		// a document and the section that was cut out of it come from one file. Within one document, equal tables are different tables.
		ids := make([]int, len(S))
		for i, s := range S {
			ids[i] = s.d.ID
		}
		kin, other, trans, err := a.kin(ctx, sc, ids)
		if err != nil {
			return nil, err
		}
		sha, many := make([]string, len(S)), map[string]map[int]bool{}
		for i, s := range S {
			sha[i] = fmt.Sprint(kin[s.d.ID], " ")
			if many[sha[i]] == nil {
				many[sha[i]] = map[int]bool{}
			}
			many[sha[i]][s.d.ID] = true
		}
		seen, nth, double := map[string]bool{}, map[string]int{}, false
		kept := S[:0:0]
		for i, s := range S {
			if len(many[sha[i]]) > 1 {
				c, err := a.content(ctx, s.d.Version, s.t)
				if err != nil {
					return nil, err
				}
				id := sha[i] + c
				in := fmt.Sprint(s.d.ID, id)
				nth[in]++
				if id = fmt.Sprint(id, nth[in]); seen[id] {
					double = true
					continue
				}
				seen[id] = true
			}
			kept = append(kept, s)
		}
		looked, S = S, kept
		drop := map[src]bool{} // a table and its translation hold the same figures
		for _, p := range trans {
			if kin[p[0]] == kin[p[1]] {
				continue
			}
			figures := map[string][]src{}
			for _, s := range S {
				if kin[s.d.ID] == kin[p[0]] && !drop[s] {
					x, err := a.figures(ctx, s.d.Version, s.t)
					if err != nil {
						return nil, err
					}
					figures[x] = append(figures[x], s)
				}
			}
			for _, s := range S {
				if kin[s.d.ID] != kin[p[1]] || drop[s] {
					continue
				}
				x, err := a.figures(ctx, s.d.Version, s.t)
				if err != nil {
					return nil, err
				}
				if x != "" && len(figures[x]) > 0 {
					figures[x], drop[s] = figures[x][1:], true
				} else if len(figures) > 0 && other == nil {
					other = []*Doc{sc.docs[p[0]], sc.docs[p[1]]}
				}
			}
		}
		if len(drop) > 0 {
			S = slices.DeleteFunc(slices.Clone(S), func(s src) bool { return drop[s] })
			say("A table and its translation with the same figures were counted once.")
		}
		if double {
			say("The same table in several copies was counted once.")
		}
		if other != nil {
			say("Some of these files are versions of each other or nearly equal, for example %s, so values may be counted twice. Ask for the current file alone if that is meant.", other[0].Title+" and "+other[1].Title)
			o.named = append(o.named, other[0].Handle, other[1].Handle)
		}
	}
	if !slices.Contains([]string{"describe", "sum", "avg", "min", "max", "count"}, in.Op) {
		return nil, badInput("unknown operation")
	}
	ci, err := findColumn(cols, o.Columns, in.Column, fold)
	if err != nil {
		return nil, err
	}
	gi, err := findColumn(cols, o.Columns, in.GroupBy, fold)
	if err != nil {
		return nil, err
	}
	has := cut(strings.Join(o.Columns, ", "), 2000)
	if in.Op == "count" && in.Column == "" { // rows are counted, not numbers
		ci = -2
	}
	if in.Op != "describe" && ci == -1 || in.GroupBy != "" && gi < 0 {
		return nil, badInput("unknown column: this table has " + has)
	}
	fi := make([]int, len(in.Filters))
	want := make([]filter, len(in.Filters))
	for i, f := range in.Filters {
		if fi[i], err = findColumn(cols, o.Columns, f.Column, fold); err != nil {
			return nil, err
		}
		if fi[i] < 0 {
			return nil, badInput("unknown filter column: this table has " + has)
		}
		if want[i] = (filter{op: f.Op, text: normText(f.Value), low: strings.ToLower(normText(f.Value)), n: asked(f.Value), day: aDay.MatchString(normText(f.Value))}); !slices.Contains([]string{"eq", "ne", "gt", "ge", "lt", "le", "contains"}, f.Op) {
			return nil, badInput("unknown filter operator")
		}
		if w := &want[i]; w.n == nil && !isDate.MatchString(w.text) && slices.Contains([]string{"gt", "ge", "lt", "le"}, f.Op) {
			return nil, badInput(f.Op + " compares numbers or dates: write the value as 1234.5 or as 2026-03-31")
		}
	}
	job := &work{a: a, in: in, cols: cols, shown: o.Columns, ci: ci, gi: gi, fi: fi, want: want, fold: fold}
	vers := make([]source, len(S))
	for i, s := range S {
		vers[i] = source{s.d.Version, s.t}
	}
	sum, err := job.run(ctx, vers)
	if err != nil {
		return nil, err
	}
	all, groups, hid, sums, lone, sumOf, sumIn := sum.all, sum.groups, sum.hid, sum.sums, sum.lone, sum.sumOf, sum.sumIn
	o.Skipped, o.RowsUsed, want = sum.skipped, sum.rows, sum.want
	o.looked = map[int]int64{d.ID: d.Version}
	for _, s := range looked {
		o.looked[s.d.ID] = s.d.Version
	}
	o.Total = len(S)
	o.used = make([]string, len(S))
	for i, s := range S {
		o.used[i] = s.d.Handle
	}
	first, most := min(max(0, in.FilesFrom), len(S)), 10
	if in.FilesFrom > 0 {
		most = 100
	}
	for _, s := range S[first:min(first+most, len(S))] {
		o.Files = append(o.Files, DocRef{Document: s.d.Handle, Title: s.d.Title})
	}
	if len(S) > first+most {
		say("%d tables were used; more names with files_from=%d.", len(S), first+most)
	}
	if in.Op == "describe" {
		return o, nil
	}
	if sums > 0 && all.n > sums {
		say("%d of the rows used look like totals themselves, for example %q. To leave them out, add the filter: %s ne %s.", sums, sumOf, sumIn, sumOf)
	}
	if lone > 0 && all.n > lone {
		say("%d of the rows used have a number but no name beside it: they may be totals, which would count everything twice.", lone)
	}
	if sum.below > 0 {
		say("%d amounts are written like (50) or 75-, as accountants write them: they count as below zero.", sum.below)
	}
	if hid > 0 {
		say("%d of the rows used are hidden in the original file.", hid)
	}
	o.RowsUsed, o.Evidence, o.Value = all.n, all.ev, dec(all.value(in.Op))
	for k, t := range groups {
		o.Groups = append(o.Groups, Group{Name: cut(k, 200), Rows: t.n, Evidence: t.ev[0], v: t.value(in.Op)})
	}
	slices.SortFunc(o.Groups, func(a, b Group) int {
		c := b.v.Cmp(a.v)
		if in.Op == "min" {
			c = -c
		}
		if c == 0 {
			c = strings.Compare(a.Name, b.Name)
		}
		return c
	})
	if n := len(o.Groups); n > 50 {
		o.Groups = o.Groups[:50]
		say("The first 50 of %d groups are shown.", n)
	}
	for i := range o.Groups {
		o.Groups[i].Value = dec(o.Groups[i].v)
	}
	for i, w := range want {
		if w.odd > 0 {
			say("In %d rows, %s holds nothing that can be compared with %q, for example %q; they were left out.", w.odd, in.Filters[i].Column, in.Filters[i].Value, w.like)
		}
	}
	for i, w := range want { // a misspelt value must not look like a true zero
		if w.hits == 0 && w.seen != nil {
			say("No row fits %s %s %q, so this is probably not a real zero. Values in that column include: %s.", in.Filters[i].Column, w.op, in.Filters[i].Value, strings.Join(w.seen, "; "))
		}
	}
	return o, nil
}

// numbered: are the columns called by years or counted (2023, 2024 or 1, 2, 3)?
func numbered(cols []string) bool {
	n := 0
	for _, c := range cols {
		if asked(c) != nil {
			n++
		}
	}
	return n > 1
}

// kin puts documents with the same content into one group: equal files, and duplicates that differ in a space or a separator. It also names two that are only
// versions of each other or nearly equal. Only links between documents this reader may see count.
func (a *App) kin(ctx context.Context, sc *Scope, ids []int) (group map[int]int, other []*Doc, trans [][2]int, err error) {
	group = map[int]int{}
	for _, id := range ids {
		group[id] = id
	}
	top := func(x int) int {
		for group[x] != x {
			x = group[x]
		}
		return x
	}
	q, _ := json.Marshal(slices.Sorted(maps.Keys(group)))
	rows, err := a.st.db.QueryContext(ctx, `WITH s AS(SELECT value d FROM json_each(?1)) SELECT p.a,p.b,CASE WHEN p.type='changed_copy' AND (SELECT why->>'other_day' FROM links WHERE a=p.a AND b=p.b AND type=p.type) THEN 'near_duplicate' ELSE p.type END FROM s CROSS JOIN links p INDEXED BY links_ab ON p.a=s.d WHERE +p.b IN(SELECT d FROM s) AND p.type IN('duplicate','version_of','near_duplicate','changed_value','changed_copy','translation_of')
		UNION ALL SELECT MIN(d.id) OVER(PARTITION BY v.sha),d.id,'duplicate' FROM s JOIN docs d ON d.id=s.d JOIN versions v ON v.id=d.active_version ORDER BY 1,2,3`, string(q))
	if err != nil {
		return nil, nil, nil, err
	}
	defer rows.Close()
	type pair struct{ a, b int }
	var near, changed []pair
	for rows.Next() {
		var p pair
		var t string
		if err := rows.Scan(&p.a, &p.b, &t); err != nil {
			return nil, nil, nil, err
		}
		if _, ok := group[p.b]; !ok { // the other one is not among these
			continue
		}
		if t == "translation_of" {
			if sc.docs[p.a] != nil && sc.docs[p.b] != nil {
				trans = append(trans, [2]int{min(p.a, p.b), max(p.a, p.b)})
			}
			continue
		}
		if t == "changed_value" || t == "changed_copy" {
			changed = append(changed, p)
		}
		if t == "changed_value" {
			continue
		}
		if t != "duplicate" && t != "changed_copy" { // of a changed copy, the tables themselves are compared
			near = append(near, p)
		} else if x, y := top(p.a), top(p.b); x != y {
			group[max(x, y)] = min(x, y)
		}
	}
	for _, id := range ids {
		group[id] = top(id)
	}
	for _, p := range near {
		if group[p.a] != group[p.b] && sc.docs[p.a] != nil && sc.docs[p.b] != nil {
			other = []*Doc{sc.docs[p.a], sc.docs[p.b]}
			break
		}
	}
	for _, p := range changed { // nearly the same file, with another value
		if group[p.a] == group[p.b] && sc.docs[p.a] != nil && sc.docs[p.b] != nil {
			other = []*Doc{sc.docs[p.a], sc.docs[p.b]}
			break
		}
	}
	return group, other, trans, rows.Err()
}

// figures is a sum over the numbers of a table and their places; empty if it has none.
func (a *App) figures(ctx context.Context, version int64, t int) (string, error) {
	h, n := sha256.New(), 0
	err := a.parts(ctx, version, t, func(p *cells) error {
		for i := range p.Text {
			x, err := p.column(i)
			if err != nil {
				return err
			}
			for r := range p.Span {
				if v := x.number(r); v != nil {
					n++
					fmt.Fprint(h, i, " ", v.RatString(), " ", r, "\n")
				}
			}
			delete(p.read, i)
		}
		fmt.Fprintln(h, len(p.Span))
		return nil
	})
	if n == 0 {
		return "", err
	}
	return string(h.Sum(nil)), err
}

// parts reads one table piece by piece, so that a very long one never fills the memory.
func (a *App) parts(ctx context.Context, version int64, t int, f func(*cells) error) error {
	rows, err := a.st.db.QueryContext(ctx, `SELECT data FROM cells WHERE version=? AND t=? ORDER BY part`, version, t)
	if err != nil {
		return err
	}
	defer rows.Close()
	for rows.Next() {
		var b sql.RawBytes
		var p cells
		if err := rows.Scan(&b); err != nil {
			return err
		}
		if json.Unmarshal(b, &p) != nil {
			return errors.New("bad snapshot")
		}
		if err := f(&p); err != nil {
			return err
		}
	}
	return rows.Err()
}

type filter struct {
	op, text, low string
	n             *big.Rat
	day           bool // a plain day: the time in a cell does not count
	hits          int
	seen          []string // examples of what the column holds instead
	odd           int      // cells that cannot be compared at all
	like          string
}

func (f *filter) match(x column, r int) bool {
	if x.text[r] == nil {
		return false
	}
	raw, c := *x.text[r], 0
	if f.op == "contains" {
		if strings.Contains(x.lower(r), f.low) {
			f.hits++
			return true
		}
	}
	ok := false
	v := x.number(r)
	switch order := f.op != "eq" && f.op != "ne" && f.op != "contains"; {
	case v != nil && f.n != nil:
		c = v.Cmp(f.n)
	case order && (f.n != nil || !isDate.MatchString(normText(raw))): // a number is never smaller or larger than a word
		if strings.TrimSpace(raw) != "" {
			if f.odd++; f.like == "" {
				f.like = cut(raw, 40)
			}
		}
		return false
	default:
		if raw = normText(raw); f.day && isDate.MatchString(raw) && f.op != "contains" {
			raw = raw[:10]
		}
		c = strings.Compare(strings.ToLower(raw), f.low)
	}
	switch f.op {
	case "eq":
		ok = c == 0
	case "ne":
		ok = c != 0
	case "gt":
		ok = c > 0
	case "ge":
		ok = c >= 0
	case "lt":
		ok = c < 0
	case "le":
		ok = c <= 0
	}
	if ok {
		f.hits++
	} else if (f.op == "eq" || f.op == "contains") && f.hits == 0 && len(f.seen) < 8 && len(raw) < 80 && !slices.Contains(f.seen, raw) {
		f.seen = append(f.seen, raw)
	}
	return ok
}
