package main

import (
	"go/ast"
	"go/parser"
	gotoken "go/token"
	"regexp"
	"strconv"
	"strings"
	"testing"
)

// mayScan are the only functions on the way of a question that may read a whole table, with the reason.
var mayScan = map[string]string{
	"loadRights": "rights are few, and are read only after a change",
	"load":       "everything is read once, at the start; afterwards only what changed",
}

// written gives a text as the program puts it together from fixed parts.
func written(e ast.Expr) (string, bool) {
	switch x := e.(type) {
	case *ast.BasicLit:
		s, err := strconv.Unquote(x.Value)
		return s, err == nil && x.Kind == gotoken.STRING
	case *ast.Ident:
		s, ok := map[string]string{"shownN": shownN, "cameAt": cameAt}[x.Name]
		return s, ok
	case *ast.BinaryExpr:
		a, ok1 := written(x.X)
		b, ok2 := written(x.Y)
		return a + b, ok1 && ok2
	}
	return "", false
}

// A query without a fitting index is fast in a small library and slow in a large one. One such query cost the import two seconds per document.
// So every query on the way of a question is looked at here: none may walk through a whole table.
func TestQueriesNeedNoScan(t *testing.T) {
	t.Parallel()
	db, _ := testDB(t)
	big := regexp.MustCompile(`^SCAN (docs|versions|spans|chunks|vecs|tabs|cells|pics|sums|links|ft|sig|grants|members|users|sections|cuts|known|imports|changes|d|v|s|c|l|g|x|p|i|k|t)\b`)
	n := 0
	for _, f := range []string{"main.go", "search.go", "evidence.go", "check.go", "table.go", "store.go", "lock.go", "index.go", "support.go", "now.go", "contents.go"} {
		tree, err := parser.ParseFile(gotoken.NewFileSet(), f, nil, 0)
		must(t, err)
		for _, d := range tree.Decls {
			name := ""
			if x, ok := d.(*ast.FuncDecl); ok {
				name = x.Name.Name
			}
			ast.Inspect(d, func(x ast.Node) bool {
				e, _ := x.(ast.Expr)
				q, ok := written(e)
				if !ok {
					return true
				}
				if s := strings.TrimSpace(q); !strings.HasPrefix(s, "SELECT ") && !strings.HasPrefix(s, "WITH ") && !strings.HasPrefix(s, "UPDATE ") && !strings.HasPrefix(s, "DELETE ") {
					return true
				}
				args := make([]any, max(strings.Count(q, "?"), 0))
				if m := regexp.MustCompile(`\?(\d+)`).FindAllStringSubmatch(q, -1); m != nil {
					args = nil
					for _, y := range m {
						if k, _ := strconv.Atoi(y[1]); k > len(args) {
							args = make([]any, k)
						}
					}
				}
				rows, err := db.Query("EXPLAIN QUERY PLAN "+q, args...)
				if err != nil { // a part of a query that is put together
					t.Logf("%s %s: not looked at: %v: %.80s", f, name, err, q)
					return true
				}
				defer rows.Close()
				_, whole := x.(*ast.BinaryExpr)
				n++
				for rows.Next() {
					var a, b, c int
					var plan string
					must(t, rows.Scan(&a, &b, &c, &plan))
					if big.MatchString(plan) && !strings.Contains(plan, "VIRTUAL TABLE") && mayScan[name] == "" {
						t.Errorf("%s, %s: %s\n\t%.200s", f, name, plan, q)
					}
				}
				return !whole // its parts are no queries
			})
		}
	}
	if n < 15 {
		t.Fatal("only", n, "queries were looked at")
	}
	t.Log(n, "queries")
}
