# Requirements and decisions

This file holds what the system must do and what was decided. Other documents refer to its IDs instead of repeating the reasoning.

- **Architecture, schemas, phases:** [MASTER_DEVELOPMENT_PLAN.md](MASTER_DEVELOPMENT_PLAN.md)
- **Tests, results, release gates:** [VALIDATION_AND_RELIABILITY_PLAN.md](VALIDATION_AND_RELIABILITY_PLAN.md)
- **Instructions for the build agent:** [IMPLEMENTATION_AGENT_PROMPT.md](IMPLEMENTATION_AGENT_PROMPT.md)

## 1. How to read it

**Sources**

| Short name | Document |
|---|---|
| Brief | `RAGFlow_Master_Planning_Prompt.md` |
| OP | Original plan, `RAGFlow_Docker_Upgrade_Plan.md` |
| RR | Research review, `RAGFlow v1.1.0 Knowledge System_ CPU Feasibility, Bangla Support and Secure Gateway Architecture Review.md` |
| Source | RAGFlow v1.1.0 at commit `43ee1ef65c11b15f6979c7a487fed7cc47a3da98`; paths below are relative to that commit |
| T1–T13 | Tests of the first design, the RAGFlow prototype; raw results in [evidence/](evidence/) |
| E1–E34 | Tests of the system that was built, in `system/`; raw results in the same folder |

**Evidence labels**

| Label | Meaning |
|---|---|
| VERIFIED IN PINNED SOURCE | Read in the source at the commit above |
| MEASURED | Observed on this laptop, with a raw result file |
| DOCUMENTED | Stated by an official page or model card, not reproduced |
| INFERRED | Follows from the evidence, not observed directly |
| PROPOSED | A design choice to be proven in the build |
| UNRESOLVED | Open; the table says what settles it |

**What happened to a decision**

| Word | Meaning |
|---|---|
| ADOPT | In use in `system/`, with its test |
| REPLACED | Was right for the RAGFlow design; the named D-number took its place |
| REJECT | Tested or reasoned out, and not used |
| DEFER | Not built; the text says what would start it |

**When goals conflict, this order decides** (Brief): no disclosure, corruption or provenance loss; correct traceable evidence; recoverability; retrieval accuracy; efficiency; ease and breadth.

## 2. Requirements

| ID | Requirement | From |
|---|---|---|
| R-01 | Runs on one laptop, with less than 1 GB of memory when idle: i5-10210U, 16 GB RAM, no usable GPU, about 267 GB free at the start, everything in Docker on WSL 2 | Brief |
| R-02 | Uses pretrained models only; nothing is trained | Brief |
| R-03 | Works in English, Bangla and mixed text | Brief |
| R-04 | All processing is local. Remote AI access is optional and explicitly authorized | Brief |
| R-05 | AI clients connect over MCP: ChatGPT, Claude, DeepSeek or local ones, each within its real limits | Brief |
| R-06 | Access per user and group, down to document, operation and isolated section | Brief |
| R-07 | A restricted item is invisible: nobody without access can learn that it exists | Feedback |
| R-08 | Revocation applies to the next request, including for the uploader and for old citations | Brief, feedback |
| R-09 | Every citation points to an exact immutable version and an exact place in it | Brief |
| R-10 | "The quote is in the source" and "the source supports the claim" are treated as different questions | Brief |
| R-11 | Reads PDF, XLSX, CSV, DOCX, PPTX, HTML, JSON, Markdown, text and images | Brief, feedback |
| R-12 | Tables, formulas, charts and graphs are understood, not flattened into noise | Feedback |
| R-13 | Easily takes in thousands of documents. Targets: 5,000 small files an hour, a text file searchable by its words within 10 s | Feedback, approved plan |
| R-14 | Import is durable: every file ends active, needs review or failed with a reason; interrupted work resumes | Brief, feedback |
| R-15 | Missing or damaged content is detected, never silently published | Brief |
| R-16 | A new document is connected to existing knowledge by understanding it | Feedback |
| R-17 | Retrieval is accurate in every supported language and format | Brief |
| R-18 | Totals and other numbers are computed exactly, never estimated from search hits | Brief |
| R-19 | When evidence is missing, the system says so | Brief |
| R-20 | Very fast answers over MCP. Targets for 95% of questions: one person 0.3 s, three at once 0.5 s, during an import 0.5 s, a question with a code 0.1 s | Feedback, approved plan |
| R-21 | Survives crashes; a restore is proven and never undoes a restriction | Brief |
| R-22 | Open source preferred; every licence recorded | Brief |
| R-23 | All work is recorded in `process.md` | Feedback |
| R-24 | `README.md` explains the entire system | Feedback |
| R-25 | Work is well organised and any phase can be resumed by another person or agent | Brief, feedback |
| R-26 | Nothing is publicly exposed; default passwords and open ports are removed | Brief |
| R-27 | Text inside documents is untrusted and can never change permissions or trigger actions | Brief |
| R-28 | Requests are limited and audited | Brief |
| R-29 | Changes to RAGFlow stay small, tested and removable | Brief |
| R-30 | Capacity claims are measured, or clearly marked as projections | Brief |

## 3. Reconciliation of the two input documents

The first design kept RAGFlow as the search engine. The prototype showed that most limits came from that choice (D-31), and the owner approved a new core. This table therefore gives both: the evidence as it was found, and the decision as it stands now.

The first twelve rows are the conflicts named in the brief.

| ID | Requirement or decision | Original plan and section | Research review and section | Evidence or conflict | Final decision | Verification or acceptance method |
|---|---|---|---|---|---|---|
| D-01 | WSL memory and ClickHouse (R-01) | §2: 10 GB cap, itemised to exactly 10 GB, ClickHouse not listed | §1.3(1), §9.1: 11 GB cap, 0.6 GiB for ClickHouse | VERIFIED IN PINNED SOURCE: at v1.1.0 `COMPOSE_PROFILES` is engine, device and metadata only (`docker/.env:42`); ClickHouse has variables but is not started, and the open-source code path is a stub. The review read `main`. MEASURED (T1): the service set idles near 2.4 GB after tuning. With this laptop's normal desktop programs open, only 1–2 GB stays free, so 10–11 GB is not available | REPLACED by D-31: none of these services runs. The core has six small programs with fixed memory limits. `.wslconfig` is not needed; a cap of 7 GB is a recommendation to the owner, who has not been asked to change anything | Memory in E12; G-SOAK |
| D-02 | Elasticsearch version | §2: 8.11.3, `vm.max_map_count` at least 262144, notes Elastic's 1048576 for 8.16+ | §1.3(2), §13(2): move to 8.19.x if the tag has 8.11.3, but keep 262144 | VERIFIED IN PINNED SOURCE: 8.11.3 (`docker/.env:45`). Upstream later changed only the setting and docs to 8.19.4. MEASURED: v1.1.0 creates its index, writes and searches on 8.19.4. The review contradicts itself by keeping 262144 | REPLACED by D-32: there is no Elasticsearch. The search index is part of the gateway | E9, E11 |
| D-03 | Which commit to build on | Header and §1: v1.1.0, fork URL of an earlier owner name | §1.3(8): fork unverified | VERIFIED: the owner's RAGFlow fork `main` (`149f7430`) equals upstream `main`, 447 commits after v1.1.0, no owner commits, no tags | REPLACED by D-31. The pin and the patch stay in `prototype/` for anybody who wants to repeat T1–T13 | Build record in T02 |
| D-04 | Go backend: parser hooks, chunks, filters, positions | §5.3, §6: extend native pipelines, capture locations early | §4, §6: tiers of native parsers with DeepDoc | VERIFIED: stored positions are whole-number boxes; chunk IDs are a hash of text and document, so repeated text shares one ID (`internal/common/format.go:192-201`); Docling JSON import reads text nodes only (`internal/parser/parser/json_parser_docling.go:11`). MEASURED: unless a custom delimiter is set, neighbouring items are merged; if the pipeline does not declare the file type, RAGFlow silently uses its built-in parser | ADOPT, extended: one extractor for all formats, and the database owns text, places and citations. The copy for RAGFlow is gone | E3, E10 |
| D-05 | Bangla OCR, legacy fonts, tokenization (R-03) | §5.2: Tesseract as a benchmark on failed pages | §1.3(3–4), §4: Tesseract first, script routing; DeepDoc support "unverified, assume no" | VERIFIED in the published DeepDoc model: 6,623 vocabulary entries, none Bengali. No Bengali stemmer in the query path. MEASURED (T3, T4): a correctly made digital Bangla PDF can carry a damaged text layer, and the quality check caught it; DeepDoc misread 99–100% of Bangla characters, Tesseract 3–4% | ADOPT: Tesseract `ben+eng` with the larger models for each page that needs it, a text check per page in front, old Bijoy fonts held for review, the same normalization for texts and questions | E3, T4 |
| D-06 | Embedding runtime: TEI or Ollama | §3.3: Ollama with Qwen3-Embedding-0.6B | §5.1: benchmark RAGFlow's TEI profile first | MEASURED: `llama.cpp` server, the engine inside Ollama, runs 8-bit models in a small image with no model manager. TEI **not run**: a 4.1 GB image serving full-precision weights on a machine with 1–2 GB free | REPLACED by D-34: onnxruntime inside our own two programs, one for questions and one for imports | E1, E11 |
| D-07 | 50,000 documents or the disk (R-13, R-30) | §9.2: no count promised; 10 MB files already exceed the 90 GB data budget at 10,000 | §9.3: 50,000 need about 290 GB; suggests archiving originals | Conflict with 267 GB free. The review's own figures give 5.8 MB per document, so 90 GB holds about 15,500 | ADOPT: **10,000 files proven**, a million passages measured. 50,000 and more is a projection (master plan, section 11) | E12, E11 |
| D-08 | Local address or remote MCP with OAuth (R-04, R-05) | §8: loopback first, remote as opt-in | §1.3(5), §8.6: same, adds OAuth 2.1 details | DOCUMENTED: ChatGPT and Claude web connect from the provider's cloud and need public HTTPS; ChatGPT custom MCP is offered for Business and Enterprise/Edu | ADOPT for local use: an own token per person, on `127.0.0.1` only. Remote access: DEFER (D-50) | E9, E16, E17 |
| D-09 | Session or persistent evidence IDs (R-08, R-09) | §7.2: persistent ID independent of the index | §7(4): IDs minted for a session | A session ID breaks saved citations; an unchecked persistent ID would survive revocation | ADOPT: **a permanent ID, checked at each use.** It is one encrypted block that holds version and passage range, so it cannot be guessed or forged and survives a rebuild of the index | E9, E10 |
| D-10 | Embedding cache shared between users | §5.1(2): reuse only inside one authorization boundary | §8.4: content-keyed cache "not sensitive across users" | A shared cache answers faster when somebody else already stored the same text, so timing can reveal it (INFERRED). Conflicts with R-07 | ADOPT, stricter: a person's last questions are remembered for that person only. Vectors of passages are stored once per content; a reader cannot notice that, because only the import side writes them | E9 timing |
| D-11 | Exact quote or semantic support (R-10) | §7.2: deterministic location check, separate semantic review | §7(3), §7(7): deterministic check plus `verify_quote`; NLI as experiment | Agreement. A literal match proves wording only | ADOPT: `verify_quote` answers literal, normalized or not found, and says that it proves wording only. `check_answer` (D-46) does the same for a whole draft. Judging support by a model: DEFER | E10, E15 |
| D-12 | Restricting a section (R-06, R-07) | §6: ingest restricted sections as separate units | §8.2: `acl_tag` on chunks passed as a metadata condition | VERIFIED: metadata conditions resolve to whole documents, and a failed metadata read is logged and ignored. **The review's design would not protect a section** | ADOPT, built as `kg isolate` (D-42) | E19 |
| D-13 | How candidates are found (R-17) | §7.1: native weighted hybrid, 0.7 keyword | §1.3(3), §5.3: vector-heavier for Bangla; fusion of two calls as an experiment | VERIFIED: in the native hybrid the vector search receives the keyword query as its filter (`internal/engine/elasticsearch/chunk.go:1145-1156, 1206-1215`), so changing weights cannot recover a passage that shares no words with the question. A vector-only mode exists internally (`internal/service/nlp/retrieval.go:87-92`) but is not in the public API | REPLACED by D-32 and D-38: word search and meaning search run inside the gateway and are merged on one scale | E2 |
| D-14 | Empty scope | §4.2(2): return nothing without calling RAGFlow | §1.1: same, treat as a test case | VERIFIED: an empty document list means every readable document | ADOPT: a person without rights gets the normal empty answer, without a search | E9 |
| D-15 | Shared keyword statistics (R-07) | not covered | not covered | VERIFIED: one index per tenant, so hidden documents influence word statistics for others in the same tenant | REPLACED by D-32. A separate index per audience worked, but every new audience cost another index and moving documents between them | E9, erased documents |
| D-16 | Where policy lives | §4: Go gateway, separate database on the same MySQL | §8.2: embedded store; OpenFGA later | Agreement | ADOPT: rights are tables in the same database file as the texts, checked at the start of a request and again just before the answer leaves | E9 race |
| D-17 | Token lifetime | §4.1: revocable scoped tokens | §8.5: 5–15 minutes | Short tokens limit theft but do not provide immediate revocation; the revision check does | ADOPT for local tokens: valid until taken back, stored only as a hash, next request counts. Remote tokens: DEFER (D-50) | E9, E16 |
| D-18 | Native RAGFlow API, UI and MCP | §4: private; native UI for administrators | §8.4: bind to loopback, native MCP disabled | VERIFIED: about 400 routes; error text differs between "not yours" and "does not exist"; logs contain question text | REPLACED by D-31: RAGFlow is not running, so nothing of it can be reached. The gateway answers `/mcp` and a health check, nothing else | E9 routes, E16 |
| D-19 | Chunk size and strategy (R-17) | §6: 384–800 tokens by document type | §5.2: parent–child, headers on search text only | Tokens differ between Bangla and English; one source block per chunk keeps citations exact | ADOPT: passages follow the blocks of the source, up to about 330 tokens or 12 table rows with repeated headings; title and headings are added to the search text only | E2, E10 |
| D-20 | Table calculations (R-18) | §7.1(4): on-demand DuckDB with an allow-list | §3 rank 4, §5.3 | MEASURED: exact decimal arithmetic over stored rows in the gateway already gives exact totals with row citations | ADOPT, extended by D-40: exact decimal arithmetic in the gateway, also per group and across files. No DuckDB | E8, E14 |
| D-21 | Office charts and picture charts (R-12) | §5.2: do not infer values from an image | §4: keep as figures | VERIFIED: no chart handling found in the ten native Office and CSV parser files. MEASURED (T3): values stored inside Office charts are read exactly. MEASURED (T5): Granite-Docling 258M needs 65–80 s per chart and puts values under wrong labels. PP-Chart2Table **not run**: 2.2 GB, needs PyTorch | ADOPT for charts stored in Office files. Charts drawn in a PDF: D-43. Picture charts: no values, the AI receives the picture | E3, E5 |
| D-22 | Connecting documents (R-16) | §7.1(5): graph features only if proven | §10: rule-based relationship graph; GraphRAG deferred | A language model is the most expensive thing this CPU could run. MEASURED (T8): 236 of 236 planted links found, no wrong reference | ADOPT: rules, codes, table keys, text signatures and vectors. Each connection stores why it exists. Similar subjects are worked out at the moment of asking, among the asker's own documents | E8 |
| D-23 | Reranking | §9.1: optional trial | §5.3: only when confidence is low | MEASURED: bge-reranker-v2-m3 in 8 bits needs about 19 s for 12 passages on this processor; on 10 hard questions the number of answers in the first five did not change ([raw](evidence/T07/rerank.json)) | REJECT: no reranking model. The second look (D-38) needs no model | E2 |
| D-24 | Import order | §5.2: cheapest reliable route | §6, §10: progressive indexing, provisional text | Publishing provisional text would create citations that later change | ADOPT: easy files first, scans last. A file appears only when it is complete | E12, E13 |
| D-25 | Serve and import modes | §9.2: pause OCR when p95 degrades | §6: separate modes | MEASURED: RAGFlow runs as separate API and ingest processes | ADOPT in another form: questions have their own model process and four times the processor share or more; import steps aside while people ask | E12 |
| D-26 | Backup (R-21) | §10: reconcile revocations made after the snapshot | §13(10): restore proven | MEASURED (T13): a plain restore brought back a restricted document, a deleted one and a removed person's access | ADOPT: a journal of all rights, kept outside the backup and replayed before a restored system answers | E16 |
| D-27 | Embedding model (R-03, R-20) | §3.3: Qwen3-Embedding-0.6B | §5.1: Qwen3 baseline, BGE-M3 for Bangla; EmbeddingGemma 2 "insufficient evidence" | MEASURED (T6), same questions: EmbeddingGemma 2 and BGE-M3 equal within a language, Qwen3 lower in Bangla. Bangla question, English text: 100%, 83%, 92% right in first place. Speed: about 95 tokens/s against about 42 for Qwen3; BGE-M3 reads about 0.6 as many passages with twice the threads | REPLACED by D-34. **My mistake:** the small e5 model was listed as "not run" and the large one chosen without it | E1, E2 |
| D-28 | GraphRAG, summaries, agents, local chat model | §3.3: off | §13(11): deferred | Agreement; also derived text could mix restricted and open sources | REJECT for this laptop: no graph extraction, summaries, agents or chat model. The AI program writes the answers | — |
| D-29 | Existing plans' effort figures | §10: 21–39 days | §12: 28–48 days | The review's rows add up to **28–50** | Closed: the local system is built. Effort for what is left is in the master plan, section 13 | — |
| D-30 | Existing plans' import time | §9.2: measure first | §9.4: 19 + 92 + 28 ≈ 140 h for 10,000 documents | The review's own midpoints give 25.3 + 91.7 + 27.8 ≈ **145 h**. MEASURED: at 95 tokens/s, embedding alone needs about 386 h for 10,000 documents of 40 full passages | REPLACED by measured rates of the new core (master plan, section 11) | E12 |

### 3.1 Decisions of the new core

| ID | Requirement or decision | First design | Evidence or conflict | Final decision | Verification or acceptance method |
|---|---|---|---|---|---|
| D-31 | What the core is built on (R-01, R-20, R-29) | RAGFlow with Elasticsearch, MySQL, object store, queue and cache: about 2.4 GB idle | MEASURED: 95% of searches took 1.0–1.7 s, 2.4–2.9 s for three people; Elasticsearch itself needed 20 ms of that. Killing the database left 16 documents stuck for ever (T13) | ADOPT: **an own core of six small programs.** RAGFlow is not part of it and nothing depends on it. The optional copy into RAGFlow, planned as a management screen, was not built: DEFER until somebody asks for it | E9–E19 run without any RAGFlow service |
| D-32 | Where rights act in a search (R-07) | A separate index per audience | MEASURED (T9): hidden documents in the same index changed 19 of 21 answers of other people | ADOPT: **rights first.** The gateway holds the index; a person's permitted passages are cut out before anything is counted, scored or sorted. Hidden documents erased for good: 0 of 66 answers changed by a byte | E9 |
| D-33 | Database (R-14, R-21) | MySQL with two accounts | One file makes text, rights, jobs and index version change together or not at all. Python's own SQLite 3.46.1 has a known bug in this mode, so 3.55 is used | ADOPT: SQLite, write-ahead log, full sync at each commit. Only one importer at a time; large files are written in small steps so that a change of rights never waits long (longest 2.9 s) | E13, E14 |
| D-34 | Model for meaning (R-03, R-17, R-20) | EmbeddingGemma 2, 0.9 passages a second | MEASURED (E1, E2): multilingual-e5-small in 8 bits reads about 11 a second and finds more right passages on the generated questions; on real Wikipedia questions among 119,755 passages, together with words, right in the first five for 90% (Bangla) and 98% (English) ([E21](evidence/E21/)) | ADOPT: multilingual-e5-small, 384 numbers, 8 bits. Each text is computed alone, because the 8-bit model gives slightly different numbers when texts are computed together, and a hidden text must not influence a visible one | E1, E2, E21 |
| D-35 | How vectors are searched (R-20) | HNSW index in Elasticsearch, approximate and different after each rebuild | Signs of the 384 numbers as 48 bytes, compared for all permitted passages, then the best 3,000 exactly | ADOPT: same question, same order, also after a rebuild. MEASURED (E1) on 106,453 different passages of Wikipedia with 1,198 questions of people: 99.95% of the exact ten nearest passages, and always the nearest one ([raw](evidence/E01/codes.json)) | E1, E11 |
| D-36 | Questions in the other language (R-03, R-17) | A third search with reserved places: 9 of 40 Bangla questions about English texts answered | OPUS-MT was planned; IndicTrans2 (200M) was clearly better in both directions. A word list instead of a model found 0 of 32 | ADOPT: the AI sends its own translation, which costs nothing; otherwise IndicTrans2 on this laptop. Codes are never given to the translator, because it changed their digits | E2 |
| D-37 | Large model as a second layer | Planned | MEASURED: over 600 MB more memory, 230 ms per question, worse on reworded questions | REJECT | E1 |
| D-38 | Order of the results (R-17) | Merging by rank | MEASURED: merging on one scale, with question words mended against the permitted texts, places for both languages and one place for copies and versions: from 88.7% to 95% on questions that were not used for tuning | ADOPT | E2 |
| D-39 | Opening files (R-13, R-27) | A new program per file, 0.7–1.4 s | The reading itself takes 0.1–20 ms | ADOPT: a warm parent process copies itself for each file. Each copy has limits on time, memory and output and no network | E3, E14, E18 |
| D-40 | Tables (R-12, R-18) | One block of data per table | MEASURED: 200,000 rows took 1.3–2.0 s for a total and held the database for 15 s while being stored | ADOPT: stored by column in parts of 2,000 rows (0.9 s); totals per group; one total over all files with the same columns; a warning when a filter value does not exist | E8, E14 |
| D-41 | Start and memory (R-01, R-20) | Index rebuilt from the database at each start | MEASURED: 73–200 s and 1 GB at 400,000 passages | ADOPT: finished blocks of the index are kept as files with checksums and mapped into memory: 0.4 s, 31–97 MB when idle. A damaged block is made again | E11, E13 |
| D-42 | Isolated sections (R-06) | Planned as a separate document | Copies and quotations of the section elsewhere, older versions, and changed files where the section has moved would all have been ways around it | ADOPT: the section becomes a document of its own, all these ways are closed, and the rest stays invisible until the cut is complete. The first version still had gaps when commands came in another order, for charts and notes in Office files, for copies that existed before, and after restoring; a review found them (D-51) | E19, E22 |
| D-43 | Charts drawn in a PDF (R-12) | Not read | MEASURED: 855 of 856 values within 2% on unseen charts | ADOPT: calculated from the shapes and axis labels, marked as estimated. The same on pictures failed (for example 26 of 36): REJECT | E5 |
| D-44 | A quick first scan reading | Planned | MEASURED: up to 77% wrong characters on a Bangla scan | REJECT: wrong text that can be found is worse than none | T4, E3 |
| D-45 | Vectors for very long tables (R-13) | One per passage | MEASURED: 200,000 rows took over 10 minutes and added nothing that words and totals do not find | ADOPT: in documents with more than 200 passages, table rows without a new word get no vector | E14, E2 |
| D-46 | Checking a draft (R-10, R-19) | Only `verify_quote` | An AI makes its mistakes while writing, after the search | ADOPT: `check_answer` compares every number, date, code and quotation with permitted sources. "Not found" is said openly in `search` | E15, E2 |
| D-47 | Watching and repair (R-15, R-21) | By hand | MEASURED (T13): a frozen importer blocked an administrator's "restrict" for 50 s | ADOPT: each program shows progress and is restarted when it stands still; everything stored is compared with checksums once a day; test questions run all the time, and if a hidden document appeared, all answers stop | E13, E16, E18 |
| D-48 | Limits and audit (R-28) | 60 requests a minute | An AI that opens many citations needs more than one a second | ADOPT: 20 requests a second per person, 60 at once; more wait. The audit holds who, what tool, when and which passages, never the question | E14, E16 |
| D-49 | Usage data (R-04) | Not known | onnxruntime 1.32 sends usage data to Microsoft by default. Test containers with public texts had internet access before this was noticed (P-015) | ADOPT: switched off in two ways; programs that touch documents have no network, the gateway has no way out | E16 |
| D-50 | Remote access (R-05) | Phase 9 | ChatGPT and Claude on the web cannot reach this laptop without a public address | DEFER until the owner decides in writing. The plan for it stays in the master plan | Gate in Phase R |
| D-51 | When is something closed (R-07, R-08) | A document that is restricted | REVIEW: a file with the same content could stay open if it first failed to be read, was approved, or came back after a restore; a refusal for one person did not count | ADOPT: closed means restricted, refused, deleted or with an isolated section. Closed content is recognised by checksum, by near-equality for a new file, and by whole paragraphs of isolated sections; checksums are part of the rights journal | E22 |
| D-52 | What a number is (R-18) | Commas were always read as thousands | REVIEW: `12,50` became 1250; an error in an old Excel file became a number | ADOPT: a comma counts as thousands only where it stands in a valid place (`1,234`, `12,34,567`). Everything else stays text and is not added up; the answer names the rows without a number. Reader and gateway are tested with one shared list | E23, unit tests |
| D-53 | One person must not slow down the others (R-20, R-28) | A limit on the number of requests | REVIEW: few but very heavy questions stopped the question model for everybody, and a calculation with 20,000 conditions used all memory of the gateway | ADOPT: a limit on the work as well: 2 questions of one person at the model at once, 20 conditions in a calculation, texts for the model at most 1,500 characters; a calculation ends when its reader has gone away | Unit tests, attack script |
| D-54 | A damaged rights journal (R-08, R-21) | Replayed as it was | REVIEW: one unreadable line made all later changes disappear silently | ADOPT: readable lines are saved, the gap is written down, the owner is asked for a new backup. If changes after a restored copy cannot be read, all answers stay closed until the owner has looked at the rights | Unit tests, E22 |
| D-55 | Tables that contain more than plain rows (R-18) | Everything was added up | REVIEW: rows with totals were counted twice, rows hidden in Excel unnoticed, merged cells of an isolated part repeated in the open part | ADOPT: such rows are named in the answer, not silently left out; each cell knows where its value came from, so isolating a part also empties its repetitions | E23, unit tests |
| D-56 | One mistake in the code that decides about rights (R-07) | Rights looked at twice, both times by the same code | If that code were wrong, both looks would be wrong together | ADOPT: **a second lock, built differently.** Just before an answer leaves, the database itself is asked whether this person may read every document and citation in it, with the rules written a second time in SQL. If the two disagree, or the check cannot be made, nothing is sent and the whole system locks itself. MEASURED: 0.8 ms per answer. A third version of the rules exists only as a test, the referee | E24, unit tests |
| D-57 | Work that grows with the library (R-13, R-20) | Not looked at systematically | MEASURED: choosing the next document for vectors took 2.1 s at 7,500 files, because an index was missing | ADOPT: indexes for these queries, and a test that asks the database for its plan: no query on the way of a question or a file may walk through a whole table. Choosing now takes 0.004 s | E27, unit tests |
| D-58 | Several people without a translation at once (R-20) | One translator with two threads | MEASURED: three translators with one thread each: 95% of answers for three people in 623–654 ms instead of 832–882 | ADOPT. The question vector is calculated beside the translation | E11 |
| D-59 | Web pages that try to reach the library through the browser (R-26) | Requests with a foreign origin were refused | A name on the internet can be made to point to 127.0.0.1 (DNS rebinding) | ADOPT: only requests that call the library by a name of this computer are answered. More names can be allowed with the setting `KG_HOSTS` | E26, unit tests |
| D-60 | Three ideas for more speed (R-20) | — | MEASURED ([raw](evidence/E02/skip/)). Translating only when the first search is unclear: saved nothing, or lost answers. Freezing the readers while somebody asks: answers 15–25% faster, scans half as fast. More readers: no gain, the processor is the limit. INFERRED: updating rights piece by piece would save about 10 ms after a change, in the most delicate part of the code | REJECT | E2, E25 |
| D-61 | Isolated sections when the file changes (R-06, R-07, R-09) | Place remembered as page numbers or words | MEASURED by the third review: with another version of the file, the wrong pages were cut out | ADOPT: a place counts only for the file that the owner saw, known by its checksum. For any other version, the exact texts of the section and its neighbours must be found again; otherwise the document stays closed and the owner is asked. Only checksums of the words are kept | E19, E23, E28 |
| D-62 | Earlier versions of closed documents (R-07) | Compared with the present version only | MEASURED: an undone change or a new name opened old content again | ADOPT: a new or returning file is compared with all earlier versions of closed documents, also with erased ones, of which only a checksum of likeness is left | E22, E28 |
| D-63 | Pages of a PDF that are turned or cut (R-09, R-11, R-15) | Both reading programs used their own idea of the page | MEASURED: lines lost, tables twice, wrong places | ADOPT: each such page is first written anew in the position in which it is seen. If the two programs still disagree about the amount of text, the file waits for the owner | E23, E28 |
| D-64 | One person must not stop the service (R-20, R-28) | Limit of requests a minute | MEASURED: enormous values, abandoned questions and endless calculations got past it | ADOPT: pieces of at most 8,000 characters, 20 s for each request, and an abandoned question keeps its place until its work has ended | E28 |
| D-65 | When is a number supported or added (R-10, R-18) | Digits compared | MEASURED: 500 counted as proof for −500; totals were added to their own parts | ADOPT: signs, dates and codes count as a whole. Tables below each other are separate. Rows that look like totals are named in the answer | E8, E15, E28, unit tests |
| D-66 | Several isolated sections in one document (R-06, R-07) | Both locks asked about the document only | MEASURED by the fourth review: until the second section was cut out, a person with a right to the first could read it | ADOPT: while any section of a document is not cut out, the document and all its sections are hidden, in both locks. Older versions of all sections are closed | E19, E22, E24, E28 |
| D-67 | Which other documents an answer names (R-07) | Those that the person may read | REVIEW: `related` and calculations also named documents that the person may read but not search | ADOPT: a document is named only if the person could also find it by searching | E9, E24, E28 |
| D-68 | Two editions of one text in a result (R-17) | Only the best passage of related documents was kept | REVIEW: an answer that stands in only one edition was left out | ADOPT: a passage of a related document keeps its place if it answers clearly more of the question | E2, E28 |
| D-69 | Doubtful content of files (R-10, R-11, R-12, R-15) | A value was always given | REVIEW: wrong values from charts with two scales or repeated names, and rows lost behind a stray quotation mark | ADOPT: no value instead of a doubtful one. A CSV file with a quotation mark that is never closed waits for the owner. Crossed-out numbers do not count as evidence | E5, E23, E28 |
| D-70 | A faster translator on this laptop (R-20) | — | MEASURED ([raw](evidence/E02/translators/)): Mozilla's small models translate six times faster, but the right passage for English questions about Bangla texts falls from 84% to 72% in the first five | REJECT: correct evidence comes before speed. The AI sends its own translation instead | E2 |
| D-71 | How does an AI learn what is in the library (R-05, R-07) | A flat list of titles, 50 at a time | MEASURED with a real AI (E29): it began blind and read much text it did not need | ADOPT: tool `contents` in three levels, and a short outline at connecting. Every name and number is made only from documents that the person may both find and read; both locks apply | E9, E24, E29 |
| D-72 | A citation whose document has a newer version (R-09, R-10) | The old text counted as "supported" | MEASURED: an old price was confirmed without a warning | ADOPT: `check_answer`, `fetch` and `verify_quote` say `outdated` and show the present text. A statement counts as still true only if the words that tell its row from the neighbouring rows are there too | E15, E29, unit test against known truth |
| D-73 | Which of two documents is newer (R-16) | Not said | MEASURED (E30): 0 of 4 | ADOPT: version, date or year in the name, then the date in the text, then the date of the file; the reason is given, and "unclear" when they contradict each other. Papers of two different years do not replace each other | E30, E32 |
| D-74 | When is a connection shown as a fact (R-16) | Whenever a rule fits | MEASURED (E30): of 93 contradictions shown, 3 were true | ADOPT: only kinds of which at least 90% are true; others as a hint, below 60% not at all. "Similar" needs shared rare words. Connections by names of firms or people are not made | E30, E32 |
| D-75 | Totals over many files (R-18, R-20) | One query for each file, all files named, a new start after any change | MEASURED (E31): 608 ms and 109 KB for 575 files, up to 9 s during an import | ADOPT: one query for all, several files at once, a new start only when a file that was used has changed; the answer names 10 files and the number of all | E8, E31 |
| D-76 | Time must not tell that closed connections exist (R-07) | Connections to closed files were read and then left out | REVIEW: more of them made the answer slower | ADOPT: the newest version is looked up once for each document, closed connections are passed over in the index, and at most 30 of a kind are kept | E9, unit tests |
| D-77 | A question holds an amount or a name that only few documents contain (R-05, R-20) | Closeness in meaning counted for up to 0.77, the exact word for at most 0.48 | MEASURED (E34, 10,000 files): the document with the asked amount came first in 21% and in the first five in 37%. With the new rule 97% and 99.9%; all other questions unchanged | ADOPT: numbers of 3 digits or more, and words in Latin letters, that at most 50 readable passages contain give the sentence that holds them extra weight. Not for Bangla words: endings make everyday words rare, and Bangla questions about English texts got worse (85% → 35% first) | E2, E21, E33, E34 |
| D-78 | Two papers of the same form for two people (R-16) | One was shown, the other only named beside it as "near duplicate" | MEASURED (E33): "who earns 33,590?" gave one of two people | ADOPT: papers share a place only if their content is the same, or if one is known to be a newer version of the other | E33 |
| D-79 | What the self-test asks for (R-21) | Any 14 words of any document | MEASURED: 15 of 20 found, because the same sentence stands in thousands of files; `kg doctor` would have raised a false alarm | ADOPT: only sentences with something that at most 5 passages contain: 240 of 240 | unit test |

## 4. Corrections to the input documents

| Where | Error | Correct |
|---|---|---|
| RR §12 | Roadmap total "28–48 days" | The rows sum to 28–50 |
| RR §9.4 | Native text "about 19 h" | 140,000 pages × 0.65 s = 25.3 h |
| RR §13(2) | Keeps `vm.max_map_count=262144` while moving to 8.19 | Elastic's recommendation from 8.16 is 1048576 (OP §2 has it right) |
| RR §9.1, §13 | Budgets ClickHouse as a default service | Not started by default at v1.1.0 |
| RR §8.2 | `acl_tag` metadata condition protects sections | Metadata conditions work on documents |
| RR §8.4 | A shared embedding cache is not sensitive | It creates a timing signal |
| RR §3 | Rank 7 has a higher score (4.20) than rank 5 (4.15); rank 22 (3.10) is above rank 19 (2.90) | The table is not in score order; scores were not used here |
| OP header, RR §1.3(8) | Fork under an earlier owner name | `the owner's RAGFlow fork` |
| OP §2 | Component budgets add up to the whole 10 GB cap | No headroom is left for file cache or bursts |

## 5. Rejected options

| Option | Why |
|---|---|
| RAGFlow in the path of a question or an import | D-31 |
| Extending each native parser of RAGFlow | Ten or more upstream files to maintain; positions would still be whole-page boxes |
| RAGFlow's "add chunk" API as the import route | It confirms before writing; a failed write is only logged |
| Docling Serve through RAGFlow | Its client blocks private addresses, so a local container cannot be used |
| Separate vector database | A second copy of the data and a second place to enforce access |
| Security through metadata tags | See D-12 |
| Filtering search results afterwards | A hidden document would push visible results out of the list |
| Reranking model, large model, picture charts, quick scan reading | D-23, D-37, D-43, D-44 |
| Translating only when needed, freezing readers, more readers | D-60 |
| Translating with a word list | D-36 |

## 6. Open items

| ID | Question | Settled by |
|---|---|---|
| U-01 | How fast is it on a quiet laptop? During all tests other programs used 100–400% of 800% processor time | `kg` test E11 when nothing else runs |
| U-02 | Real mix of the owner's documents: share of scans, page counts, Bangla share. No document of the owner has been imported | The owner's first folder; `kg status` and `kg problems` show the result |
| U-03 | DeepSeek's own MCP client support | Official page or a trial account |
| U-04 | A second disk for backups | Owner |
| U-05 | Accuracy on real Bangla scans, judged by a person | 30 pages transcribed by a reader of Bangla |
