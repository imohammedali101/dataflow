package main

import (
	"cmp"
	"context"
	"crypto/rand"
	"database/sql"
	"encoding/json"
	"errors"
	"fmt"
	"log"
	"os"
	"sync"
	"sync/atomic"
	"time"
)

// secret reads a key, or makes one on the very first start.
func secret(path string) ([]byte, error) {
	b, err := os.ReadFile(path)
	if errors.Is(err, os.ErrNotExist) {
		b = make([]byte, 32)
		if _, err = rand.Read(b); err != nil {
			return nil, err
		}
		f, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o600)
		if err != nil {
			return nil, err
		}
		_, e1 := f.Write(b)
		return b, errors.Join(e1, f.Sync(), f.Close())
	}
	if err == nil && len(b) < 32 {
		err = errors.New("evidence key is damaged")
	}
	return b, err
}

func loadMean(path string) ([]float32, error) {
	b, err := os.ReadFile(path)
	if err != nil {
		return nil, err
	}
	var o struct {
		Mean []float32 `json:"mean"`
	}
	if err := json.Unmarshal(b, &o); err != nil || len(o.Mean) != dim {
		return nil, fmt.Errorf("%s: wrong format", path)
	}
	return o.Mean, nil
}

// Limits keep one person or program from using up the laptop.
var errBusy = errors.New("busy")

type Limits struct {
	rate float64 // requests per second and person, 20 if not set
	mu   sync.Mutex
	u    map[int]*bucket
}
type bucket struct {
	active int
	left   float64
	at     time.Time
}

func (l *Limits) enter(ctx context.Context, id int) (func(), error) {
	const together = 6
	rate := cmp.Or(l.rate, 20)
	burst := rate * 3
	for try := 0; ; try++ {
		l.mu.Lock()
		if l.u == nil {
			l.u = map[int]*bucket{}
		}
		b := l.u[id]
		if b == nil {
			b = &bucket{left: burst, at: time.Now()}
			l.u[id] = b
		}
		now := time.Now()
		b.left = min(burst, b.left+rate*now.Sub(b.at).Seconds())
		b.at = now
		if b.active < together && b.left >= 1 {
			b.active++
			b.left--
			l.mu.Unlock()
			return func() { l.mu.Lock(); b.active--; l.mu.Unlock() }, nil
		}
		l.mu.Unlock()
		if try >= 40 { // two seconds of patience before refusing
			return nil, errBusy
		}
		select {
		case <-ctx.Done():
			return nil, errBusy
		case <-time.After(50 * time.Millisecond):
		}
	}
}

// Audit writes who did what, in groups, to its own file. Only the owner of the laptop can read it.
type Audit struct {
	db   *sql.DB
	ch   chan entry
	done chan struct{}
}
type entry struct {
	at            int64
	usr           int
	tool, outcome string
	detail        string
}

func newAudit(path string) (*Audit, error) {
	db, err := openDB(path, 1)
	if err != nil {
		return nil, err
	}
	if _, err = db.Exec(`CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY AUTOINCREMENT, at INTEGER, usr INTEGER, tool TEXT, outcome TEXT, detail TEXT); CREATE INDEX IF NOT EXISTS audit_at ON audit(at)`); err != nil {
		return nil, err
	}
	a := &Audit{db, make(chan entry, 4096), make(chan struct{})}
	go a.run()
	return a, nil
}
func (a *Audit) add(u *User, tool, outcome string, detail any) {
	if a == nil {
		return
	}
	id := 0
	if u != nil {
		id = u.ID
	}
	d := ""
	if detail != nil {
		b, _ := json.Marshal(detail)
		if d = string(b); len(d) > 8000 { // what a person sends must not fill the disk
			d = fmt.Sprintf(`{"too_long":%d}`, len(d))
		}
	}
	a.ch <- entry{time.Now().UnixMilli(), id, tool, outcome, d} // a full queue slows requests down; nothing is skipped
}
func (a *Audit) run() {
	defer close(a.done)
	for e := range a.ch {
		batch := []entry{e}
		time.Sleep(50 * time.Millisecond)
	more:
		for len(batch) < 1000 {
			select {
			case x, ok := <-a.ch:
				if !ok {
					break more
				}
				batch = append(batch, x)
			default:
				break more
			}
		}
		for {
			if err := a.write(batch); err == nil {
				break
			} else {
				log.Println("audit:", err)
				time.Sleep(time.Second)
			}
		}
	}
}
func (a *Audit) write(b []entry) error {
	tx, err := a.db.Begin()
	if err != nil {
		return err
	}
	defer tx.Rollback()
	for _, e := range b {
		if _, err := tx.Exec(`INSERT INTO audit(at,usr,tool,outcome,detail) VALUES(?,?,?,?,?)`, e.at, e.usr, e.tool, e.outcome, e.detail); err != nil {
			return err
		}
	}
	return tx.Commit()
}
func (a *Audit) close() { close(a.ch); <-a.done; a.db.Close() }

// active leaves a sign that somebody is searching, so that imports make way.
var lastSign atomic.Int64

func (a *App) active() {
	n := time.Now()
	if o := lastSign.Load(); n.UnixMilli()-o > 150 && lastSign.CompareAndSwap(o, n.UnixMilli()) {
		p := env("KG_DATA", "/data") + "/active"
		if os.Chtimes(p, n, n) != nil {
			if f, err := os.Create(p); err == nil {
				f.Close()
			}
		}
	}
}
