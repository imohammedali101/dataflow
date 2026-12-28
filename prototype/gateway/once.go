package main

import "sync"

type entry[T any] struct {
	done chan struct{}
	v    *T
}

// once runs the work for a key a single time, even when several callers ask together, and remembers the last 256 results.
type once[T any] struct {
	mu   sync.Mutex
	m    map[string]*entry[T]
	keys []string
}

func (o *once[T]) get(k string, f func() *T) *T {
	o.mu.Lock()
	if e := o.m[k]; e != nil {
		o.mu.Unlock()
		<-e.done
		return e.v
	}
	e := &entry[T]{done: make(chan struct{})}
	o.m[k] = e
	o.keys = append(o.keys, k)
	if len(o.keys) > 256 {
		delete(o.m, o.keys[0])
		o.keys = o.keys[1:]
	}
	o.mu.Unlock()
	e.v = f()
	close(e.done)
	if e.v == nil { // never remember a failure
		o.mu.Lock()
		if o.m[k] == e {
			delete(o.m, k)
		}
		o.mu.Unlock()
	}
	return e.v
}
