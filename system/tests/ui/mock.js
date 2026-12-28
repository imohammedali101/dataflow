'use strict';
/* Made-up data for looking at the page without the system. Not part of the product.
   Add ?data=empty, ?data=big or ?data=stopped to the address for other situations. */
(() => {
  const kind = new URLSearchParams(location.search).get('data') || 'normal';
  const now = Date.now(), min = 60000, hour = 60 * min, dayMs = 24 * hour;
  const end = d => { const t = new Date(now + d * dayMs); t.setHours(0, 0, 0, 0); return t.getTime(); };
  if (new URLSearchParams(location.search).get('side') === 'dark') document.documentElement.dataset.side = 'dark';
  let id = 0, answering = kind !== 'stopped';
  const F = (name, state, ago, more) => ({ id: 'f' + ++id, name, state, added: now - ago, readers: [], size: 24000 + (name.length * 37117) % 4200000, ...more });
  const collections = {
    Contracts: { files: [
      F('Supplier agreement 2026.pdf', 'ready', 2 * min),
      F('Price list, January.xlsx', 'reading', min, { progress: 62, note: 'Page 8 of 13' }),
      F('Delivery terms.docx', 'waiting', min),
      F('Old scan of the 2019 lease.pdf', 'look', 3 * hour, { note: 'Protected with a password. Save a copy without it and add that.' }),
      F('Payment schedule.csv', 'look', 5 * hour, { note: 'Some rows have a different number of columns. Check the table, then accept or correct it.', approvable: true }),
      F('সরবরাহ চুক্তি ২০২৬.pdf', 'ready', dayMs, { copies: ['সরবরাহ চুক্তি (কপি).pdf in চুক্তিপত্র'] }),
      F('Vendor onboarding checklist.html', 'ready', 3 * dayMs),
      F('Framework agreement, renewal terms and annexes, final signed version (2).pdf', 'ready', 9 * dayMs),
      F('Draft that was deleted.docx', 'gone', 12 * dayMs, { note: 'It was deleted or moved, but AIs still find it.' }),
      F('Superseded price list.xlsx', 'removed', 20 * dayMs),
    ] },
    'HR policies': { files: [F('Leave policy.pdf', 'ready', dayMs), F('Travel rules.docx', 'ready', 2 * dayMs), F('ছুটির নিয়ম.docx', 'ready', 4 * dayMs)] },
    'চুক্তিপত্র': { files: [F('ভাড়ার চুক্তি.pdf', 'ready', 2 * dayMs)] },
    'Finance 2026': { count: 120, files: [F('Ledger Q1.xlsx', 'ready', dayMs)] },
    Research: { folder: 'D:\\Research', files: [F('Market notes.md', 'ready', 6 * dayMs)] },
  };
  let people = [
    { name: 'Amina', teams: ['Finance team'], connections: [{ id: 'c1', program: 'Claude Code', seen: now - 14 * min }, { id: 'c2', program: 'Codex', seen: now - 2 * dayMs }] },
    { name: 'Rahim', teams: [], until: end(34), connections: [] },
    { name: 'Karim', teams: ['Finance team'], connections: [{ id: 'c3', program: 'Cline', seen: now - 3 * hour }] },
    { name: 'Nadia Chowdhury', teams: ['People and culture'], connections: [{ id: 'c4', program: 'VS Code Copilot' }] },
    { name: 'Tanvir', teams: [], off: true, connections: [] },
  ];
  let teams = [{ name: 'Finance team' }, { name: 'People and culture' }];
  const rights = new Map(); // [type,name,coll] -> {set, until}
  const key = (t, n, c) => JSON.stringify([t, n, c]);
  const put = (t, n, c, set, until) => rights.set(key(t, n, c), { set, until });
  put('team', 'Finance team', 'Contracts', 'read'); put('team', 'Finance team', 'Finance 2026', 'read'); put('team', 'People and culture', 'HR policies', 'read');
  put('person', 'Amina', 'HR policies', 'read'); put('person', 'Amina', 'চুক্তিপত্র', 'read');
  put('person', 'Rahim', 'Contracts', 'read', end(34)); put('person', 'Rahim', 'Finance 2026', 'block'); put('person', 'Rahim', 'Research', 'special');
  put('person', 'Karim', 'Research', 'read'); put('team', 'People and culture', 'Finance 2026', 'block'); put('person', 'Tanvir', 'Contracts', 'read');

  if (kind === 'empty') { for (const k in collections) delete collections[k]; people = []; teams = []; rights.clear(); }
  if (kind === 'big') {
    for (let i = 1; i <= 27; i++) collections[`Project ${String(i).padStart(2, '0')} with a rather long name`] = { files: [] };
    for (let i = 1; i <= 48; i++) people.push({ name: 'Colleague number ' + i, teams: [], connections: [] });
    for (let i = 1; i <= 150; i++) collections.Contracts.files.push(F(`Scanned invoice ${1000 + i}.pdf`, 'ready', i * hour));
  }

  const PARTLY = new Set([key('person', 'Karim', 'Research')]); // some files there are closed to this person
  const ownOf = v => v && { effect: v.set === 'block' ? 'deny' : 'allow', until: v.until, partial: v.set === 'special' };
  function state() {
    const cells = {};
    for (const [k, v] of rights) {
      const [type] = JSON.parse(k);
      if (type === 'team') cells[k] = { result: v.set === 'block' ? 'blocked' : 'read', own: ownOf(v), via: [], blockedBy: [] };
    }
    for (const p of people) for (const c of Object.keys(collections)) {
      const k = key('person', p.name, c), v = rights.get(k);
      const inTeams = set => teams.filter(t => p.teams.includes(t.name) && rights.get(key('team', t.name, c))?.set === set).map(t => t.name);
      const via = inTeams('read'), blockedBy = inTeams('block');
      const result = v?.set === 'block' || blockedBy.length ? 'blocked' : v?.set === 'special' ? 'special' : v || via.length ? (PARTLY.has(k) ? 'some' : 'read') : 'none';
      if (v || via.length || blockedBy.length) cells[k] = { result, own: ownOf(v), via, blockedBy };
    }
    return {
      answering, mcp: 'http://127.0.0.1:8800/mcp', cells, people, backup: null,
      activity: people.length ? [
        { who: 'Amina', what: 'Claude Code searched and read 4 passages', at: now - 14 * min }, { who: 'You', what: 'Gave Rahim access to Contracts until ' + new Date(end(34) - 1).toLocaleDateString('en-GB', { day: 'numeric', month: 'short' }), at: now - 2 * hour },
        { who: 'Karim', what: 'Cline opened the list of documents', at: now - 3 * hour }, { who: 'You', what: 'Added 3 files to HR policies', at: now - dayMs }, { who: 'You', what: 'Switched Tanvir off', at: now - 5 * dayMs },
      ] : [],
      teams: teams.map(t => ({ name: t.name, members: people.filter(p => p.teams.includes(t.name)).map(p => p.name) })),
      collections: Object.entries(collections).map(([name, c]) => ({ name, folder: c.folder, count: c.count || c.files.length, attention: c.files.filter(f => f.state === 'look' || f.state === 'gone').length })),
    };
  }
  const find = fid => { for (const [name, c] of Object.entries(collections)) { const f = c.files.find(x => x.id === fid); if (f) return [f, name, c]; } };
  const readersOf = (coll, f) => {
    if (f.restricted) return [];
    const s = state();
    return s.people.filter(p => !p.off && ['read', 'some'].includes(s.cells[key('person', p.name, coll)]?.result)).map(p => p.name);
  };
  let connections = 0;
  const made = new Map();

  window.MOCK = async (path, body) => {
    const [p, query] = path.split('?'), q = new URLSearchParams(query);
    const fail = m => { throw new Error(m); };
    if (p === 'state') return state();
    if (p === 'files') {
      const all = collections[q.get('collection')]?.files || [], want = (q.get('q') || '').toLowerCase();
      const rows = all.filter(f => f.name.toLowerCase().includes(want));
      return { total: rows.length, rows: rows.slice(0, 100) };
    }
    if (p === 'file' && !body) { const [f, name, c] = find(q.get('id')); return { ...f, collection: name, folder: c.folder, readers: readersOf(name, f) }; }
    if (p === 'search') { const want = q.get('q'); return Object.entries(collections).flatMap(([name, c]) => c.files.filter(f => f.name.toLowerCase().includes(want)).map(f => ({ id: f.id, name: f.name, collection: name }))).slice(0, 8); }
    if (p === 'answering') { answering = body.on; return {}; }
    if (p === 'file') {
      const [f, , c] = find(body.id);
      if (body.action === 'erase') c.files.splice(c.files.indexOf(f), 1);
      else if (body.action === 'remove') { f.before = f.state; f.state = 'removed'; f.note = ''; }
      else if (body.action === 'restore') f.state = f.before || 'ready';
      else if (body.action === 'restrict') f.restricted = true;
      else if (body.action === 'unrestrict') f.restricted = false;
      else { f.state = 'reading'; f.progress = 5; f.note = ''; }
      return {};
    }
    if (p === 'collection') { if (Object.keys(collections).some(n => n.toLowerCase() === body.name.toLowerCase())) fail('A collection with this name exists already.'); collections[body.name] = { files: [] }; return {}; }
    if (p === 'person') { if (people.some(x => x.name.toLowerCase() === body.name.toLowerCase())) fail('This name is taken. Choose another, or find the person on the board.'); people.push({ name: body.name, teams: [], connections: [] }); return {}; }
    if (p === 'team') { if (teams.some(x => x.name.toLowerCase() === body.name.toLowerCase())) fail('A team with this name exists already.'); teams.push({ name: body.name }); return {}; }
    if (p === 'member') { const x = people.find(y => y.name === body.person); x.teams = x.teams.filter(t => t !== body.team); if (body.on) x.teams.push(body.team); return {}; }
    if (p === 'right') {
      const k = key(body.type, body.name, body.collection), before = rights.get(k) || null;
      if (body.set === 'none') rights.delete(k); else rights.set(k, { set: body.set, until: body.until });
      return { undo: { k, before } };
    }
    if (p === 'right/undo') { if (body.before) rights.set(body.k, body.before); else rights.delete(body.k); return {}; }
    if (p === 'person/off') { people.find(x => x.name === body.name).off = body.off; return {}; }
    if (p === 'connect') {
      const x = people.find(y => y.name === body.person), c = { id: 'n' + ++connections, program: body.program };
      x.connections.push(c); made.set(c.id, c);
      setTimeout(() => { c.seen = Date.now(); }, 6000);
      return { id: c.id, token: 'kg_preview0token0not0real0a7q2m9x4' };
    }
    if (p === 'connection') return made.get(q.get('id')) || {};
    if (p === 'disconnect') { people.forEach(x => x.connections = x.connections.filter(c => c.id !== body.id)); return {}; }
    fail('unknown');
  };
  window.MOCK_UPLOAD = async (coll, list) => {
    if ([...list].some(f => f.name.endsWith('.fail'))) throw new Error('The disk is almost full, so nothing was added.');
    for (const file of list) {
      const f = F(file.name, 'reading', 0, { progress: 0 });
      collections[coll].files.unshift(f);
      const t = setInterval(() => { f.progress += 20; if (f.progress >= 100) { f.state = 'ready'; clearInterval(t); } }, 1500);
    }
  };
})();
