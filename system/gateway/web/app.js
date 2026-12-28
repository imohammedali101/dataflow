'use strict';
/* The admin page. All names and texts from the server are placed with textContent, never as markup. */

const $ = (s, el = document) => el.querySelector(s);
const main = $('#main'), layer = $('#layer');
let S = null, programs = [], view = 'home', current = '', filter = '';

function h(tag, props, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v == null || v === false) continue;
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (k === 'class') e.className = v;
    else if (k === 'style') e.style.cssText = v; // a strict content policy allows this, not the attribute
    else if (k in e && typeof v !== 'string') e[k] = v;
    else e.setAttribute(k, v === true ? '' : v);
  }
  e.append(...kids.flat(9).filter(x => x != null && x !== false));
  return e;
}
const SVG = 'http://www.w3.org/2000/svg';
function svg(cls, size, ...shapes) {
  const e = document.createElementNS(SVG, 'svg');
  e.setAttribute('viewBox', '0 0 24 24'); e.setAttribute('width', size); e.setAttribute('height', size);
  e.setAttribute('class', cls); e.setAttribute('aria-hidden', 'true');
  for (const [tag, at] of shapes) {
    const s = document.createElementNS(SVG, tag);
    for (const [k, v] of Object.entries({ fill: 'none', stroke: 'currentColor', 'stroke-width': 2, 'stroke-linecap': 'round', 'stroke-linejoin': 'round', ...at })) s.setAttribute(k, v);
    e.append(s);
  }
  return e;
}
const full = { fill: 'currentColor', stroke: 'none' };
let narrow = '', whom = ''; // what the board is filtered by
const ICON = {
  ready: [['path', { d: 'M4 12.5l5 5L20 6.5' }]],
  reading: [['path', { d: 'M12 3a9 9 0 1 0 9 9' }]],
  waiting: [['circle', { cx: 12, cy: 12, r: 9 }], ['path', { d: 'M12 7v5l3 2' }]],
  look: [['path', { d: 'M12 3l10 18H2z' }], ['path', { d: 'M12 10v5M12 18v.1' }]],
  gone: [['path', { d: 'M4 6h6l2 2h8v11H4z' }], ['path', { d: 'M10 12l4 4M14 12l-4 4' }]],
  removed: [['circle', { cx: 12, cy: 12, r: 9 }], ['path', { d: 'M8 12h8' }]],
  close: [['path', { d: 'M6 6l12 12M18 6L6 18' }]],
  more: [['circle', { cx: 5, cy: 12, r: 2, ...full }], ['circle', { cx: 12, cy: 12, r: 2, ...full }], ['circle', { cx: 19, cy: 12, r: 2, ...full }]],
  home: [['path', { d: 'M4 11l8-7 8 7v9h-5v-6H9v6H4z' }]],
  documents: [['path', { d: 'M6 3h8l4 4v14H6z' }], ['path', { d: 'M14 3v4h4M9 12h6M9 16h6' }]],
  people: [['circle', { cx: 9, cy: 8, r: 3.5 }], ['path', { d: 'M3 20c0-3.5 2.7-6 6-6s6 2.5 6 6M16 5a3.5 3.5 0 0 1 0 7M17 14.5c2.4.6 4 2.6 4 5.5' }]],
  activity: [['path', { d: 'M3 12h4l3-7 4 14 3-7h4' }]],
  care: [['path', { d: 'M12 3l8 3v6c0 5-3.5 8-8 9-4.500-1-8-4-8-9V6z' }], ['path', { d: 'M9 12l2 2 4-4' }]],
  settings: [['path', { d: 'M4 7h10M18 7h2M4 17h2M10 17h10' }], ['circle', { cx: 16, cy: 7, r: 2 }], ['circle', { cx: 8, cy: 17, r: 2 }]],
};
const icon = (n, size = 16) => svg('', size, ...ICON[n]);

/* ---------- talking to the service ---------- */
async function api(path, body) {
  if (window.MOCK) return window.MOCK(path, body);
  const r = await fetch('/api/' + path, {
    method: body === undefined ? 'GET' : 'POST',
    headers: { Authorization: 'Bearer ' + (localStorage.session || ''), ...(body !== undefined && { 'Content-Type': 'application/json' }) },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const x = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(x.error || 'The page could not reach the library. Is it still running?');
  return x;
}
/* Runs an action once, shows what went wrong, and then shows the new state. */
async function act(fn, button) {
  if (button) button.disabled = true;
  try { return await fn(); }
  catch (e) { toast(e.message, null, true); }
  finally { if (button) button.disabled = false; await refresh(); }
}
function toast(text, undo, bad) {
  const t = h('div', { class: 'toast' + (bad ? ' bad' : '') }, text,
    undo && h('button', { class: 'link', onclick: () => { t.remove(); act(undo); } }, 'Undo'));
  $('#toasts').replaceChildren(t);
  setTimeout(() => t.remove(), bad || undo ? 9000 : 4000);
}

/* ---------- panel, dialog, menu ---------- */
let opener = null, closing = null;
function close() {
  if (closing) closing();
  closing = null;
  layer.replaceChildren();
  if (opener?.isConnected) opener.focus(); else if (opener?.dataset?.key) $(`[data-key="${CSS.escape(opener.dataset.key)}"]`)?.focus();
  opener = null;
}
function sheet(kind, title, ...body) {
  const from = layer.firstChild ? opener : document.activeElement;
  if (closing) closing();
  closing = null;
  const box = h('div', { class: kind, role: 'dialog', 'aria-modal': 'true', 'aria-label': title },
    h('div', { class: 'title-row' }, h('h2', null, title), h('button', { class: 'x', 'aria-label': 'Close', onclick: close }, icon('close', 20))),
    body);
  layer.replaceChildren(h('div', { class: 'veil', onclick: close }), box);
  opener = from;
  (box.querySelector('[autofocus]') || box.querySelector('.x')).focus();
  return box;
}
function menu(anchor, note, items) {
  const r = anchor.getBoundingClientRect();
  const box = h('div', { class: 'menu', role: 'dialog', 'aria-label': note }, h('p', null, note), items);
  layer.replaceChildren(h('div', { class: 'veil clear', onclick: close }), box);
  opener = anchor;
  box.style.left = Math.max(8, Math.min(r.left, innerWidth - box.offsetWidth - 8)) + 'px';
  box.style.top = (r.bottom + box.offsetHeight > innerHeight - 8 ? Math.max(8, r.top - box.offsetHeight) : r.bottom) + 'px';
  box.querySelector('button')?.focus();
}
addEventListener('keydown', e => {
  const box = layer.lastElementChild;
  if (!box) return;
  if (e.key === 'Escape') { e.preventDefault(); close(); }
  if (e.key !== 'Tab') return;
  const f = [...box.querySelectorAll('button,input,select,a[href]')].filter(x => !x.disabled);
  const first = f[0], last = f.at(-1);
  if (e.shiftKey && (document.activeElement === first || !box.contains(document.activeElement))) { e.preventDefault(); last.focus(); }
  else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
});

/* ---------- small helpers ---------- */
const names = list => list.length < 2 ? list.join('') : list.slice(0, -1).join(', ') + ' and ' + list.at(-1);
const day = ms => new Date(ms).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', ...(new Date(ms).getFullYear() !== new Date().getFullYear() && { year: 'numeric' }) });
function ago(ms) {
  if (!ms) return '';
  const m = Math.round((Date.now() - ms) / 60000);
  if (m < 1) return 'just now';
  if (m < 60) return m + ' min ago';
  if (m < 24 * 60) return Math.round(m / 60) + ' h ago';
  return day(ms);
}
/* An end date is the last day; the right ends at the end of that day in the time of this computer. */
const endOfDay = d => { const [y, m, dd] = d.split('-').map(Number); return new Date(y, m - 1, dd + 1).getTime(); };
const lastDay = ms => day(ms - 1);
const cellKey = (type, name, coll) => JSON.stringify([type, name, coll]);
const cellOf = (type, name, coll) => S.cells[cellKey(type, name, coll)] || { result: 'none', via: [], blockedBy: [] };
const shape = c => c.result === 'read' && !c.own ? 'team' : c.result;
const isOff = (type, name) => type === 'person' && S.people.find(p => p.name === name)?.off;
function sentence(type, name, coll, c = cellOf(type, name, coll)) {
  const who = type === 'team' ? `Everyone in ${name}` : name;
  const till = c.own?.until ? `, until ${lastDay(c.own.until)}` : '';
  if (isOff(type, name)) return `${name} is switched off and can read nothing, ${coll} included.`;
  switch (c.result) {
    case 'read': return c.own ? `${who} can read ${coll}${till}${c.via.length ? `, also through ${names(c.via)}` : ''}.` : `${who} can read ${coll} through ${names(c.via)}.`;
    case 'some': return `${who} can read some files in ${coll}, not all.`;
    case 'blocked': return c.own?.effect === 'deny' ? `${who} is blocked from ${coll}. A block wins over every right.` : `${who} is blocked from ${coll} by the team ${names(c.blockedBy)}.`;
    case 'special': return `${who} has a limited right on ${coll}, set with the kg command.`;
    default: return `${who} cannot read ${coll}.`;
  }
}

const head = (title, line, ...tools) => h('div', { class: 'head' }, h('div', null, h('h1', null, title), line ? h('p', null, line) : null), tools.length ? h('div', { class: 'tools' }, tools) : null);
const goDocs = name => { current = name; filter = ''; if (location.hash === '#documents') refresh(); else location.hash = 'documents'; };

/* ---------- home ---------- */
function home() {
  const files = S.collections.reduce((n, c) => n + c.count, 0);
  const connected = S.people.reduce((n, p) => n + p.connections.length, 0);
  const granted = Object.values(S.cells).some(c => c.result === 'read' || c.result === 'some');
  const steps = [
    ['Add documents', 'Make a collection, for example Contracts, and drop files into it.', files > 0, () => { location.hash = 'documents'; }, 'Add documents'],
    ['Add a person', 'A colleague, or one of your own AI programs.', S.people.length > 0, () => add('person'), 'Add person'],
    ['Give access', 'Choose which collections each person may read.', granted, () => { location.hash = 'people'; }, 'Give access'],
    ['Connect an AI', 'Copy a few lines into their AI program.', connected > 0, () => { S.people.length ? connect(S.people[0].name) : add('person'); }, 'Connect an AI']];
  const todo = steps.filter(x => !x[2]).length;
  const needs = [
    ...S.collections.filter(c => c.attention).map(c => [`${c.attention} ${c.attention === 1 ? 'file needs' : 'files need'} a look in ${c.name}`, 'They could not be read fully, or have left their folder.', 'Show files', () => goDocs(c.name)]),
    ...S.people.filter(p => !p.off && !p.connections.length).map(p => [`${p.name} has no AI connected`, 'They have nothing to ask with yet.', 'Connect', () => connect(p.name)]),
    ...(!S.backup && files ? [['No backup yet', 'If this laptop fails, the library is lost.', 'Back up', () => { location.hash = 'care'; }]] : [])];
  return h('div', { class: 'page' },
    head('Home', todo ? 'Four steps and your AI can answer from your documents.' : 'What needs you, at a glance.'),
    todo ? h('ol', { class: 'list' }, steps.map(([title, text, done, go, label], i) => h('li', null,
      h('span', { class: 'badge' + (done ? ' done' : ''), 'aria-hidden': 'true' }, done ? icon('ready') : String(i + 1)),
      h('div', { class: 'grow' }, h('h3', null, title, done ? h('span', { class: 'sr' }, ', done') : null), h('p', { class: 'muted' }, text)),
      done ? h('span', { class: 'muted' }, 'Done') : h('button', { class: 'btn' + (steps.findIndex(x => !x[2]) === i ? ' go' : ''), onclick: go }, label))))
    : [h('dl', { class: 'facts' }, [['Documents', files.toLocaleString('en')], ['People', S.people.filter(p => !p.off).length], ['AI programs connected', connected], ['Last backup', S.backup ? ago(S.backup) : 'Never']]
        .map(([k, v]) => h('div', null, h('dt', null, k), h('dd', null, String(v))))),
      h('section', { class: 'block' }, h('h2', null, 'Needs you'),
        needs.length ? h('ul', { class: 'list' }, needs.map(([title, text, label, go]) => h('li', null, h('span', { class: 'badge amber', 'aria-hidden': 'true' }, icon('look')),
          h('div', { class: 'grow' }, h('h3', null, title), h('p', { class: 'muted' }, text)), h('button', { class: 'btn', onclick: go }, label))))
        : h('p', { class: 'muted' }, 'Nothing. Everything is in order.')),
      h('section', { class: 'block' }, h('h2', null, 'Latest'), activityTable(S.activity.slice(0, 4)))]);
}
const activityTable = rows => rows.length ? h('table', { class: 'table' }, h('thead', null, h('tr', null, h('th', null, 'Who'), h('th', null, 'What happened'), h('th', null, 'When'))),
  h('tbody', null, rows.map(r => h('tr', null, h('td', null, h('b', null, r.who)), h('td', null, r.what), h('td', { class: 'muted' }, ago(r.at)))))) : h('p', { class: 'muted' }, 'Nothing yet.');

/* ---------- activity, care, settings ---------- */
const activity = () => h('div', { class: 'page' }, head('Activity', 'Who used the library and what changed. Questions themselves are not recorded.'), activityTable(S.activity));
const soon = () => toast('Not connected in this preview');
const rowsOf = items => h('ul', { class: 'list' }, items.map(([title, text, ...buttons]) => h('li', null, h('div', { class: 'grow' }, h('h3', null, title), h('p', { class: 'muted' }, text)), buttons.map(([label, cls]) => h('button', { class: 'btn' + (cls ? ' ' + cls : ''), onclick: soon }, label)))));
const care = () => h('div', { class: 'page' }, head('Care', 'Keep the library safe and running.'),
  rowsOf([
    ['Backup', S.backup ? 'Last backup ' + ago(S.backup) + '.' : 'No backup yet. Choose a folder on another disk.', ['Back up now', 'go'], ['Restore a backup']],
    ['Health', 'Checks every part and says in plain words what is wrong and how to fix it.', ['Check everything']],
    ['Updates', 'A new version is tried on a copy of your data first.', ['Update'], ['Go back to the earlier version']],
    ['System', 'Restarting keeps everything. After shutting down, use Open Library to start again.', ['Restart'], ['Shut down', 'bad']],
    ['Technical logs', 'For somebody who is helping you with a problem.', ['Show logs']]]));
const settings = () => h('div', { class: 'page' }, head('Settings', 'Things you set once.'),
  rowsOf([
    ['Library folder', 'Where dropped files are kept on this computer.', ['Change folder']],
    ['Other folders', 'Folders elsewhere on this computer that are watched.', ['Add a folder']],
    ['Translation words', 'Your own Bangla and English terms, used when a question is translated.', ['Edit words']],
    ['Password', 'For signing in to this page.', ['Change password']],
    ['Address for AI programs', S.mcp, ['Change port']]]));

/* ---------- search ---------- */
function search() {
  const input = h('input', { type: 'search', autofocus: true, placeholder: 'Find a document, person or collection', 'aria-label': 'Search' });
  const hits = h('ul', { class: 'hits' });
  const pages = [['Home', 'home'], ['Documents', 'documents'], ['People', 'people'], ['Activity', 'activity'], ['Back up or restore', 'care'], ['Settings', 'settings']];
  let latest = 0;
  const show = async () => {
    const q = input.value.trim().toLowerCase(), mine = ++latest;
    const found = q ? await api('search?q=' + encodeURIComponent(q)).catch(() => []) : [];
    if (mine !== latest) return;
    const has = t => t.toLowerCase().includes(q);
    const list = [
      ...pages.filter(([t]) => !q || has(t)).map(([t, to]) => [t, 'Screen', () => { close(); location.hash = to; }]),
      ...(q ? S.people.filter(p => has(p.name)).map(p => [p.name, 'Person', () => personPanel(p.name)]) : []),
      ...(q ? S.collections.filter(c => has(c.name)).map(c => [c.name, 'Collection', () => { close(); goDocs(c.name); }]) : []),
      ...found.map(f => [f.name, 'In ' + f.collection, () => filePanel(f.id)]),
    ].slice(0, 12);
    hits.replaceChildren(...list.map(([t, kind, go]) => h('li', null, h('button', { onclick: go }, t, h('span', null, kind)))));
    if (!list.length) hits.append(h('li', { class: 'muted' }, 'Nothing has this name.'));
  };
  input.addEventListener('input', show);
  input.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); hits.querySelector('button')?.click(); } }); // or the same press would close what it opens
  sheet('modal', 'Search', h('div', { class: 'search' }, input, hits));
  show();
}
$('#find').addEventListener('click', search);
addEventListener('keydown', e => { if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); search(); } });
$('#stop').addEventListener('click', () => {
  const stop = S.answering;
  if (!stop) return act(async () => { await api('answering', { on: true }); toast('Answers resumed'); });
  const go = h('button', { class: 'btn bad', autofocus: true }, 'Stop answers');
  go.onclick = () => act(async () => { await api('answering', { on: false }); close(); toast('All answers are stopped'); }, go);
  sheet('modal', 'Stop all answers?', h('p', null, 'No AI gets anything from the library until you resume. Nothing is lost.'), h('div', { class: 'field sec' }, go, h('button', { class: 'btn', onclick: close }, 'Cancel')));
});

/* ---------- documents ---------- */
const STATE = { ready: 'Ready', reading: 'Reading', waiting: 'Waiting', look: 'Needs a look', gone: 'No longer in the folder', removed: 'Removed' };
let files = { total: 0, rows: [] }, dragging = 0;

function library() {
  if (!S.collections.length) {
    return h('div', { class: 'page' }, head('Documents', 'The files your AI can be asked about.'), h('div', { class: 'empty' },
      h('h2', null, 'No documents yet'),
      h('p', null, 'A collection is a group of files that the same people may read, for example Contracts. Make one, then drop files into it.'),
      h('button', { class: 'btn go', onclick: newCollection }, 'New collection')));
  }
  const col = S.collections.find(c => c.name === current) || S.collections[0];
  current = col.name;
  const teamsWith = S.teams.filter(t => cellOf('team', t.name, col.name).result === 'read').map(t => t.name);
  const inTeam = p => p.teams.some(t => teamsWith.includes(t));
  const active = S.people.filter(p => !p.off);
  const readers = [...teamsWith, ...active.filter(p => !inTeam(p) && cellOf('person', p.name, col.name).result === 'read').map(p => p.name)];
  const partly = active.filter(p => ['some', 'special'].includes(cellOf('person', p.name, col.name).result)).map(p => p.name);
  const few = list => list.length > 6 ? `${list.slice(0, 6).join(', ')} and ${list.length - 6} more` : names(list);
  const who = [readers.length ? `Read by ${few(readers)}.` : '', partly.length ? `${readers.length ? 'In part also by' : 'Read in part by'} ${few(partly)}.` : ''].filter(Boolean).join(' ') || 'Nobody can read this yet.';
  const rail = h('aside', { class: 'rail' },
    h('h2', { class: 'sr' }, 'Collections'),
    h('ul', null, S.collections.map(c => h('li', null, h('button', {
      'data-key': 'col:' + c.name, 'aria-current': c.name === col.name, onclick: () => { current = c.name; filter = ''; refresh(); }
    }, h('span', { class: 'name' }, c.name), c.attention ? h('span', { class: 'flag', title: c.attention + ' need a look' }, h('span', { class: 'sr' }, c.attention + ' need a look')) : null,
      h('span', { class: 'count' }, c.count.toLocaleString('en')))))),
    h('div', { class: 'new' }, h('button', { class: 'link', 'data-key': 'newcol', onclick: newCollection }, 'New collection'), h('button', { class: 'link', onclick: soon }, 'Add a folder from this computer')));

  const picker = h('input', { type: 'file', multiple: true, hidden: true, onchange: e => upload(col.name, e.target.files) });
  const search = h('input', { type: 'search', 'data-key': 'filter', placeholder: 'Find a file', 'aria-label': 'Find a file in ' + col.name, value: filter,
    oninput: e => { filter = e.target.value; refresh(); } });
  const pane = h('div', { class: 'pane' },
    h('div', { class: 'head' },
      h('div', null,
        h('h2', null, col.name),
        h('p', null, who + ' ', h('a', { href: '#people' }, readers.length || partly.length ? 'Change access' : 'Give access')),
        col.folder ? h('p', { class: 'small' }, 'These files come from ' + col.folder + '. Add or delete them there.') : null),
      h('div', { class: 'tools' }, col.count > 8 || filter ? search : null,
        col.folder ? null : h('button', { class: 'btn go', 'data-key': 'add', onclick: () => picker.click() }, 'Add files'), picker)),
    fileList(col, () => picker.click()));
  if (!col.folder) {
    const overlay = h('div', { class: 'drop' }, 'Drop to add to ' + col.name);
    const has = e => e.dataTransfer.types.includes('Files');
    pane.addEventListener('dragenter', e => { if (!has(e)) return; e.preventDefault(); dragging++; pane.append(overlay); });
    pane.addEventListener('dragover', e => { if (has(e)) e.preventDefault(); });
    pane.addEventListener('dragleave', () => { if (--dragging <= 0) { dragging = 0; overlay.remove(); } });
    pane.addEventListener('drop', e => { e.preventDefault(); dragging = 0; overlay.remove(); upload(col.name, e.dataTransfer.files); });
  }
  return h('div', { class: 'page wide' }, head('Documents', 'The files your AI can be asked about.'), h('div', { class: 'docs' }, rail, pane));
}
function fileList(col, pick) {
  if (!files.rows.length) {
    if (filter) return h('p', null, `No file name contains “${filter}”.`);
    return h('div', { class: 'empty' }, h('h2', null, 'No files yet'),
      h('p', null, col.folder ? 'Put files into the folder and they appear here.' : 'Drop files anywhere here. PDF, Word, Excel, PowerPoint, CSV, text and web pages, up to 200 MB each.'),
      col.folder ? null : h('button', { class: 'btn go', onclick: pick }, 'Add files'));
  }
  return [h('table', { class: 'table files' },
    h('thead', null, h('tr', null, h('th', null, 'Name'), h('th', null, 'Status'), h('th', { class: 'num' }, 'Size'), h('th', { class: 'num' }, 'Added'))),
    h('tbody', null, files.rows.map(f => h('tr', { onclick: () => filePanel(f.id) },
      h('td', null, h('button', { class: 'file', 'data-key': 'file:' + f.id }, h('span', { class: 'kind', 'aria-hidden': 'true' }, kindOf(f.name)), h('span', null, f.name))),
      h('td', { class: 'state' }, status(f)),
      h('td', { class: 'num' }, size(f.size)),
      h('td', { class: 'num' }, ago(f.added)))))),
    files.total > files.rows.length ? h('p', { class: 'muted' }, `Showing ${files.rows.length} of ${files.total.toLocaleString('en')} files. Type a name to find another.`) : null];
}
const kindOf = name => (name.includes('.') ? name.split('.').pop() : '').slice(0, 4).toUpperCase();
const size = b => !b ? '' : b < 1024 * 1024 ? Math.max(1, Math.round(b / 1024)) + ' KB' : (b / 1048576).toFixed(1) + ' MB';
function status(f) {
  return h('div', { class: 'status ' + f.state }, icon(f.state),
    h('div', null, h('b', null, STATE[f.state]), f.note ? h('div', { class: 'small' }, f.note) : null,
      f.state === 'reading' && f.progress != null ? h('div', { class: 'bar', role: 'progressbar', 'aria-valuenow': f.progress, 'aria-valuemin': 0, 'aria-valuemax': 100 }, h('i', { style: `width:${f.progress}%` })) : null));
}
async function filePanel(id) {
  const f = await act(() => api('file?id=' + encodeURIComponent(id)));
  if (!f) return;
  const run = (action, text, undo) => e => act(async () => {
    await api('file', { id, action });
    close(); toast(text, undo && (() => api('file', { id, action: undo })));
  }, e.target);
  const erase = () => {
    const typed = h('input', { type: 'text', autofocus: true, 'aria-label': 'Type the file name to confirm', oninput: e => go.disabled = e.target.value.trim() !== f.name });
    const go = h('button', { class: 'btn bad', disabled: true }, 'Erase for good');
    go.onclick = () => act(async () => { await api('file', { id, action: 'erase', confirm: f.name }); close(); toast('Erased'); }, go);
    sheet('modal', 'Erase for good', h('p', null, 'The text and the stored copy are erased, and this cannot be undone. ', f.folder ? 'The file in ' + f.folder + ' is only read, so delete it there yourself.' : 'The file in your library folder is deleted too.', ' Older backups still contain it.'),
      h('p', { class: 'sec' }, 'Type the file name to confirm: ', h('b', null, f.name)), h('div', { class: 'field' }, typed, go));
  };
  const removed = f.state === 'removed';
  sheet('panel', f.name,
    status(f),
    h('dl', { class: 'meta' }, h('dt', null, 'Collection'), h('dd', null, f.collection), h('dt', null, 'Added'), h('dd', null, ago(f.added)), h('dt', null, 'Size'), h('dd', null, size(f.size))),
    f.state === 'look' ? h('div', { class: 'sec' }, h('div', { class: 'field' },
      f.approvable ? h('button', { class: 'btn go', onclick: run('accept', 'Accepted. It can be found as soon as it has been read again.') }, 'Accept') : null,
      h('button', { class: 'btn', onclick: run('retry', 'It will be read again') }, 'Read again'))) : null,
    h('div', { class: 'sec' }, h('h3', null, 'Who can read it'),
      removed ? h('p', null, 'Nobody. It has been removed.') : f.readers.length ? h('p', null, names(f.readers) + '.') : h('p', null, 'Nobody yet.'),
      removed ? null : h('div', { class: 'field' }, h('select', { 'aria-label': 'Person to give just this file' }, h('option', null, 'Give one person just this file'), S.people.filter(p => !p.off && !f.readers.includes(p.name)).map(p => h('option', null, p.name))), h('button', { class: 'btn', onclick: soon }, 'Give')),
      removed ? null : f.restricted
        ? [h('p', { class: 'muted small' }, 'Only for chosen people: rights on the collection do not count for this file.'), h('button', { class: 'btn', onclick: run('unrestrict', 'The collection’s readers can read it again', 'restrict') }, 'Let the collection’s readers in again')]
        : h('button', { class: 'btn', onclick: run('restrict', 'Closed to everyone without a right on this very file', 'unrestrict') }, 'Close to the collection’s readers')),
    removed ? null : h('div', { class: 'sec' }, h('h3', null, 'Protect a part'), h('p', { class: 'muted small' }, 'Give some pages, a sheet or a passage their own readers. You see what gets hidden before anything changes.'), h('button', { class: 'btn', onclick: soon }, 'Choose a part')),
    f.copies?.length ? h('div', { class: 'sec' }, h('h3', null, 'The same content is also in'), h('ul', null, f.copies.map(c => h('li', null, c))), h('p', { class: 'muted small' }, 'Closing or removing this file does not close those.')) : null,
    h('div', { class: 'sec' }, h('h3', null, removed ? 'Removed' : 'Take it away'),
      removed ? h('div', { class: 'field' }, h('button', { class: 'btn go', onclick: run('restore', 'Brought back') }, 'Bring back'), h('button', { class: 'btn bad', onclick: erase }, 'Erase for good'))
        : [h('p', { class: 'muted small' }, 'No AI finds it any more. The file itself stays in your folder.'), h('button', { class: 'btn', onclick: run('remove', 'Removed', 'restore') }, 'Remove')]));
}
function newCollection() {
  const input = h('input', { type: 'text', autofocus: true, maxlength: 80, 'aria-label': 'Name of the collection', placeholder: 'For example, Contracts' });
  const err = h('p', { class: 'error', role: 'alert' });
  sheet('modal', 'New collection', h('form', { onsubmit: async e => {
    e.preventDefault(); const name = input.value.trim(); if (!name) return input.focus();
    try { await api('collection', { name }); close(); goDocs(name); }
    catch (x) { err.textContent = x.message; }
  } }, h('p', { class: 'muted' }, 'Nobody can read a new collection until you give them the right.'), h('div', { class: 'field sec' }, input, h('button', { class: 'btn go' }, 'Make collection')), err));
}
async function upload(coll, list) {
  const n = list.length;
  if (!n) return;
  const first = list[0].name;
  await act(async () => { await window.MOCK_UPLOAD(coll, list); toast(n === 1 ? 'Added ' + first : `Added ${n} files`); });
}

/* ---------- people: who reads what ---------- */
function chip(type, name, c) {
  const k = shape(c);
  if (k === 'none') return h('span', { class: 'chip none', 'aria-hidden': 'true' }, h('span', { class: 'plus' }, '+'), h('span', { class: 'word' }, 'Give access'));
  const text = k === 'team' ? (c.via.length > 1 ? `Via ${c.via.length} teams` : c.via[0].length > 13 ? 'Via team' : 'Via ' + c.via[0]) : { read: 'Reads', some: 'Some files', special: 'Limited', blocked: 'Blocked' }[k];
  if (isOff(type, name) && k !== 'blocked') return h('span', { class: 'chip paused', 'aria-hidden': 'true' }, h('span', null, 'Paused'));
  return h('span', { class: 'chip ' + k, 'aria-hidden': 'true' }, h('span', null, text));
}
const initials = n => n.split(/\s+/).filter(Boolean).slice(0, 2).map(w => Array.from(w)[0]).join('').toUpperCase();
function people() {
  if (!S.people.length && !S.teams.length) {
    return h('div', { class: 'page' }, head('People', 'Who may read what, and which AI they use.'), h('div', { class: 'empty' },
      h('h2', null, 'No people yet'),
      h('p', null, 'Add yourself or a colleague. Then choose what they may read and connect their AI.'),
      h('button', { class: 'btn go', 'data-key': 'addperson', onclick: () => add('person') }, 'Add person')));
  }
  const has = (text, q) => text.toLowerCase().includes(q.trim().toLowerCase());
  const cols = S.collections.filter(c => has(c.name, narrow)), shown = S.people.filter(p => has(p.name, whom));
  const find = (label, value, set, key) => h('input', { type: 'search', 'data-key': key, placeholder: label, 'aria-label': label, value, oninput: e => { set(e.target.value); refresh(); } });
  const group = label => h('tr', { class: 'group' }, h('th', { scope: 'colgroup' }, label), h('td', { class: 'group-fill', colspan: cols.length + 1 }));
  const light = i => e => {
    const table = e.currentTarget.closest('table');
    table.querySelectorAll('.lit').forEach(x => x.classList.remove('lit'));
    table.querySelectorAll(`tr:not(.group) > :nth-child(${i + 2})`).forEach(x => x.classList.add('lit'));
  };
  const row = (type, x, sub, ai) => h('tr', { class: x.off ? 'off' : null },
    h('th', { scope: 'row' }, h('div', { class: 'who' }, h('span', { class: 'av ' + type, 'aria-hidden': 'true' }, initials(x.name)),
      h('div', null, h('button', { 'data-key': type + ':' + x.name, onclick: () => type === 'team' ? teamPanel(x.name) : personPanel(x.name) }, x.name), h('span', { class: 'sub' }, sub)))),
    cols.map((c, i) => {
      const cell = cellOf(type, x.name, c.name), say = sentence(type, x.name, c.name, cell), open = e => cellMenu(e.currentTarget, type, x.name, c.name);
      return h('td', null, h('button', {
        class: 'cell', 'data-key': cellKey(type, x.name, c.name), 'aria-label': say, title: say,
        onclick: e => cellClick(e.currentTarget, type, x.name, c.name),
        oncontextmenu: e => { e.preventDefault(); open(e); },
        onfocus: light(i), onmouseenter: light(i), onkeydown: arrows,
      }, chip(type, x.name, cell), cell.own?.until ? h('small', null, 'to ' + lastDay(cell.own.until)) : shape(cell) === 'team' && cell.via.length === 1 && cell.via[0].length > 13 ? h('small', null, cell.via[0]) : null),
      h('button', { class: 'more', tabindex: -1, 'aria-label': `More choices for ${x.name} and ${c.name}`, title: 'End date, block and more', onclick: open }, icon('more', 16)));
    }),
    h('td', { class: 'ai' }, ai));
  const aiCell = p => {
    if (p.off) return h('span', { class: 'muted' }, 'Switched off');
    const last = Math.max(0, ...p.connections.map(c => c.seen || 0));
    if (p.connections.length) return [h('button', { class: 'link', 'data-key': 'ai:' + p.name, onclick: () => personPanel(p.name) },
      p.connections.length === 1 ? p.connections[0].program : p.connections.length + ' programs'), h('div', { class: 'muted' }, last ? 'used ' + ago(last) : 'never used')];
    return h('button', { class: 'btn', 'data-key': 'ai:' + p.name, onclick: () => connect(p.name) }, 'Connect an AI');
  };
  return h('div', { class: 'page wide' },
    head('People', 'Click a cell to give or take back access. The three dots set an end date or a block.',
      S.people.length > 8 || whom ? find('Find a person', whom, v => whom = v, 'whom') : null, S.collections.length > 8 || narrow ? find('Find a collection', narrow, v => narrow = v, 'narrow') : null,
      h('button', { class: 'btn', 'data-key': 'addteam', onclick: () => add('team') }, 'Add team'), h('button', { class: 'btn go', 'data-key': 'addperson', onclick: () => add('person') }, 'Add person')),
    h('div', { class: 'board-wrap' }, h('table', { class: 'board' },
      h('thead', null, h('tr', null, h('th', { scope: 'col' }, 'Name'), cols.map(c => h('th', { scope: 'col' }, c.name)), h('th', { scope: 'col' }, 'Their AI'))),
      S.teams.length ? h('tbody', null, group('Teams'), S.teams.map(t => row('team', t, t.members.length ? names(t.members) : 'No members', ''))) : null,
      shown.length ? h('tbody', null, group('People'), shown.map(p => row('person', p, [p.teams.join(', '), p.until ? (p.teams.length ? 'access' : 'Access') + ' ends ' + lastDay(p.until) : ''].filter(Boolean).join('. '), aiCell(p)))) : null)));
}
function arrows(e) {
  if (e.key === 'F10' && e.shiftKey || e.key === 'ContextMenu') { e.preventDefault(); return e.currentTarget.dispatchEvent(new MouseEvent('contextmenu', { bubbles: true })); }
  const d = { ArrowLeft: [0, -1], ArrowRight: [0, 1], ArrowUp: [-1, 0], ArrowDown: [1, 0] }[e.key];
  if (!d) return;
  e.preventDefault();
  const rows = [...e.currentTarget.closest('table').querySelectorAll('tbody tr:not(.group)')];
  const tr = e.currentTarget.closest('tr'), col = [...tr.querySelectorAll('.cell')].indexOf(e.currentTarget);
  rows[rows.indexOf(tr) + d[0]]?.querySelectorAll('.cell')[col + d[1]]?.focus();
}
async function setRight(type, name, coll, set, until) {
  const r = await api('right', { type, name, collection: coll, set, until });
  close();
  await refresh();
  toast(sentence(type, name, coll), () => api('right/undo', r.undo)); // what is true now, not what was asked for
}
function cellClick(anchor, type, name, coll) {
  const c = cellOf(type, name, coll);
  if (!c.own && c.result === 'none') act(() => setRight(type, name, coll, 'read'));
  else if (c.own?.effect === 'allow' && c.result === 'read' && !c.own.partial && !c.via.length) act(() => setRight(type, name, coll, 'none'));
  else cellMenu(anchor, type, name, coll);
}
function cellMenu(anchor, type, name, coll) {
  const c = cellOf(type, name, coll), own = c.own, denied = own?.effect === 'deny';
  const item = (label, set, cls) => h('button', { class: cls, onclick: () => act(() => setRight(type, name, coll, set)) }, label);
  const team = (t, why) => h('button', { onclick: () => { close(); teamPanel(t); } }, `Change the team ${t}${why}`);
  const date = h('input', { type: 'date', 'aria-label': 'Last day of the right', min: new Date().toLocaleDateString('sv') });
  menu(anchor, sentence(type, name, coll, c), [
    denied ? [item('Lift the block', 'none'), item('Lift the block and allow reading', 'read')]
      : own?.partial ? [item('Allow reading', 'read'), item('Remove the partial right', 'none')]
      : own ? item(c.via.length ? `Take away their own right (still reads through ${names(c.via)})` : 'Take the right away', 'none')
      : item(c.via.length ? `Give ${name} a right of their own` : 'Allow reading', 'read'),
    c.via.map(t => team(t, '')), c.blockedBy.map(t => team(t, ', which blocks this')),
    denied ? null : h('form', { class: 'dated', onsubmit: e => { e.preventDefault(); if (date.value) act(() => setRight(type, name, coll, 'read', endOfDay(date.value))); else date.focus(); } }, date, h('button', { class: 'btn' }, 'Allow until')),
    denied ? null : item(`Block ${name} from ${coll}`, 'block', 'bad')]);
}
function add(kind) {
  const input = h('input', { type: 'text', autofocus: true, maxlength: 60, 'aria-label': 'Name', placeholder: kind === 'team' ? 'For example, Finance team' : 'For example, Amina' });
  const err = h('p', { class: 'error', role: 'alert' });
  sheet('modal', kind === 'team' ? 'Add team' : 'Add person', h('form', { onsubmit: async e => {
    e.preventDefault(); const name = input.value.trim(); if (!name) return input.focus();
    try { await api(kind, { name }); close(); await refresh(); (kind === 'team' ? teamPanel : personPanel)(name); }
    catch (x) { err.textContent = x.message; }
  } }, h('p', { class: 'muted' }, kind === 'team' ? 'Rights given to a team count for everyone in it.' : 'A person can be a colleague, or one of your own AI programs. They start with no access.'),
    h('div', { class: 'field sec' }, input, h('button', { class: 'btn go' }, kind === 'team' ? 'Add team' : 'Add person')), err));
}
function membership(box, team, person) {
  return act(async () => {
    try { await api('member', { team, person, on: box.checked }); await refresh(); return true; }
    catch (e) { box.checked = !box.checked; throw e; }
  });
}
function teamPanel(name) {
  const t = S.teams.find(x => x.name === name);
  if (!t) return;
  sheet('panel', name, h('p', { class: 'muted' }, 'Rights given to this team count for everyone ticked here.'),
    h('ul', { class: 'rows sec' }, S.people.map(p => h('li', null, h('label', null, h('input', { type: 'checkbox', checked: t.members.includes(p.name),
      onchange: e => membership(e.target, name, p.name) }), ' ' + p.name)))));
}
function personPanel(name) {
  const p = S.people.find(x => x.name === name);
  if (!p) return;
  const reach = isOff('person', name) ? [] : S.collections.map(c => [c, cellOf('person', name, c.name)]).filter(([, c]) => ['read', 'some', 'special'].includes(c.result));
  const again = () => personPanel(name);
  const off = e => act(async () => { await api('person/off', { name, off: !p.off }); close(); toast(p.off ? `${name} is switched on again` : `${name} is switched off. Their AI gets nothing.`, () => api('person/off', { name, off: p.off })); }, e.target);
  sheet('panel', name,
    p.off ? h('p', { class: 'error' }, 'Switched off. Their AI gets nothing.') : p.until ? h('p', null, 'Access ends ' + lastDay(p.until) + '.') : null,
    h('div', { class: 'sec' }, h('h3', null, 'What their AI can see'),
      p.off || !reach.length ? h('p', { class: 'muted' }, p.off ? 'Nothing.' : 'Nothing yet. Give a right on the People board.') :
        h('ul', { class: 'rows' }, reach.map(([c, cell]) => h('li', null, h('div', null, h('b', null, c.name), h('div', { class: 'muted small' },
          cell.result === 'some' ? 'Some files' : cell.result === 'special' ? 'Limited' : !cell.own ? 'Through ' + names(cell.via) : c.count.toLocaleString('en') + (c.count === 1 ? ' file' : ' files'))))))),
    h('div', { class: 'sec' }, h('h3', null, 'Connected AI programs'),
      p.connections.length ? h('ul', { class: 'rows' }, p.connections.map(c => h('li', null, h('div', null, h('b', null, c.program), h('div', { class: 'muted small' }, c.seen ? 'Last used ' + ago(c.seen) : 'Never used')),
        h('button', { class: 'btn', onclick: e => act(async () => { await api('disconnect', { id: c.id }); toast(c.program + ' disconnected'); await refresh(); again(); }, e.target) }, 'Disconnect')))) : h('p', { class: 'muted' }, 'None yet.'),
      p.off ? null : h('button', { class: 'btn go', onclick: () => connect(name) }, 'Connect an AI')),
    S.teams.length ? h('div', { class: 'sec' }, h('h3', null, 'Teams'), h('ul', null, S.teams.map(t => h('li', null, h('label', null, h('input', { type: 'checkbox', checked: t.members.includes(name),
      onchange: e => membership(e.target, t.name, name).then(ok => { if (ok) { again(); } }) }), ' ' + t.name))))) : null,
    h('div', { class: 'sec' }, h('button', { class: p.off ? 'btn go' : 'btn bad', onclick: off }, p.off ? 'Switch on' : 'Switch off')));
}

/* ---------- connect an AI ---------- */
function connect(person) {
  sheet('modal', 'Connect an AI for ' + person,
    h('p', { class: 'muted' }, 'Which program do they use? It must run on this computer.'),
    h('ul', { class: 'programs sec' }, programs.map(g => h('li', null, h('button', { onclick: () => steps(person, g) }, h('b', null, g.name), h('span', { class: 'muted' }, g.models))))),
    h('p', { class: 'muted small sec' }, 'The ChatGPT and DeepSeek websites cannot connect: they run on the internet and cannot reach this computer. For GPT use Codex or Copilot, for DeepSeek use Cline.'));
}
async function steps(person, g) {
  const r = await act(() => api('connect', { person, program: g.name }));
  if (!r) return;
  const fill = t => t.replaceAll('{url}', S.mcp).replaceAll('{token}', r.token);
  const wait = h('div', { class: 'wait', role: 'status' }, icon('waiting', 20), `Waiting for ${g.name} to make contact`);
  const box = sheet('modal', `${g.name} for ${person}`,
    h('ol', { class: 'steps' }, g.steps.map(s => h('li', null, h('div', null, h('p', null, s.text),
      s.code ? [h('pre', { tabindex: 0 }, fill(s.code)), h('button', { class: 'btn', onclick: async e => {
        await navigator.clipboard.writeText(fill(s.code)).then(() => e.target.textContent = 'Copied', () => toast('Select the text and press Ctrl+C', null, true));
      } }, 'Copy')] : null)))),
    wait,
    h('p', null, h('button', { class: 'link', onclick: () => connect(person) }, 'Choose another program')),
    h('p', { class: 'muted small sec' }, 'The secret in this text is shown only now. ',
      g.cloud ? `What ${g.name} reads from your library is sent to the company that runs its model.` : 'With a model that runs on this computer, nothing leaves it.'));
  const timer = setInterval(async () => {
    const s = await api('connection?id=' + encodeURIComponent(r.id)).catch(() => null);
    if (s?.seen && box.isConnected) { clearInterval(timer); wait.className = 'wait done'; wait.replaceChildren(icon('ready', 20), `Connected. ${g.name} has made contact.`); refresh(); }
  }, 2000);
  closing = () => clearInterval(timer);
}

/* ---------- drawing ---------- */
const VIEWS = { home: ['Home', home], documents: ['Documents', library], people: ['People', people], activity: ['Activity', activity], care: ['Care', care], settings: ['Settings', settings] };
let drawn = '';
async function refresh() {
  try {
    S = await api('state');
    if (view === 'documents' && S.collections.length) {
      const col = S.collections.find(c => c.name === current) || S.collections[0];
      current = col.name;
      files = await api(`files?collection=${encodeURIComponent(col.name)}&q=${encodeURIComponent(filter)}`);
    }
  } catch (e) { toast(e.message, null, true); return; }
  const now = JSON.stringify([view, current, filter, narrow, whom, S, view === 'documents' ? files : 0, Math.floor(Date.now() / 60000)]);
  if (now === drawn || dragging) return; // nothing new: leave focus, scrolling and hovering alone
  drawn = now;
  const health = $('#health'), stop = $('#stop');
  health.className = 'health' + (S.answering ? '' : ' stopped');
  health.replaceChildren(h('i'), S.answering ? 'Running' : 'Answers stopped');
  stop.hidden = false;
  stop.textContent = S.answering ? 'Stop answers' : 'Resume answers';
  const attention = S.collections.reduce((n, c) => n + c.attention, 0);
  const nav = Object.entries(VIEWS).map(([id, [label]]) => h('a', { href: '#' + id, 'data-key': 'nav:' + id, 'aria-current': id === view ? 'page' : null }, icon(id, 18), label,
    id === 'documents' && attention ? h('span', { class: 'n', title: attention + ' need a look' }, String(attention), h('span', { class: 'sr' }, ' need a look')) : null));
  const inNav = document.activeElement?.closest('#nav') ? document.activeElement.dataset.key : null;
  $('#nav').replaceChildren(...nav);
  if (inNav) $(`[data-key="${inNav}"]`)?.focus();
  const focus = main.contains(document.activeElement) ? document.activeElement.dataset.key : null;
  const at = document.activeElement?.selectionStart, scroll = $('.board-wrap')?.scrollLeft;
  main.replaceChildren(S.answering ? '' : h('div', { class: 'banner' }, 'All answers are stopped. No AI gets anything until you resume them.'), VIEWS[view][1]());
  document.title = VIEWS[view][0] + ' · Library';
  const wrap = $('.board-wrap');
  if (wrap && scroll) wrap.scrollLeft = scroll;
  if (focus) {
    const el = $(`[data-key="${CSS.escape(focus)}"]`, main);
    el?.focus();
    if (el && at != null) el.setSelectionRange(at, at);
  }
}
function route() { view = location.hash.slice(1) in VIEWS ? location.hash.slice(1) : 'home'; close(); refresh(); }
addEventListener('hashchange', route);
// A file dropped beside the list must not make the browser open it and leave the page.
addEventListener('dragover', e => e.preventDefault());
addEventListener('drop', e => e.preventDefault());
(async () => {
  programs = await (window.MOCK_PROGRAMS || fetch('programs.json').then(r => r.json()));
  route();
  setInterval(() => { if (!document.hidden) refresh(); }, 4000);
})();
