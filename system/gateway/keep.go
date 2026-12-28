package main

import (
	"bytes"
	"cmp"
	"crypto/rand"
	"embed"
	"errors"
	"fmt"
	"hash/crc32"
	"hash/fnv"
	"log"
	"os"
	"path/filepath"
	"runtime"
	"slices"
	"sort"
	"syscall"
	"time"
	"unsafe"
)

// Finished blocks of the index are kept as files and mapped into memory. A start then takes seconds and not minutes, and the
// operating system can take the memory back when it needs it. The files are only a copy: whatever is missing, damaged or out of
// date is made again from the database.

// dict is the sorted list of terms of a block.
type dict struct {
	off  []uint32
	text []byte
	post []post
}

func (d *dict) term(i int) string { // valid only while the block is in use: clone what is kept
	return unsafe.String(unsafe.SliceData(d.text[d.off[i]:]), int(d.off[i+1]-d.off[i]))
}
func (d *dict) from(t string) int {
	return sort.Search(len(d.post), func(i int) bool { return d.term(i) >= t })
}
func (d *dict) find(t string) (post, bool) {
	if i := d.from(t); i < len(d.post) && d.term(i) == t {
		return d.post[i], true
	}
	return post{}, false
}
func (d *dict) add(t string, p post) {
	if len(d.off) == 0 {
		d.off = append(d.off, 0)
	}
	d.text = append(d.text, t...)
	d.off, d.post = append(d.off, uint32(len(d.text))), append(d.post, p)
}

func titleSum(s string) uint64 { h := fnv.New64a(); h.Write([]byte(s)); return h.Sum64() }

const segMagic = 0x31676573676b

// The sources that decide what stands in a block, and how words are cut.
//
//go:embed index.go words.go norm.go keep.go go.mod
var maker embed.FS

// program is a number for the way in which blocks are made. When it changes, the files are made anew, because words may be cut differently.
// Any other change of the gateway keeps them: with a million passages, making them takes minutes.
func program() uint64 {
	h := fnv.New64a()
	h.Write([]byte(runtime.Version())) // brings its own list of what is a letter
	for _, n := range []string{"index.go", "words.go", "norm.go", "keep.go", "go.mod"} {
		b, err := maker.ReadFile(n)
		if err != nil {
			panic(err)
		}
		h.Write(b)
	}
	return h.Sum64()
}

func raw[T any](x []T) []byte {
	var z T
	return unsafe.Slice((*byte)(unsafe.Pointer(unsafe.SliceData(x))), len(x)*int(unsafe.Sizeof(z)))
}
func take[T any](b *[]byte, n uint64) []T {
	var z T
	k := n * uint64(unsafe.Sizeof(z))
	if n > 1<<32 || k > uint64(len(*b)) {
		panic(errors.New("too short"))
	}
	var o []T
	if n > 0 {
		o = unsafe.Slice((*T)(unsafe.Pointer(unsafe.SliceData(*b))), n)
	}
	*b = (*b)[min(uint64(len(*b)), (k+7)&^7):]
	return o
}

var castagnoli = crc32.MakeTable(crc32.Castagnoli)

// keep writes a block to a file and returns the same block read from there. If that fails, the block simply stays in memory.
func (s *Store) keep(g *Segment, mid func(id int) []int8) *Segment {
	if !s.writes || g.n < s.least {
		return g
	}
	mids := make([]int8, len(g.owner)*dim)
	for i, w := range g.owner {
		copy(mids[i*dim:], mid(w.id))
	}
	head := []uint64{segMagic, s.program, uint64(s.model), uint64(g.n), uint64(len(g.owner)), uint64(len(g.dict.post)), uint64(len(g.dict.text)), uint64(len(g.posts))}
	name := filepath.Join(s.dir, fmt.Sprintf("%d-%s", g.n, rand.Text()[:12]))
	f, err := os.OpenFile(name+".new", os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o600)
	if err == nil {
		sum := uint32(0)
		for _, b := range [][]byte{raw(head), raw(g.owner), raw(mids), raw(g.has), raw(g.signs), raw(g.vecs), raw(g.cum), raw(g.first), raw(g.last), raw(g.chunk), raw(g.same), raw(g.dict.off), raw(g.dict.post), raw(g.posts), g.dict.text} {
			for _, b := range [][]byte{b, make([]byte, -len(b)&7)} {
				if err == nil {
					_, err = f.Write(b)
					sum = crc32.Update(sum, castagnoli, b)
				}
			}
		}
		if err == nil {
			_, err = f.Write(raw([]uint64{uint64(sum)}))
		}
		err = cmp.Or(err, f.Sync(), f.Close())
	}
	var n *Segment
	if err == nil {
		if err = os.Rename(name+".new", name+".idx"); err == nil {
			n, _, err = s.open(name + ".idx")
		}
	}
	if err != nil {
		os.Remove(name + ".new")
		log.Println("the index block stays in memory only:", err)
		return g
	}
	return n
}

// open maps a file and checks every byte of it.
func (s *Store) open(name string) (g *Segment, mids []int8, err error) {
	f, err := os.Open(name)
	if err != nil {
		return nil, nil, err
	}
	defer f.Close()
	st, err := f.Stat()
	if err != nil {
		return nil, nil, err
	}
	if st.Size() < 72 || st.Size()&7 != 0 {
		return nil, nil, errors.New("too short")
	}
	all, err := syscall.Mmap(int(f.Fd()), 0, int(st.Size()), syscall.PROT_READ, syscall.MAP_SHARED)
	if err != nil {
		return nil, nil, err
	}
	defer func() {
		if r := recover(); r != nil {
			err = fmt.Errorf("%v", r)
		}
		if err != nil {
			g = nil
			_ = syscall.Munmap(all)
		}
	}()
	if !sound(all) {
		return nil, nil, errors.New("damaged")
	}
	b := all[:len(all)-8]
	h := take[uint64](&b, 8)
	if h[0] != segMagic || h[1] != s.program || h[2] != uint64(s.model) {
		return nil, nil, errOther
	}
	n := h[3]
	g = &Segment{n: uint32(n), file: name, all: all}
	g.owner, mids = take[segDoc](&b, h[4]), take[int8](&b, h[4]*dim)
	g.has, g.signs, g.vecs = take[uint64](&b, (n+63)/64), take[uint64](&b, n*words), take[int8](&b, n*dim)
	g.cum, g.first, g.last, g.chunk, g.same = take[uint32](&b, n+1), take[uint32](&b, n), take[uint32](&b, n), take[uint32](&b, n), take[uint64](&b, n)
	g.dict.off, g.dict.post, g.posts, g.dict.text = take[uint32](&b, h[5]+1), take[post](&b, h[5]), take[uint32](&b, h[7]), take[byte](&b, h[6])
	return g, mids, nil
}

var errOther = errors.New("made by another build")

func sound(all []byte) bool {
	n := len(all) - 8
	return bytes.Equal(raw([]uint64{uint64(crc32.Checksum(all[:n], castagnoli))}), all[n:])
}

// adopt takes over the kept blocks that still fit the database, and returns the documents that need a new one.
func (s *Store) adopt(docs []*Doc) (segs []*Segment, rest []*Doc) {
	if s.dir == "" {
		return nil, docs
	}
	if s.writes {
		_ = os.MkdirAll(s.dir, 0o700)
		half, _ := filepath.Glob(s.dir + "/*.new")
		for _, f := range half {
			os.Remove(f)
		}
	}
	byID := make(map[int]*Doc, len(docs))
	for _, d := range docs {
		byID[d.ID] = d
	}
	files, _ := filepath.Glob(s.dir + "/*.idx")
	for _, f := range files {
		g, mids, err := s.open(f)
		var fit []int
		live := uint32(0)
		if err == nil {
			for i, w := range g.owner {
				if d := byID[w.id]; d != nil && d.seg == nil && d.Version == w.version && d.vec == w.vec && titleSum(d.Title) == w.title {
					fit = append(fit, i)
					live += w.to - w.from
				}
			}
		} else if err != errOther {
			log.Printf("an index block is made again: %v", err)
		}
		if g == nil || live*2 < g.n {
			if g != nil {
				_ = syscall.Munmap(g.all)
			}
			if s.writes {
				os.Remove(f)
			}
			continue
		}
		for _, i := range fit {
			w := g.owner[i]
			d := byID[w.id]
			d.seg, d.from, d.to = g, w.from, w.to
			if m := mids[i*dim : i*dim+dim]; d.vec && slices.ContainsFunc(m, func(x int8) bool { return x != 0 }) {
				d.mid = slices.Clone(m)
			}
		}
		segs = append(segs, g)
	}
	for _, d := range docs {
		if d.seg == nil {
			rest = append(rest, d)
		}
	}
	return
}

// retire removes the files of blocks that are no longer used. Their memory is given back much later than any request can last.
func (s *Store) retire(old, now []*Segment) {
	for _, g := range old {
		if g.file == "" || slices.Contains(now, g) {
			continue
		}
		if s.writes {
			os.Remove(g.file)
		}
		time.AfterFunc(10*time.Minute, func() { _ = syscall.Munmap(g.all) })
	}
}

// recheck compares one kept block after another with its checksum. A damaged one is removed; the program then ends, Docker starts it again and the block is made anew.
func (s *Store) recheck(turn int) {
	var K []*Segment
	for _, g := range s.cur.Load().segs {
		if g.file != "" {
			K = append(K, g)
		}
	}
	if len(K) == 0 {
		return
	}
	if g := K[turn%len(K)]; !sound(g.all) {
		os.Remove(g.file)
		log.Fatal("a block of the index is damaged and is made again")
	}
}
