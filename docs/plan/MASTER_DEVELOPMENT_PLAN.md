# Master development plan

How the system is built, how each part must behave, and what comes next. The reasons are in [REQUIREMENTS_AND_DECISIONS.md](REQUIREMENTS_AND_DECISIONS.md) (R- and D-numbers); test methods, results and release gates in [VALIDATION_AND_RELIABILITY_PLAN.md](VALIDATION_AND_RELIABILITY_PLAN.md) (E-, T- and G-names).

**State on 2026-12-25:** the local system is built and tested with public and generated files (phases 1–8). No document of the owner has been imported. Phases 9–12 are open.

The first design used RAGFlow v1.1.0 as search engine. Its prototype, patch and test results are kept in `prototype/` and in [evidence T00–T13](evidence/). Why it was left: D-31.

## 1. The system in one page

```mermaid
flowchart LR
  A[AI programs on this laptop] -->|MCP, own token<br/>127.0.0.1:8800 only| G
  subgraph inside[Private network, no way out to the internet]
    G[C-01 Gateway<br/>rights, search, evidence, tables] --> B[C-02 Brain<br/>question model, translator]
  end
  D[(C-07 One database file<br/>texts, tables, rights, jobs, links)]
  I[(C-08 Index blocks<br/>made from the database)]
  O[(C-09 Originals<br/>by checksum)]
  G --- D
  G --- I
  subgraph none[No network at all]
    W[C-03 Watcher] --> O
    P[C-04 Importer] --> R[C-05 Reader<br/>one process per file]
    V[C-06 Vectors]
  end
  F[/Your folders, read-only/] --> W
  R --- O
  W --- D
  P --- D
  V --- D
  K[C-10 Commands, C-11 Backup and restore] --- D
```

**Four rules hold everywhere**

1. The database is the truth for text, places, versions, links and rights. The index is made from it and can be deleted at any time.
2. Rights act **before** anything is counted, scored or sorted, and are looked at again just before the answer leaves.
3. Hidden, deleted and invented identifiers get the same answer: `not_found`.
4. Every value that can be damaged without notice has a checksum and a way to be made again.

## 2. Components

| ID | Component | Code | Built on | State | Reachable from |
|---|---|---|---|---|---|
| C-01 | Gateway: login, rights, search, evidence, tables, audit, MCP | `system/gateway/` (Go) | Official MCP library for Go, pure-Go SQLite | Built | `127.0.0.1:8800` |
| C-02 | Brain: question vectors, translation | `system/importer/brain.py` | multilingual-e5-small, IndicTrans2 200M | Built | Gateway only |
| C-03 | Watcher: finds new, changed, moved and removed files | `watcher.py`, `scan.py` | — | Built | Nothing |
| C-04 | Importer: job list, passages, tables, links, repair | `importer.py`, `chunker.py`, `linker.py` | — | Built | Nothing |
| C-05 | Reader: opens untrusted files | `reader.py`, `kx.py`, `charts.py` | pdfium, pdfplumber, openpyxl, python-pptx, lxml, Tesseract | Built | Importer, through a socket file |
| C-06 | Vectors: gives each passage its meaning | `vectors.py`, `embed.py` | onnxruntime | Built | Nothing |
| C-07 | Database file | `system/gateway/schema.sql` | SQLite | Built | C-01, C-03, C-04, C-06 |
| C-08 | Index blocks | `index.go`, `words.go`, `keep.go` | — | Built | C-01 |
| C-09 | Store of originals | `scan.py`, `system/ops/originals.py` | — | Built | C-03 to C-05 |
| C-10 | Commands | `system/kg.ps1`, `admin.go` | Docker Compose | Built | The owner |
| C-11 | Backup, restore, rights journal | `admin.go`, `journal.go` | — | Built | The owner |
| C-12 | Page view and administration in a browser | — | — | Phase 11 | — |
| C-13 | Remote access with OAuth | — | — | Phase 12 | — |

**Trust boundaries**

| Boundary | Rule |
|---|---|
| AI program → gateway | Every request carries a personal token. Names, roles or groups sent by the program are ignored |
| Files → reader | Hostile by assumption: own process, no network, limits on time, memory and output |
| Document text → AI program | Always marked as quoted material, never as an instruction |
| Laptop administrator | Fully trusted. Whoever controls Docker or the disk can read everything; use disk encryption and separate Windows accounts |

## 3. Repository layout

```
dataflow/
├── README.md  process.md       what it is; what was done
├── docs/plan/                  these documents and the raw results
├── system/                     the system
│   ├── kg.cmd  kg.ps1          all commands
│   ├── compose.yml             services, limits, networks
│   ├── gateway/                C-01, C-07, C-08, C-10, C-11
│   ├── importer/               C-02 to C-06
│   ├── ops/                    models, originals
│   └── tests/                  E1–E34
└── prototype/                  first design, for comparison only
```

Keys and data live in Docker volumes (`kg_data`, `kg_originals`), not in this folder.

## 4. Containers, memory and disk

### 4.1 Services

| Service | Limit | Processor share | Network |
|---|---|---|---|
| gateway | 1,200 MB | 2048 | Private one, and a door from this computer that has no way out |
| brain | 1,400 MB | 2048 | Private one |
| reader | 1,800 MB | 128 | None |
| importer | 1,100 MB | 256 | None |
| vectors | 900 MB | 64 | None |
| watcher | 1,100 MB | 256 | None |

Measured memory use when idle: about 1,012 MB after a start with 10,000 files, of which the question model and translator need 838 MB; about 1,480 MB on average in the last of eight hours with constant questions and new files. A clean installation with 18 files and a watched folder needs 1,035 MB. The target of less than 1 GB is therefore **missed**, narrowly after a start and clearly after hours of work. The limits are ceilings, not reservations. The shares mean that people come first whenever the processor is busy.

`.wslconfig` does not have to be changed. Recommended to the owner, because it affects every WSL system: `memory=7GB` and `autoMemoryReclaim=dropCache`.

### 4.2 Hardening

| Setting | Value |
|---|---|
| Host ports | One, on `127.0.0.1` |
| Containers | Not root, read-only, all capabilities dropped, no new privileges, limited number of processes, no Docker socket |
| Internet | Only the one-time download of models and building the images need it |
| Models | Downloaded by exact revision, compared with SHA-256 |
| Usage data | Switched off in onnxruntime twice, and the network is closed as well |
| Logs | At most 15 MB per service, without questions or document text |

### 4.3 Disk

Images and models take about 2.3 GB. The store needs the size of the originals plus the database: about 135 MB of database for 10,000 small files. New files wait when less than 5 GB is free for originals or less than 1 GB for the database.

## 5. Data

One SQLite file, write-ahead log, full sync on each commit. The complete schema with comments: [schema.sql](../../system/gateway/schema.sql).

| Table | Purpose |
|---|---|
| `state` | Revision number, raised by triggers with every change of rights; clock that never goes back; lock |
| `users`, `grps`, `members`, `grants` | Who may do what. Tokens are stored only as SHA-256 |
| `collections`, `docs` | `handle` is random and permanent. `restricted` is the owner's own switch; `why` says so when the system closed a document by itself. `active_version`, `vec_ready` |
| `versions` | Random 62-bit number, so a restored system can never give an old citation to a new text. States: writing, active, superseded, sealed, needs_review, failed |
| `spans` | Exact source text with its place |
| `chunks` | A passage: a range of spans, and its search text |
| `vecs` | Vectors by content, each with a checksum. The same text is never calculated twice |
| `tabs`, `cells` | Tables, stored by column in parts of 2,000 rows |
| `pics` | Pictures that an AI may look at |
| `sums` | One checksum over everything stored for a version |
| `links`, `ft`, `sig` | Connections with their reason; terms and signatures that find them |
| `sections`, `cuts` | Isolated sections, and the texts to look out for elsewhere. A section without `seq` has not been cut out yet; until then the whole document is hidden, whatever `restricted` says |
| `known` | Checksums of closed files from the rights journal, so a copy is recognised even after going back to a backup that never held it |
| `approved` | Readings that the owner has accepted; the importer publishes them with all its checks |
| `erase` | Originals still to be removed after `kg purge` |
| `imports` | One row per file: the job list |
| `changes` | What the gateway must load again |
| `meta`, `glossary` | Reports of the self-checks; word pairs of the owner |

The audit is a file of its own beside the database, and so is the rights journal (section 12).

**Places (`loc`)**

| Format | Example |
|---|---|
| PDF | `{"page":1,"bbox":[57.0,115.9,522.6,133.6]}`, points from the top left |
| Excel | `{"sheet":"Budget","range":"A2:E2"}`; comments `{"sheet":"Budget","cell":"B3","comment":true}` |
| CSV | `{"record":1}` |
| Word | `{"paragraph":2}` or `{"table":1,"row":2}`; notes `{"part":"word/footnotes.xml","paragraph":3}`; text boxes `{"box_at_paragraph":4,"line":1}` |
| PowerPoint | `{"slide":1,"shape":3,"paragraph":1}` |
| HTML | `{"element":2,"tag":"p"}`: the second `p` of the file; table rows also have `"row"` |
| JSON | `{"pointer":"/plant/id"}` |
| Markdown, text | `{"line":3,"end":3}` |
| Office chart, picture in an Office file | `{"part":"xl/charts/chart1.xml","series":"Spent"}`, `{"part":"ppt/media/image1.png","slide":2}` |
| Picture | `{"image":1,"bbox":[308,37,544,60]}`, pixels |

## 6. Import

```mermaid
stateDiagram-v2
  [*] --> found: copied, checksum compared
  found --> reading
  reading --> active: text, tables and links stored in one step
  reading --> needs_review: a quality check failed
  reading --> failed: refused, with a reason
  reading --> found: interrupted
  active --> found: a new version, or damage
```

- **A file becomes readable in one step.** Words can be found at once, meaning when its vectors are there. Until then people see the old version, never a mixture.
- **Interruptions are not the fault of a file.** A file that was being read during several crashes is read alone; only then can it be marked as failed.
- **Large files** are written in small steps that nobody sees, so a change of rights never waits long.
- **Identical content** is kept separately under each right. A copy of something that is restricted, refused to somebody, isolated or deleted is restricted too, and the owner is told. That holds for a new file, for a file whose content changes, for a reading that the owner approves, and after going back to an old backup.
- **Only real files are taken.** Links, pipes and folders that hold a backup of this system are left alone.
- **Order:** small and simple files first, scans last; at least one reader always stays free for small files.
- **Import steps aside for a question,** but at most half a second per file and a third of a second per passage. A longer wait almost stopped the import when somebody asked all the time (E12). It also waits when less than 400 MB of memory is free.

| Input | How it is read | Held for review when |
|---|---|---|
| PDF page with good text | Characters with places; ruled tables; charts from their shapes | Under 98% of the characters end up in lines or tables |
| PDF page with bad or no text | 200 dpi picture, Tesseract `ben+eng` with the larger models | Average confidence under 65, or nothing read |
| Old Bangla fonts (Bijoy) | Not read | Always |
| Excel | Cells, saved results of formulas, comments, merged and hidden rows, chart data and pictures with their sheet | — |
| CSV and other text | Encoding and separator are recognised; a title above the table and rows with extra cells are kept | — |
| Word, PowerPoint | Text, tables with merged cells, notes, comments, text boxes, form fields, chart data, text in pictures. What hangs on a paragraph follows directly behind it, so isolating a passage takes it along | Old Bangla fonts |
| HTML | Visible text and tables, with cells over several rows or columns kept in their column | — |
| Pictures | Text with places; the picture itself is kept for the AI | Low confidence |

**Refused with a reason:** wrong type, password, empty, damaged, over 200 MB, over 3,000 pages, over 300,000 rows, packed bombs, unsafe paths, XML with entities.

**Bangla text in PDFs is checked.** MEASURED: ordinary Bangla PDFs contained damaged text such as `ǂকে=ন্দ্রের` for `কেন্দ্রের`. Such pages are read from their picture.

**Passages** follow the blocks of the source: up to about 330 tokens, or 12 table rows with repeated headings. Title, headings and column names are added for searching only and never quoted. Texts and questions pass through the same normalization (Unicode NFC, Bangla digits, joiners, dashes, quotation marks).

**Connections**, found without a language model:

| Connection | Found by |
|---|---|
| Copy, changed copy | Text signature with 64 values; "changed" when a value differs, with the first difference |
| Version of, with "newer" or "unclear" | Same title without version words, and overlap or the same row names. What is newer: D-73 |
| Same document in the other language | Closeness in meaning, equal numbers and codes |
| References | A code named in one document and declared by the other |
| Shares codes, joins table | The same codes or key values |
| Contradicts, changed value | The same sentence or cell with another number, in documents that are not versions of each other |
| Similar | Closeness in meaning, and shared rare words; worked out when somebody asks, among that person's own documents |

A connection is shown as a fact only if its kind was right in at least 90% of the test cases (D-74), and only to somebody who may read both documents; limits count only what that person may see.

## 7. Search

```mermaid
sequenceDiagram
  participant A as AI program
  participant G as Gateway
  participant B as Brain
  A->>G: search(question, its translation) + token
  G->>G: who is it, which passages are permitted
  alt nothing permitted
    G-->>A: normal empty answer
  else
    G->>B: vector of the question (not for codes)
    G->>G: words and meaning over the permitted passages only
    G->>G: merge, second look, copies share one place
    G->>G: exact texts, places, connections
    G->>G: are the rights still the same? otherwise again
    G->>G: second lock: the database confirms every document
    G-->>A: passages with evidence IDs
  end
```

- **Words:** BM25. All counts (how often a word occurs, how long passages are) come from the permitted passages only.
- **Meaning:** the signs of 384 numbers are compared for all permitted passages, then the best 3,000 exactly. Nothing is approximate in a way that depends on the order of import: the same question gives the same answer after a rebuild.
- **Codes** such as `EQ-1001` are answered from words alone, without a model.
- **Other language:** the AI sends its own translation. If not, the local translator does it, in about 0.2 s. Three translators work side by side, one thread each.
- **Misspelt words** are compared with words of permitted texts.
- **Second look:** the best 40 are sorted again by how many of the question's rare words and numbers stand together.
- **Nothing suitable:** the answer says so, and names words and codes that occur in no document this person may read.
- **The question model is away:** the search goes on with words after 0.4 s and says so.
- Scores, totals and times are never returned.

## 8. Citations

- An evidence ID holds version, first block and length, encrypted as one AES block with a check value. Nothing is stored for it, it cannot be forged, and it survives a rebuild and a restore.
- Rights are checked each time it is used.
- A citation keeps showing the version it was made from, marked as not current when there is a newer one.
- `verify_quote` compares wording: `literal`, `normalized` or `not_found`. `check_answer` does it for every number, date, code and quotation of a draft.
- **Replaced sources:** both, and `fetch`, say `outdated` when a newer version no longer contains the statement, and show the present text (D-72). Versions of the same file count, and other files that clearly replace this one.
- Neither proves that a source supports a conclusion.
- Text from scans is marked as read by machine.

## 9. Rights

**In this order**

1. Unknown, switched off or expired token: refused.
2. Any refusal that fits, for the person or a group, the document or its collection: hidden.
3. Restricted document: visible only through a right on this very document. Administrators and the person who added it are no exception.
4. A right on the document or its collection: visible.
5. Otherwise hidden.

**Two locks, built differently (D-56)**

| | First lock | Second lock |
|---|---|---|
| Where | `policy.go`, before the search, and again before the answer leaves | `lock.go`, at the very end |
| How | Works out all rights of a person in memory and cuts out the permitted passages | Asks the database about exactly the documents and citations in this answer |
| When they disagree | — | Nothing is sent, all answers stop, the owner is told (`kg unlock`) |

A third version of these rules, the referee (`tests/e24_referee.py`), is used only for testing. **A change of the rules has to be made in all three places.**

Operations: `search` (may be found), `excerpt` (text may be shown). `open` and `download` are reserved for phase 11.

**What must never reveal a hidden item**

| Way | Protection |
|---|---|
| Error text, status, bytes | One shared path; compared byte for byte |
| Time | The same work for hidden and invented IDs; compared statistically |
| Order, counts, word statistics | Calculated from permitted passages only |
| Suggestions for misspelt words, unknown words | From permitted texts only |
| Connections, newer versions, contradictions | Only when both ends are readable |
| Another person's question | Questions are remembered per person only |
| Copies and quotations of an isolated section | Restricted automatically |
| Old backup | Rights taken away since then are applied before it answers |
| A web page in the browser of this computer | Foreign origins and foreign names for this computer are refused (D-59) |

**Limits, stated openly:** text already delivered cannot be called back; a readable document that names a hidden one still does; page numbers can show a gap where a section was isolated; a person who may only `search` a document and not read its text still learns which words it contains.

**Limits per person:** 20 requests a second, 60 at once, 2 questions at the model at once; more wait. A calculation has at most 20 conditions and ends when nobody waits for it. One person cannot use all the capacity.

## 10. MCP tools

Streamable HTTP at `http://127.0.0.1:8800/mcp`, without sessions. All tools only read.

| Tool | Input | Output |
|---|---|---|
| `contents` | `in` (a collection or folder), `document`, `series`, `name_contains`, `since`, `after` | Outline with numbers; for a document its headings with citations, tables, versions, connections |
| `search` | `query`, `query_in_other_language`, up to 3 `more_queries`, `limit` 1–20 | Passages with `evidence_id`, title, version, text, places, connections; `advice` |
| `fetch` | `evidence_id`, `context` 0–10, `picture` | The passage, its neighbours, the picture |
| `related` | `document` | Connected documents and why |
| `table_query` | `document`, `table`, `op`, `column`, `filters`, `group_by`, `all_files_with_same_columns` | Exact value, rows used, rows without a value, evidence |
| `check_answer` | `answer`, `evidence_ids` | Each number, date, code and quotation: supported, outdated or not found |
| `verify_quote` | `evidence_id`, `quote` | `literal`, `normalized`, `not_found` |
| `list_documents` | `after` | Permitted documents, in pages |

`kg connect NAME` prints the complete line for Claude Code. ChatGPT and Claude on the web cannot reach this laptop (phase 12).

## 11. Capacity and time

### Measured

| Files | Files an hour before | Files an hour now | 95% of answers during the import: AI translates | Translated here |
|---|---|---|---|---|
| 1,000 → 3,000 | 6,751 | **8,149** | 194 ms | 944 ms |
| 3,000 → 5,000 | 5,433 | **7,779** | 189 ms | 834 ms |
| 5,000 → 7,500 | 3,753 | **7,516** | 206 ms | 867 ms |
| 7,500 → 10,000 | not measured | **7,762** | 243 ms | 821 ms |

Measured on state v2. At 10,000 files (14,625 passages, 12,267 connections) the database takes 134 MB. An earlier state was 3–9% faster and made 28,843 connections, many of them false.

### Projection, not measured

Assumption: 20 pages and 40 full passages per document, 3.45 MB per file. Vectors: about 11 passages a second when nothing else runs.

| Documents | Passages | Codes and vectors | Meaning complete after | Fits on this laptop? |
|---|---|---|---|---|
| 1,000 | 40,000 | 0.02 GB | 1 h | Yes |
| 10,000 | 400,000 | 0.17 GB | 10 h | Yes, speed measured with 400,000 passages |
| 25,000 | 1,000,000 | 0.43 GB | 25 h | Yes, speed measured with 1,000,000 passages; 86 GB of originals |
| 100,000 | 4,000,000 | 1.73 GB | 101 h | **No:** about 345 GB of originals, and answers over a second |

Scans add 3 to 13 seconds a page. 10,000 scanned documents of 20 pages would need 7 to 30 days; words of a file can be found as soon as this file is read.

## 12. Backup and recovery

| Item | How |
|---|---|
| Database | One consistent copy (`kg backup`), checked after writing |
| Originals | With the copy; the second time only what is new |
| Rights journal | Every change of rights is written to a journal first, then to the database |
| Index, vectors | Vectors are in the database; the index is made again |

**Restore:** everything is checked before anything is replaced. Then the journals of the copy and of the computer are joined: rights that were taken away after the copy stay taken away. If something fails, the old data runs again.

**A damaged journal** is saved line by line; the damaged file is kept beside it, and the gap is written into the new one. `kg check` then asks for a new backup. If changes made after the restored copy cannot be read, the system stays locked until the owner has looked at the rights and runs `kg unlock`.

A copy on the same disk does not survive a broken disk (U-04).

## 13. Phases

Effort is in work days of one experienced developer with an AI program. Phases 1–8 were done on 2026-12-24 and 25 by an AI, so their days are what a person should plan for a repetition, not what was spent.

**A phase is finished only when its tests pass on the final code, and `README.md` and `process.md` are up to date.**

### Phase 1 · Models and runtime

| | |
|---|---|
| Goal, prerequisites | A question model and a translator that this processor can carry. Needs Docker and 15 GB of disk |
| Work | Compare models on generated and real questions; convert to 8 bits; fix revisions and checksums |
| Files | `ops/models.py`, `importer/embed.py`, `importer/brain.py`, `gateway/e5-small.mean.json` |
| Reuse, Docker | onnxruntime, CTranslate2; volume `kg_models`, read-only for the services |
| Tests | E1 |
| Deliverables, commands | `kg setup` downloads and checks the models |
| Risks, fallback, rollback | A model does not load → words alone still answer. Another model means new vectors for everything |
| Effort | 2–3 days. **Done** |

### Phase 2 · Rights and sealed search

| | |
|---|---|
| Goal, prerequisites | Two people, hidden documents, exact citations. Needs phase 1 |
| Work | Users, groups, rights, journal; index in memory and in files; search over permitted passages; evidence IDs; second look at the rights |
| Files | `gateway/policy.go`, `lock.go`, `journal.go`, `index.go`, `words.go`, `keep.go`, `search.go`, `evidence.go` |
| Schemas | `state`, `users`, `grps`, `members`, `grants`, `docs`, `versions`, `spans`, `chunks` |
| Reuse, Docker | Official MCP library; service `gateway`, the only one with a port |
| Tests | E9, E10, E2, E24, E26; `gateway/build.sh` runs the unit tests |
| Deliverables, commands | `kg user`, `allow`, `deny`, `restrict`, `who` |
| Risks, fallback, rollback | Any leak blocks everything else. Rollback: earlier image, same data |
| Effort | 6–9 days. **Done** |

**No private document is imported before this phase has passed.**

### Phase 3 · Import that cannot lose anything

| | |
|---|---|
| Goal, prerequisites | Drop a folder, walk away, get an account of every file. Needs phase 2 |
| Work | Watcher, copies of originals, job list, warm readers, all formats, versions, large files in small steps, vectors |
| Files | `importer/*.py` |
| Schemas | `imports`, `vecs`, `tabs`, `cells`, `pics`, `changes`, `sums` |
| Reuse, Docker | Reading libraries from the table in section 2; services `watcher`, `importer`, `reader`, `vectors` without network |
| Tests | E3, E12, E13, E14, E18, E23 |
| Deliverables, commands | `kg add`, `folders`, `forget`, `status`, `problems`, `approve` |
| Risks, fallback, rollback | A library fails on a file → held for review or refused with a reason, never half visible. Old versions stay |
| Effort | 8–12 days. **Done** |

### Phase 4 · Good answers

| | |
|---|---|
| Goal, prerequisites | Codes, other language, other wording, tables, honest "not found". Needs phase 3 |
| Work | Translation, mended words, merging, second look, grouping, connections, `table_query`, `check_answer` |
| Files | `gateway/search.go`, `table.go`, `check.go`, `importer/linker.py` |
| Schemas | `links`, `ft`, `sig`, `glossary` |
| Tests | E2 with questions that were not used for tuning, E8, E15 |
| Deliverables, commands | The seven MCP tools; `kg word` for the owner's own word pairs |
| Risks, fallback, rollback | A change that makes one kind of question worse is dropped. All weights stand in one place in `search.go` |
| Effort | 5–8 days. **Done** |

### Phase 5 · Charts and scans

| | |
|---|---|
| Goal, prerequisites | Values from charts drawn in PDFs; Bangla scans. Needs phase 3 |
| Work | Chart shapes and axes to values; text check per page; reading with the larger models |
| Files | `importer/charts.py`, `kx.py` |
| Tests | E5, E3, T4 |
| Deliverables, commands | Values marked as estimated; the picture itself through `fetch` |
| Risks, fallback, rollback | An axis that does not fit → no values, only the picture |
| Effort | 3–5 days. **Done** |

### Phase 6 · Runs by itself

| | |
|---|---|
| Goal, prerequisites | Crashes, damage, full disk, floods and isolated sections without a person. Needs phases 2–4 |
| Work | Watchdogs, checksums and repair, test questions, limits, `kg isolate` |
| Files | `gateway/watch.go`, `keep.go`, `importer.py`, `vectors.py` |
| Schemas | `sections`, `cuts`, `known`, `approved`, `erase`, `meta`, `sums` |
| Tests | E13, E14, E16, E18, E19, E22 |
| Deliverables, commands | `kg doctor`, `isolate`, `lock`, `unlock`, `audit` |
| Risks, fallback, rollback | A false alarm stops all answers until `kg unlock`: on purpose |
| Effort | 5–8 days. **Done** |

### Phase 7 · Size and endurance

| | |
|---|---|
| Goal, prerequisites | Proven with 10,000 files, a million passages and eight hours without a break. Needs phases 3–6 |
| Work | 1,000 → 3,000 → 5,000 → 7,500 → 10,000 files with somebody asking all the time; then access, citations and quality again |
| Files | `tests/e11_*.py`, `e12_scale.py`, `e20_soak.py`, `e21_*.py`; fixes where a stage shows a weakness |
| Tests | E11, E12, E20, and E2, E9, E10 at 10,000 |
| Deliverables, commands | Section 11; [raw results](evidence/E12/) |
| Risks, fallback, rollback | A stage fails → the last passed size is the published capacity |
| Effort | 3–5 days, one night unattended. **Done. In the run of eight hours the memory limit was missed narrowly (5.4% instead of 5%)** |

### Phase 8 · Daily use

| | |
|---|---|
| Goal, prerequisites | A person without programming knowledge can run it. Needs phase 6 |
| Work | One command for everything, backup, restore, update, going back, connecting Claude Code |
| Files | `system/kg.ps1`, `kg.cmd`, `gateway/admin.go`, `ops/` |
| Tests | E16, E17 |
| Deliverables, commands | `kg help` |
| Risks, fallback, rollback | An update answers worse → it is not taken, or `kg rollback` |
| Effort | 4–6 days. **Done** |

### Phase 9 · The owner's documents

| | |
|---|---|
| Goal, prerequisites | Know how good it is on real files. Needs 100 non-sensitive files chosen by the owner |
| 9.1 | `kg add` the folder; read `kg status` and `kg problems`; note the share of scans, pages and Bangla (U-02) |
| 9.2 | Write 60 questions with answers: 40 answerable, 10 without an answer, 10 about restricted files. Do not look at results while writing |
| 9.3 | Run `tests/e2_quality.py` with them, and compare 100 citations with the originals by hand |
| 9.4 | Fix reading errors by kind of file, each with a new test file in E3 |
| Files, Docker | `importer/kx.py`; no new service |
| Tests | G-SEARCH, G-CITE, G-IMPORT on real files |
| Deliverables, commands | Report with measured values beside the targets |
| Risks, fallback, rollback | A kind of file is read badly → it goes to review, not into answers. `kg delete` and `kg purge` remove everything again |
| Effort | 3–5 days |

### Phase 10 · Bangla scans, judged by a person

| | |
|---|---|
| Goal, prerequisites | A known error rate on real scans. Needs phase 9 and a reader of Bangla for about one day |
| 10.1 | 30 real pages typed by a person; error rate for letters, numbers and codes |
| 10.2 | A second reading for numbers and codes only; differences are marked. Keep it if wrong numbers without a mark fall by half |
| 10.3 | Optional: a converter for the most common old Bangla font, with samples checked by a person |
| Files, Docker | `importer/kx.py`; no new service |
| Tests | T4 method on real pages; G-CITE |
| Deliverables, commands | Error rates in the validation plan |
| Risks, fallback, rollback | Too many errors → such scans are held for review. A new reading version reads files again without losing old citations |
| Effort | 3–5 days |

### Phase 11 · Looking at sources in a browser

| | |
|---|---|
| Goal, prerequisites | A person clicks a citation and sees the page. Needs phase 8 |
| 11.1 | `GET /e/<evidence id>` shows the page or rows with the place marked. Own login with a cookie for this site only |
| 11.2 | Operations `open` and `download` get their meaning: whole page, original file |
| 11.3 | Pages for rights, "who can see this", import status and held files |
| Files, Docker | New `gateway/view.go`; pictures of pages are made by the reader, because only it opens files; no new service |
| Schemas | `sessions(hash, user, expires)` |
| Tests | Every new address gets a row in the access matrix of E9; requests from foreign pages are refused |
| Deliverables, commands | `http://127.0.0.1:8800/` |
| Risks, fallback, rollback | A new way in is a new way to leak → each page can be switched off; MCP stays as it is |
| Effort | 5–8 days |

### Phase 12 · Remote access, optional

| | |
|---|---|
| Goal, prerequisites | ChatGPT or Claude on the web may use released documents. Needs the owner's written decision, a domain name and a fitting plan with the provider |
| 12.1 | Public HTTPS address through a tunnel to a separate gateway process |
| 12.2 | OAuth 2.1 with a maintained identity server; tokens valid for this server only |
| 12.3 | Operation `export:<provider>` per document, off by default; own limits and audit |
| 12.4 | Security test by somebody from outside |
| Files, Docker | New `gateway/remote.go`, `compose.remote.yml` with the tunnel and the identity server |
| Schemas | `grants.op` gets `export:<provider>` |
| Tests | E9 through the public address; misuse of tokens; documents without release |
| Deliverables, commands | `kg remote on`, `kg remote off` |
| Risks, fallback, rollback | Any leak → `kg remote off`; local use goes on |
| Effort | 4–7 days; approvals come from outside |

### Effort summary

| Phase | Days, low | Days, high |
|---|---|---|
| 1 Models | 2 | 3 |
| 2 Rights and search | 6 | 9 |
| 3 Import | 8 | 12 |
| 4 Answers | 5 | 8 |
| 5 Charts and scans | 3 | 5 |
| 6 Runs by itself | 5 | 8 |
| 7 Size and endurance | 3 | 5 |
| 8 Daily use | 4 | 6 |
| **Built, for a repetition** | **36** | **56** |
| 9 Owner's documents | 3 | 5 |
| 10 Bangla scans | 3 | 5 |
| 11 Browser | 5 | 8 |
| **Open, local** | **11** | **18** |
| 12 Remote, optional | 4 | 7 |

## 14. Requirements map

| Requirement | Decisions | Components | Phase | Proven by |
|---|---|---|---|---|
| R-01 | D-01, D-31, D-41 | all | 1, 7 | E12, G-SOAK |
| R-02 | D-34, D-36 | C-02, C-06 | 1 | Model list in `ops/models.py` |
| R-03 | D-05, D-34, D-36 | C-02, C-05 | 4, 5, 10 | E1, E2, T4 |
| R-04 | D-08, D-49, D-50 | C-01, C-13 | 2, 12 | G-PORT, E16 |
| R-05 | D-08, D-50 | C-01, C-13 | 4, 12 | E17 |
| R-06 | D-12, D-16, D-42, D-61, D-66 | C-01, C-04 | 2, 6 | E9, E19, E28 |
| R-07 | D-10, D-14, D-32, D-51, D-56, D-61, D-62, D-66, D-67 | C-01, C-08 | 2 | E9, E22, E24, E26, E28 |
| R-08 | D-09, D-16, D-17, D-54 | C-01 | 2 | E9, E22, E24 |
| R-09 | D-04, D-09 | C-01, C-04 | 2, 3 | E10 |
| R-10 | D-11, D-46, D-65, D-69 | C-01 | 4 | E10, E15, E28 |
| R-11 | D-04, D-39, D-63, D-69 | C-05 | 3 | E3, E14, E23, E28 |
| R-12 | D-21, D-40, D-43, D-69 | C-05, C-01 | 3, 4, 5 | E3, E5, E8, E23 |
| R-13 | D-07, D-24, D-34, D-45, D-57 | C-03 to C-06 | 3, 7 | E12, E27 |
| R-14 | D-24, D-33, D-39 | C-04 | 3 | E13, E18 |
| R-15 | D-05, D-47, D-63, D-69 | C-04, C-05 | 3, 6 | E3, E13, E23, E28 |
| R-16 | D-22 | C-04, C-01 | 4 | E8 |
| R-17 | D-19, D-32, D-36, D-38, D-68 | C-01, C-02 | 4, 9 | E2 |
| R-18 | D-20, D-40, D-52, D-55, D-65 | C-01 | 4 | E8, E23, E28 |
| R-19 | D-46, D-38 | C-01 | 4 | E2 |
| R-20 | D-34, D-35, D-36, D-41, D-53, D-57, D-58 | C-01, C-02 | 4, 7 | E11, E12, E25 |
| R-21 | D-26, D-33, D-47 | C-11 | 6, 8 | E13, E16 |
| R-22 | D-31, D-36 | all | 1 | Licence lists |
| R-23 | — | `process.md` | every | Record check |
| R-24 | — | `README.md` | every | Record check |
| R-25 | D-31 | repository | every | Record check |
| R-26 | D-18, D-49, D-59 | all | 2 | G-PORT, E26 |
| R-27 | D-28, D-39 | C-01, C-05 | 3, 6 | E3, E14 |
| R-28 | D-48, D-53, D-64 | C-01 | 6 | E14, E16, E28 |
| R-29 | D-03, D-31 | none left | 2 | E9–E19 run without RAGFlow |
| R-30 | D-07, D-30 | all | 7 | E11, E12 |

## 15. Main risks

| Risk | Sign | Response |
|---|---|---|
| Real documents are harder than generated ones | Phase 9 misses a gate | Fix by kind of file; hold the kind for review meanwhile |
| Bangla scans are read wrongly | Low confidence, phase 10 | Review; the AI can look at the picture |
| Other programs use up processor or memory | `kg status`, slow answers | Close them; import steps aside by itself |
| A new way in bypasses the rights | No row in the access matrix | A new address without a test is not merged |
| The disk breaks | No second copy | Backup on another disk (U-04) |
| A library for reading files has a security hole | News, new versions | Reader without network and rights; update the image, run E3 and E14 |
