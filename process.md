# Process record

Dated record of all work on this project. Newest entries are at the bottom. Entries are never rewritten: a correction is a new entry, so failures stay visible.
This file never contains passwords, private document text or names of restricted documents.

## Status

State of 2026-12-27. This table is renewed with every larger step; the entries below are never changed.

| Item | State | Evidence |
|---|---|---|
| Prototype with RAGFlow v1.1.0 (T00–T13) | measured, then replaced by a core of our own (P-013) | [evidence](docs/plan/evidence/) |
| The new core: import, search, rights, citations, tables, connections, isolated sections | built and tested | P-015 to P-020 |
| Two independent reviews, 59 findings | all fixed | P-019, P-020 |
| Speed work and second lock | done | P-021 |
| Third review: "not ready", 6 critical faults | fixed | P-023 |
| Fourth review of the changed parts: 18 faults | fixed, all tests repeated on the new code | P-024, P-025 |
| 10,000 files on the final code | import at least 7,996 files an hour at every size; speed targets missed when the question is translated here | P-026 |
| Fifth, sixth and seventh review: 25 findings, 21 findings, and 6 blocking faults | worked on, each fault is now a test (E28) | P-040 to P-042 |
| Table of contents, better connections, fast totals, outdated citations | built and tested, also with a real AI | P-032 to P-036, P-045 |
| Clean installation | works without a manual step | P-027 |
| Endurance run | 8 hours without a leak, error or restart. Memory limit narrowly **missed**: 5.4% more in hour 8 than in hour 5, allowed 5% | P-049 to P-052 |
| Next to improve | a faster translator for questions the AI did not translate; shorter answers for totals by group | P-038, E31 |
| Not tested yet | the owner's own files (phase 9) and real Bangla scans (phase 10) | [plan](docs/plan/MASTER_DEVELOPMENT_PLAN.md) |

### Tests

| Test | Result | Data |
|---|---|---|
| E1 Models: which one, and the short form of the vectors | 99.95% of the exact ten nearest passages among 106,453: Pass | [raw](docs/plan/evidence/E01/) |
| E2 Search quality, 432 questions, 1,000 files | Right passage first 84.0%, in the first five 94.9%. "Not found" 31 of 31: Pass | [raw](docs/plan/evidence/E02/quality.json) |
| E2 The same at 10,000 files, without questions across languages | First 100% and in the first five 100% of 240. "Not found" 31 of 31: Pass | [raw](docs/plan/evidence/E02/quality_10k.json) |
| E3 Formats: 26 files, 173 checks | 171. Both misses are letters of one Bangla page read from its picture: Pass, limit known | [raw](docs/plan/evidence/E03/) |
| E5 Charts drawn in a PDF | On 150 new charts all 914 values given are right (within 2%); 10 charts give no values, only the picture: Pass | [raw](docs/plan/evidence/E05/) |
| E8 Planted connections and totals | 236 of 236 planted connections; 228 of 228 totals exact: Pass | [raw](docs/plan/evidence/E08/links_tables.json) |
| E9 Access: 13 kinds of people × documents × tools, times, erased documents | 0 leaks in 21,815 requests at 1,000 files and 21,815 at 10,000; 0 of 98 answers changed; 21 of 21 when a right is taken away during a request: Pass | [raw](docs/plan/evidence/E09/) |
| E10 Citations compared with the originals by another program | 7,473 of 7,473 places at 1,000 files; 21,894 of 21,894 at 10,000: Pass | [raw](docs/plan/evidence/E10/) |
| E11 Speed for 1, 3 and 20 people, up to a million passages | See the [validation plan](docs/plan/VALIDATION_AND_RELIABILITY_PLAN.md), section 4. Partial: targets missed when the question is translated here | [raw](docs/plan/evidence/E11/) |
| E12 1,000 → 10,000 files while somebody asks | 7,516–8,149 files an hour, at every size (measured on v2): Pass | [raw](docs/plan/evidence/E12/) |
| E13 60 kills during an import, damaged data | 18 of 18; the same documents, texts and vectors as without kills: Pass | [raw](docs/plan/evidence/E13/) |
| E14 541 unusual and hostile files, odd questions, a flood | 64 of 64; rights can be changed at any time, at the longest 0.9 s: Pass | [raw](docs/plan/evidence/E14/) |
| E15 Checking a draft | 76 of 76 wrong digits noticed, 76 of 76 right ones accepted; 9 of 9 checks: Pass | [raw](docs/plan/evidence/E15/) |
| E16 Every command of the owner, backup, restore, update, going back | 38 of 38, now also inside the full repeat. On v4 it was 37 there, because the laptop had too little free memory (P-048): Pass | [raw](docs/plan/evidence/E16/) |
| E17 A real MCP program (Python SDK 2.4.1) | Connects, searches, opens a citation, checks, calculates: Pass | [raw](docs/plan/evidence/E17/) |
| E18 Full disk, frozen reader, damaged model | 7 of 7: Pass | [raw](docs/plan/evidence/E18/) |
| E19 Isolated sections | 19 of 19: Pass | [raw](docs/plan/evidence/E19/) |
| E20 8 hours of normal life at 10,000 files | 75,307 requests, 1,333 changes of rights, 160 batches of files: 0 leaks, 0 errors, 0 restarts. The gateway's memory in hour 8 was 5.4% above hour 5, allowed were 5% (P-052): Partial | [raw](docs/plan/evidence/E20/) |
| E21 Real questions of people on 119,755 Wikipedia passages | In the first five: Bangla 88.8%, English 97.7%. On 24 December 89.8% and 98.2%, cause not found (P-048): Pass | [raw](docs/plan/evidence/E21/) |
| E22 Everything the owner can do to close something, in any order | 63 of 63; 0 hits in 54,538 forbidden questions: Pass | [raw](docs/plan/evidence/E22/) |
| E23 Difficult places in Office, HTML and PDF files | 131 of 131: Pass | [raw](docs/plan/evidence/E23/) |
| E24 The referee: rights worked out independently, compared after random actions and under load | Newest run, with `contents` and the map at connecting: 430 actions, 8,113 changes of rights under load, 15 kills, 266,550 requests: 0 leaks. Three earlier runs: 962,619 requests, 0 leaks. Two false alarms of the test (P-028, P-046): Pass | [raw](docs/plan/evidence/E24/) |
| E25 Speed while files are imported | See the [validation plan](docs/plan/VALIDATION_AND_RELIABILITY_PLAN.md), section 4. Measured | [raw](docs/plan/evidence/E25/) |
| E26 Forged tokens and citations, web pages, time | 0 opened of 4,040 changed citations and 399 changed tokens; 18 of 18 checks at 10,000 files: Pass | [raw](docs/plan/evidence/E26/) |
| E27 Queries that walk through whole tables, at 10,173 documents | 0: Pass | [raw](docs/plan/evidence/E27/) |
| E28 Every fault of the third to seventh review, as a test on a running copy | 117 of 117: Pass | [raw](docs/plan/evidence/E28/) |
| E29 A real AI (Claude Haiku) with only these tools, 50 tasks | 50 of 50 right, 103 of 105 citations can be opened, 0 leaks, 42% less text than before. Measured on v3; v4 and v5 not tried with a real AI: Pass | [raw](docs/plan/evidence/E29/) |
| E30 Connections of new files, with decoys, two new sets | All planted ones found; every kind shown as a fact 100% true, "similar" 95–96%; newer version right in 8 of 8 (measured on v2): Pass | [raw](docs/plan/evidence/E30/) |
| E31 Totals over 575 files and the table of contents, 10,000 files | 95% of totals within 83 ms, 124 ms during an import (v2). `contents` 49 ms at rest, but 304 ms during an import. Answers up to 6.3 KB when grouped, target 4: Partial: size of grouped totals missed | [raw](docs/plan/evidence/E31/) |
| E32 Rules for newer versions, changed copies and translations | 92 of 92: Pass | [raw](docs/plan/evidence/E32/) |
| E33 1,000 payslips and letters that differ only in name and amount | Right paper first 471 of 476, in the first five 476 of 476: Pass | [raw](docs/plan/evidence/E33/same_form.json) |
| E34 900 questions with a rare amount, 10,000 files | First 97.2%, in the first five 99.9%; before the change 21% and 37%: Pass | [raw](docs/plan/evidence/E34/numbers.json) |
| T1 Start and memory of RAGFlow | About 2.4 GB idle: Partial | [raw](docs/plan/evidence/T01/) |
| T2 RAGFlow patch | Works: Pass | [raw](docs/plan/evidence/T02/) |
| T3 Formats | 171 of 173: Partial | [raw](docs/plan/evidence/T03/) |
| T4 Scans | Bangla 3–4% wrong characters: Measured, in use | [raw](docs/plan/evidence/T04/) |
| T5 Picture charts | Wrong labels: Fail | [raw](docs/plan/evidence/T05/) |
| T6 Embedding models | EmbeddingGemma 2, later replaced: Replaced by E1 | [raw](docs/plan/evidence/T06/) |
| T7 Search quality | 85% in the first five: Fail | [raw](docs/plan/evidence/T07/) |
| T8 Connections | 236 of 236: Pass | [raw](docs/plan/evidence/T08/) |
| T9 Access | 0 leaks in 36,839 requests: Pass | [raw](docs/plan/evidence/T09/) |
| T10 Citations | 2,240 of 2,240: Pass | [raw](docs/plan/evidence/T10/) |
| T11 Speed | 1.0–1.7 s for one person: Fail | [raw](docs/plan/evidence/T11/) |
| T12 Import | 1,000 files in 59 min: Pass | [raw](docs/plan/evidence/T12/) |
| T13 Failures, restore | Documents stuck after a crash: Partial | [raw](docs/plan/evidence/T13/) |

## Entries

### P-001 · 2026-12-24 (earlier work, before this record existed)

- **What:** read both input documents in full; read RAGFlow source at v1.1.0 (`43ee1ef65c11b15f6979c7a487fed7cc47a3da98`) and compared it with the owner's fork `main` (`149f74309023be8a1f7e9541243d56ee66153b9b`), through the GitHub API. Read-only.
- **Why:** both documents make claims that needed checking in the pinned code.
- **Result:** 11 findings, listed in the approved plan. Most important: vector search is filtered by the keyword query first; the published OCR vocabulary has no Bengali characters; an empty document list searches everything readable; keyword statistics are shared by all datasets of a tenant.
- **Decision:** pin v1.1.0; one small Go patch; extraction, exact text, citations, links and policy live outside RAGFlow.
- **Status of these findings:** read in source, not yet seen in a running system.

### P-002 · 2026-12-24 03:22

- **What:** recorded the machine's state and created the folder layout before any test.
- **Result:** pass. 5.08 GB Windows memory free, 266.7 GB disk free, Docker VM 7.68 GiB and 8 CPUs, 16 existing containers all stopped. None of them belongs to this project and none will be touched.
- **Evidence:** [T00](docs/plan/evidence/T00/)
- **Next:** download pinned images, models and test data.

### P-003 · 2026-12-24 03:36

- **What:** started image downloads and cloned the owner's fork.
- **Result:** partial. The clone passed 10 minutes and moved to the background. Measured cause: the internet link delivers about 2.6 MB/s in total (about 9 GB per hour), shared by all downloads.
- **Decision:** download in priority order rather than all at once; use the small `llama.cpp` server image as the 8-bit runtime instead of the 3.5 GB Ollama image; fetch the 4.1 GB RAGFlow TEI image only if nothing smaller can answer the TEI question.

### P-004 · 2026-12-24 03:38

- **What:** correction. An unquoted path with a space made 14 downloaded RAGFlow source files land in this project folder instead of the temporary folder.
- **Result:** fixed. The files and one empty folder tree (`Ali/`) were moved out. The three input documents were checked by hash and are unchanged.

### P-005 · 2026-12-24 04:05

- **What:** (a) downloaded the complete RAGFlow source at the pinned commit (2,114 files, 0 missing) into the scratchpad, because cloning stalled; (b) wrote the prototype Compose file, the RAGFlow patch, the gateway, extractor, importer, fixtures and test scripts; (c) saved the current client connection rules; (d) checked memory before starting any service.
- **Result:** Compose file validates; every Python script passes a syntax check; the gateway has **not** been compiled and no test has run. New source findings: the native "add chunk" API confirms before writing and only logs a failed write, so it is rejected as an import route; native error messages differ between "exists but not yours" and "does not exist", so native routes must stay private; native bulk delete can partly fail and still return normally.
- **Problem found:** Windows available memory had fallen to **0.17 GB**, below the 1.5 GB stop limit. Cause: my image downloads left about 6 GB of file cache inside the Docker VM, and Windows cannot see that it is reusable. There is no `.wslconfig` limiting the VM.
- **Action:** paused the model download and released the VM's clean file cache (`echo 1 > /proc/sys/vm/drop_caches` in the `docker-desktop` distribution; no data is changed). Available memory rose to 4.1 GB.
- **Decision:** a VM memory limit plus automatic cache release becomes a required deployment setting in the plan. Prototype services start one at a time with a memory check after each.
- **Evidence:** [prototype/](prototype/), [client rules](docs/plan/evidence/T00/client_rules_2026-12-24.md)
- **Next:** start the data services, then T1.

### P-006 · 2026-12-24 04:20

- **What:** started the stack one service at a time (Elasticsearch 8.19.4, MySQL, object store, Kvrocks, NATS, RAGFlow admin/API/ingest, embedding server) and measured idle memory in split and single-process form.
- **Result:** partial pass. All services start, the database migration completes in about 24 s, and RAGFlow's health check reports database, cache, search engine, storage and queue all OK. RAGFlow as three processes uses about 567 MB idle; as one process about 332 MB.
- **Problems found and fixed:** the Kvrocks image's built-in health check tests port 6666 while the service listens on 6379 (own check added); the embedding server's context setting reserved about 0.9 GB for nothing (reduced from 8192 to 4096 tokens, saving about 450 MB); Elasticsearch heap lowered from 1 GB to 768 MB.
- **Limits on the measurements:** the host is not quiet. A system agent and two long-running programs from another application use about three of eight CPU threads. They are not part of this project and were left alone. Every timing from here on records outside CPU load, and timings are upper limits, not best cases.
- **Decision:** a guard releases the Docker VM's clean file cache when Windows drops below 2 GB available; each release is logged.
- **Evidence:** [T01](docs/plan/evidence/T01/), [licences](docs/plan/evidence/T00/licences.tsv)
- **Next:** build the tools image and the gateway, then extraction tests.

### P-007 · 2026-12-24 04:46

- **What:** ran the first extraction test (T3), built the gateway, and ran the first end-to-end imports and searches: file → extractor → RAGFlow → gateway → MCP client.
- **Result:** partial pass. After fixes, 168 of 173 extraction checks pass. All seven hostile or damaged files were refused with a reason. English and Bangla questions return the right passage with page box, paragraph, row or cell location. An import killed partway resumed with 26 documents and 26 versions: none lost, none duplicated. A user without grants gets the same answer for a real and an invented evidence ID.
- **Failures found, all fixed unless noted:**
  1. A correctly made Bangla PDF has a **corrupted text layer** ("প্র7তি=বেদন" for "প্রতিবেদন"). The quality check caught it and used OCR.
  2. PDF text was split into fragments (my bug). Lines are now built from characters, and a page that keeps under 98% of its characters goes to review.
  3. RAGFlow **silently parsed uploads with its built-in parser** instead of our pipeline, twice over: the pipeline must declare the `json` file type, and it must include a canvas graph or publishing rewrites it into a form that datasets read as empty. The importer now refuses any upload bound to the wrong pipeline.
  4. My source reading was wrong on one point: RAGFlow **merges neighbouring items** unless a custom delimiter is set. A cut marker now gives exactly one chunk per item. The importer compares every indexed chunk with ours before a document goes active.
  5. `budget.xlsx` failed only in the full import, because stored originals have no file extension.
  6. **Still open:** OCR misreads Latin codes inside Bangla text ("MG-২০২৬" read as "1/০-২০২৬"). T4 measures this.
- **Speed problem:** Qwen3-Embedding-0.6B manages about 42 tokens/s here with 4 threads (2 threads 33, 6 threads 39), on a host with heavy outside CPU load. At that rate 1,000 documents would take hours.
- **Decision:** test two much smaller multilingual models as well: EmbeddingGemma 2 (Apache-2.0, 130M backbone) and multilingual-e5-small. Added an embedding front-end that adds model prefixes and lets a live question overtake import work.
- **Correction to P-006:** its time should read 04:16, and outside programs use about 400–550% of 800% CPU, not three threads.
- **Evidence:** [T03](docs/plan/evidence/T03/), [T06 threads](docs/plan/evidence/T06/threads_qwen3.txt)
- **Next:** T2 patch build (running), embedding comparison, OCR test.

### P-008 · 2026-12-24 05:00

- **What:** T13, backup and restore. Took a backup, then restricted one document, deleted another and removed one person's access. Restored the older backup into a separate database with its own gateway.
- **Result:** first run **fail**, second run **pass**.
  - Control, without replay: the restored copy showed the restricted document, the deleted document and 18 documents to the person who had lost access. This is the danger a plain restore carries.
  - With replay of the policy journal: all three stayed closed, and an allowed document stayed visible.
  - All 26 originals matched their fingerprints. All tables matched after one fix: timing columns stored as single-precision numbers lost digits in the dump, so they are now double precision.
- **Decision:** every access change is written and flushed to a journal kept outside the backup, before it takes effect. A restored system must replay all later tightenings before it may serve. Loosenings are not replayed and need an administrator to grant them again.
- **Also learned:** on this busy host two embedding threads are faster than four (95 against 76 tokens/s for EmbeddingGemma 2; a question takes about 220 ms instead of 450). BGE-M3 processed about 8 passages a minute while sharing the machine, too slow for thousands of documents.
- **Evidence:** [restore.json](docs/plan/evidence/T13/restore.json), [T06](docs/plan/evidence/T06/)
- **Next:** embedding quality, patched build, OCR, access test.

### P-009 · 2026-12-24 05:16

- **What:** switched the prototype to EmbeddingGemma 2, imported 46 files into two separate security domains (20 generated business files in `operations`, 26 format and hostile files in `board`), then ran the access test (T9) and the citation test (T10).
- **Result:** pass on this small set.
  - **T9:** 35 of 35 checks. 11 kinds of user, 38 documents, 1,559 requests over every tool: zero leaks. For someone without access, a hidden, a deleted and an invented identifier give byte-identical answers, and response times do not separate them (medians 14.59, 14.70 and 14.65 ms; permutation p = 0.61). A revoked right stops working on the next request, a timed right ends by itself, and three clients hammering during eight revocations never saw the document after the revocation had returned.
  - **T10:** 90 of 90 passages match the stored original text and location, 90 of 90 altered quotations are rejected, all 30 OCR passages carry the transcription notice. The first run reported 54 of 90 for text and location; that was the test comparing `72` with `72.0`, not the system. Fixed in the test and rerun.
- **T6 so far:** EmbeddingGemma 2 finds a correct passage in the first five for 92.5% of Bangla and 87.5% of English questions (40 questions and 240 passages each, passages cut to 700 characters).
- **Not run:** multilingual-e5-small. The only converted file I found cannot be loaded by the runtime ("needs to define token type count").
- **Paused:** the 2.2 GB PP-Chart2Table download. It was starving the patch build, and it also needs PyTorch, which does not fit beside the running stack. Granite-Docling is tested first.
- **Design fix found while reviewing the linking code:** only the three nearest documents were stored, so a hidden document could have taken a visible slot and shortened the list. The prototype now stores more candidates and applies limits only to what the reader may see.
- **T2 build failures so far, each fixed:** the build's downloader needs `huggingface_hub`; the linker needs an `ld.lld` name for static PDFium.
- **Evidence:** [T09](docs/plan/evidence/T09/), [T10](docs/plan/evidence/T10/), [T06](docs/plan/evidence/T06/)
- **Next:** finish the patched build, then T2 and T7.

### P-010 · 2026-12-24 06:05

- **What:** corrected two claims in P-009, finished the RAGFlow patch build, measured OCR, and repeated the access and citation tests on the patched two-search path.
- **Corrections to P-009:**
  - The citation test compared quotes with the gateway's own copy of the text, so 90 of 90 was guaranteed. It proves nothing about the original file. A new check opens the stored original with a different reader and goes to the cited place.
  - The access test did not cover a revocation *during* a search, or whether a hidden document changes what others see. Both are now tested.
- **T10, independent check:** first run **fail**, now **pass**. It found a real defect: three Bangla PDFs with a damaged text layer ("ǂকে=ন্দ্রের" for "কেন্দ্রের") had been published as good text. The page check now also looks for stray signs inside words. After re-import 222 of 222 cited places match the original (PDF, DOCX, XLSX, CSV, PPTX, HTML, JSON, Markdown, charts, scans). An old citation keeps the old text, is marked as not current, and dies when the document is restricted.
- **T9, second part:** pass. In 6 of 6 trials a right revoked 1.2 s into a search removed the passage from that same answer. Hidden documents in another domain changed 0 of 34 answers, byte for byte. Hidden documents in the **same** domain changed the order of 15 of 21 answers.
- **Decision:** a restricted document must live in its own security domain. Restricting hides it at once; the system then moves it to a sealed index and merges the old one.
- **T2:** pass. The patched server refuses contradictory flags (proof that the patch is live), the vector search returns passages that the built-in hybrid misses for 3 of 4 reworded or cross-language questions, and document filters hold on both searches. The build took about 17 minutes for the Go step.
- **T4, Tesseract:** the standard models sometimes return correct Bangla lines in the wrong order (42% character error on one page). Sorting lines by position and using the larger models gives 3.4% error on clean and 4.1% on degraded Bangla pages, 0.2% and 0.5% on English. Codes and numbers in mixed text: 39 of 40 clean, 36 of 40 degraded. **So numbers from scans must be shown as unverified transcription.**
- **T3 rerun:** 171 of 173 checks pass. The two failures are one misread Latin code in a Bangla page.
- **My own rule broken:** Windows available memory fell to 416 MB while the build linked. I stopped the other services until it finished. During later tests it stayed near 1.2 GB, under my 1.5 GB limit, while the Docker VM itself still held about 3 GB unused; Windows does not get that back quickly. I kept going because the tests use memory the VM already holds. Builds, imports and model tests no longer overlap.
- **Evidence:** [T02](docs/plan/evidence/T02/), [T04](docs/plan/evidence/T04/), [T09](docs/plan/evidence/T09/), [T10](docs/plan/evidence/T10/)
- **Next:** 1,000-file import with a kill at 300 (T12), with the speed test inside it.

### P-011 · 2026-12-24 07:50

- **What:** finished the 1,000-file import with a kill in the middle (T12), measured MCP speed during the import and afterwards (T11), then search quality (T7) and linking (T8) on those 1,000 files.
- **T12:** pass. All 1,000 files active in 59 minutes, about 1,000 files per hour, including a hard kill at 300 files and an automatic resume. No file lost, no document with two active versions, 1,122 stored passages and 1,122 index entries. The files are small (one or two passages each), so this rate does not carry over to long documents.
- **Bottleneck found:** after text reading was done, the embedding model was idle about 90% of the time. RAGFlow handles one document at a time by default, and my importer asked for the full document list several times a second (about 0.25 s each). The importer now asks once a second and only for the documents in hand.
- **T11:** pass for one user when idle, not during import.
  - Idle, 1,000 files, one user: search 659 ms median, 1,095 ms for 95%; opening a citation 20 and 30 ms.
  - Three users at once: 1,213 and 1,720 ms, over the 1.5 s goal.
  - During import, one user: 1,224 and 2,149 ms, over the goal but under the 5 s limit.
  - Other programs used about four of the eight processor threads all the time.
- **T7, first run: a real weakness.** No question asked in one language was answered from a document in the other. The vector search did find some of those passages, but same-language matches filled every place, and the usual merge formula preferred middling hits found twice over the best hit of one search.
- **Fix:** smaller merge constant, half weight for keywords unless the question names a code, and a third search over documents in the other language that gets the last two of six places. Chosen on one half of the questions and confirmed on the other half.
- **T7 after the fix** (267 questions, right answer in the first five): 227 of 267, 85%. Same-language questions, codes and tables: 171 of 171. English question, Bangla document: 15 of 16. **Bangla question, English document: 9 of 40, still weak.** Reworded English questions: 32 of 40. Table totals: 228 of 228 exact.
- **Reranker:** bge-reranker-v2-m3 needs about 19 s for 12 passages here and did not improve 10 hard questions. Rejected.
- **T8, first run: fail.** Copies and new versions were all found (45 of 45), but only 28 of 191 planted references: a code after an underscore in a file name, or in the first heading, was not recognised as the document's own. Fixed and linked again: 236 of 236 planted links, and none of the 21 extra references is wrong (they belong to copies and new versions with the same text).
- **Test errors of mine, corrected:** the speed test used a renamed client function and failed at first; the quality test counted correct table rows as wrong.
- **Evidence:** [T07](docs/plan/evidence/T07/), [T08](docs/plan/evidence/T08/), [T11](docs/plan/evidence/T11/), [T12](docs/plan/evidence/T12/)
- **Next:** access and citation tests at 1,000 documents, embedding models on one common set, service failures.

### P-012 · 2026-12-24 09:43

- **What:** repeated the access test (T9) and the citation check (T10) with about 1,000 documents, compared embedding models on one common set (T6), and killed services during imports (T13).
- **T9 at 1,018 documents:** pass. 36,839 requests by 11 kinds of user, zero leaks. A hidden, an invented and a deleted identifier give identical answers; medians 17.16, 17.16 and 17.13 ms, p = 0.99.
- **T10 at 1,000 documents:** pass. 2,240 of 2,240 cited places match the original files, read with a different program.
- **T6:** on the same 30 questions per language, EmbeddingGemma 2 puts a right Bangla passage first for 80% of the questions, Qwen3-Embedding-0.6B for 67%; both reach 90% in the first five. Qwen3 needs about 15 times longer for Bangla text (0.06 against 0.9 passages per second, with other work running) and 1.5 s for one question. Its English part was stopped for lack of time.
- **T13, first run: fail. Four real problems, all in how RAGFlow and my importer behave after a crash:**
  1. RAGFlow stopped for more than 10 minutes: my importer marked 16 waiting files as failed. Now waiting is not a failure.
  2. Search engine killed: RAGFlow failed every queued document at once (21). They import again on retry.
  3. **Database killed: RAGFlow's queue tries a job 16 times within about 0.1 s, then drops it. 16 documents were stuck for ever, one of them "running", the others "scheduled". A second parse request does nothing, and a delete request answers "success" while deleting nothing.** Remedy found: stop and ask again for "scheduled" ones; for the "running" one only a restart of RAGFlow's ingestor helped. The importer now does the first by itself; the restart was done by hand and must be automatic in the build.
  4. Whole index of one domain deleted: the rebuild first failed, because RAGFlow still said "completed". The importer refused to publish, as it should. Now it removes the old copy and sends the text again.
- **T13, after the fixes:** pass, with one limit. 40 files plus 18 earlier ones: none lost, none doubled, 80 passages and 80 index entries. A passage removed quietly from the index is noticed and repaired. With the database down every tool refuses. After losing and rebuilding the index the first result was the same for 40 of 40 questions, but the full list of five only for 29 of 40: the vector index is approximate and is built in another order.
- **Low disk:** pass. With room for only part of the files, the import paused, nothing was half stored, and it finished once there was space.
- **My mistake:** two heavy tests overlapped and Windows available memory fell to 310 MB. I stopped the Qwen3 run. Paging stayed low.
- **Decision:** RAGFlow's queue and status are not trusted. The importer owns the job list, times out by document size, re-sends, and proves every deletion by counting index entries.
- **Evidence:** [T06](docs/plan/evidence/T06/same_set.log), [T09](docs/plan/evidence/T09/access_1000.json), [T10](docs/plan/evidence/T10/independent_1000.json), [T13](docs/plan/evidence/T13/)
- **Next:** RAGFlow's own scan reader (T4), chart pictures (T5), BGE-M3 on the common set, cold start.

### P-013 · 2026-12-24 12:12

- **What:** finished the open tests of the prototype and re-checked speeds that were already in the documents. The re-check found real faults.
- **RAGFlow's own scan reader (T4):** wrong characters 4% on clean and 12% on poor English scans, 92 to 100% on Bangla and mixed pages, 20 to 43 s per page. Not usable for Bangla. [raw](docs/plan/evidence/T04/deepdoc.json)
- **Picture charts (T5): fail.** Granite-Docling finds the printed numbers but builds wrong tables, 65 to 80 s per chart. [raw](docs/plan/evidence/T05/granite_docling.json) PP-Chart2Table was not run.
- **Embedding comparison (T6), correction:** the earlier set had 3 of 30 questions without any answer. With answerable questions only, EmbeddingGemma 2 and BGE-M3 both put a right passage first for 93% (Bangla) and 90% (English). [raw](docs/plan/evidence/T06/same_set_with_answers.log)
- **Leak through timing, found and fixed:** question vectors were shared between people, so a fast answer hinted that somebody had asked the same. Now they are shared only inside one request: 643 ms for a repeated question of another person, 660 ms for a new one. [raw](docs/plan/evidence/T11/shared_vector.json)
- **Published speeds were out of date:** they were measured before the third search was added. Measured again when idle (3 runs): one user 95% within 1.0 to 1.7 s, three users 2.4 to 2.9 s. During an import up to 4.5 s (one user) and 6.7 s at worst (three users). The documents still show the old figures; they are corrected with the new design.
- **The importer froze for good.** Cause: a hook between fork and exec (`preexec_fn`) deadlocks with numpy's threads. Reproduced in a separate program. While frozen it held the access lock: **an administrator's "restrict" failed after 50 s.** Fixed: limits are set by the reader itself, the access lock is taken last, and an idle connection is dropped after 20 s. Afterwards 0.04 s for other documents and 20 s for the one in hand. Format checks unchanged, 171 of 173. [raw](docs/plan/evidence/T13/frozen_importer.json), [raw](docs/plan/evidence/T03/formats_after_limit_change.json)
- **Import against search:** a separate model process for questions, low priority for import and a rule that import steps aside gave one user 1.2 s and three users 2.6 s (95%) during an import. [raw](docs/plan/evidence/T11/during_import_yield.json) The first attempt to compare a shared with a separate model gave no result for the shared one (time limit), so that part is unproven.
- **Pass rule changed, openly:** after losing the vector index, "same answers" was changed to "same first answer, order may differ", because RAGFlow's index is approximate. The new design removes the need for this.
- **My mistakes:** I restarted a service during an import, which made two files fail; I published speeds without repeating them on the final code.

### P-014 · 2026-12-24 12:12

- **What:** redesign, approved by the owner: a new core in `system/`. The prototype stays as evidence.
- **Why:** quick read-only checks showed that most limits came from my earlier choices:
  - multilingual-e5-small reads about 11 passages a second against 0.9, and finds more right passages on the generated questions. I had listed it as "not run" and chosen the large model without it. That was wrong.
  - Elasticsearch asked directly answers in about 20 ms; most of the 0.7 s per search was the path through RAGFlow and the slow question model.
  - Reading a small file takes 0.1 to 20 ms; starting the reader takes 190 to 350 ms.
- **Decision:** rights are applied before scoring, in an index held by the gateway; RAGFlow becomes optional; one SQLite file replaces MySQL for the core; every change must beat the old version or is dropped.
- **Next:** repeat the quick checks as recorded tests with real translations.

### P-015 · 2026-12-24 13:45

- **What:** built the first working version of the new core in `system/` and measured each replacement against the prototype. Test stack `kgt`, port 8801 on `127.0.0.1`, public and generated texts only.
- **Kept, with the measured reason:**


| Part                                                                                                     | Result                                                                                                                                               | Evidence                                    |
| -------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------- |
| Small question model, 8-bit                                                                              | On real Wikipedia questions (60 per language, 6,000 passages), right passage in the first five: Bangla 90%, English 85%. Full precision: 95% and 85% | [E01](docs/plan/evidence/E01/)              |
| Local translator IndicTrans2 instead of the planned OPUS-MT                                              | Clearly better on 8 sample questions, both directions                                                                                                | not stored as a file, repeated later in E02 |
| Warm readers                                                                                             | 171 of 173 format checks, the same two failures as the prototype; small files 0.02–0.3 s instead of 0.7–1.4 s; hostile files refused               | [E03](docs/plan/evidence/E03/)              |
| Charts drawn in a PDF                                                                                    | 855 of 856 given values within 2% on two unseen sets; 113 of 120 charts answered                                                                     | [E05](docs/plan/evidence/E05/)              |
| Word and meaning lists merged on one scale, question words mended, both languages kept in the first five | Right passage in the first five 95% on the half used for tuning and 95% on the half held back. First version: 88.7%                                  | [E02](docs/plan/evidence/E02/)              |

- **Weaker than wanted, still open:**
  - English question, Bangla document: 14 of 16, the prototype had 15 of 16.
  - "Not found" is recognised for only 5 of 23 questions without an answer (first version).
- **Dropped, as the plan requires when a gate fails:**
  - Fine layer with the large model: over 600 MB of memory, 230 ms per question, worse on reworded questions.
  - Charts as pictures: far below 95% right values (for example 26 of 36). The server will hand the picture to the AI instead.
  - Quick first OCR pass: up to 77% wrong characters on a Bangla scan. Wrong text that can be searched is worse than none.
- **Import:** 1,001 files copied and registered in 27 s; about 810 searchable by words 20 s later; all 1,000, with about 190 scans, within a few minutes; meaning vectors within about 10 minutes with other work running.
- **Errors, mine:**
  - **onnxruntime 1.32 sends usage data to Microsoft by default.** My test containers for E01 had internet access before 13:20, so technical usage data may have been sent. They held only public and generated texts, and I have seen no sign that text is included. Now switched off in two ways, and the containers that read documents have no network at all.
  - A leftover test loop used processor time from about 11:20 to 12:49. Times measured in that period are too slow and are repeated.
  - Python's own SQLite (3.46.1) has a known bug that can damage a database in the mode used here. The importer now uses 3.55.
  - The 8-bit model gives a text a slightly different vector depending on which texts are computed with it. A hidden document could have influenced a visible one, so each text is now computed alone.
  - The first format run used the fast OCR models because the careful ones were missing from the volume (5 of 173 failed). Repeated with the right ones.
  - The answer key of the test set was imported as a document. Removed from the test index.
- **Next:** access test on the new core, then citations, links, tables, failures and scale.

### P-016 · 2026-12-24 15:51

- **What:** tested access, citations, connections, tables and crashes on the new core, fixed what failed, and made questions faster. Test stack on `127.0.0.1:8801`, public and generated texts only.
- **Correction to P-015:** "recognised for only 5 of 23 questions without an answer" was a fault in my test. All 20 "missing" combinations did exist in tables of the test set. With a corrected set, 15 of 15 questions about another subject are flagged, unknown place or thing words are named 16 of 16 times, and 0 of 432 answerable questions are flagged wrongly.
- **Results so far:**


| Part                                         | Result                                                                                                                                                                                  | Evidence                       |
| -------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------ |
| Access, 1,080 documents, 13 kinds of user    | 0 leaks in 18,163 requests and 220 searches for hidden text; hidden, invented and deleted IDs answer equally fast; 83 hidden documents erased: 0 of 70 answers changed by a single byte | [E09](docs/plan/evidence/E09/) |
| Rights taken away in the middle of a request | 21 of 21 cases return nothing                                                                                                                                                           | [E09](docs/plan/evidence/E09/) |
| Citations                                    | 481 passages, 3,267 of 3,267 places confirmed by other reading programs                                                                                                                 | [E10](docs/plan/evidence/E10/) |
| Connections                                  | duplicates 18 of 18, versions 27 of 27, references 191 of 191                                                                                                                           | [E08](docs/plan/evidence/E08/) |
| Totals                                       | 228 of 228 exact; totals over 55–61 files equal the sum of the single ones                                                                                                             | [E08](docs/plan/evidence/E08/) |
| Checking an answer                           | 80 right values accepted, 80 with one changed digit rejected; same for quotations                                                                                                       | [E15](docs/plan/evidence/E15/) |

- **Problems found in the system and fixed:**
  - Erasing a document left its pictures in the database.
  - The limit on connections counted restricted documents. It now counts per collection and without them; similar documents are found for each reader separately, among their own permitted documents.
  - Dates were treated as codes.
  - After many crashes in a row, two healthy scans were marked as failed. A crash no longer counts against a file until it happens while the file is read alone.
  - The self-check of vectors looked at one passage per document only. Every vector now has a checksum, and all originals, texts and vectors are checked once a day in hourly parts.
  - When the question model was away, a search waited 4 seconds. It now goes on with words alone after 0.4 seconds.
  - The translator changed digits of codes ("EQ-1869" became "1969"). Codes are no longer given to it.
- **Speed of a question:** the translation inside the server is the slowest part (170–300 ms; the search itself takes 2–4 ms). Changes:
  - Into Bangla, the model now chooses among 23,378 word pieces that occur in Bangla text, not 122,672: a third less time, same quality.
  - Into English, one candidate instead of two: same quality.
  - Windows compresses memory that is not used for a while, also the models. They are now touched every 45 seconds.
  - A person's last 32 questions are remembered for ten minutes, for that person only.
  - An AI that sends its own translation needs no local one.
- **Tried and dropped:** translating word by word from a list made in advance. It needs almost no time, but English questions found 0 of 32 Bangla documents. One candidate into Bangla was also dropped (two answers of 32 fewer in the first five).
- **Errors, mine, in the tests:** files still being imported while testing; one connection shared by several test users; hidden test files that used the same codes as visible ones, so that nothing was hidden; several test stacks at once, which overloaded the laptop and cut tests off. All repeated after the correction.
- **Limits on the measurements:** other programs use 100–400% of 800% processor time, and Windows held 4.5 GB of compressed memory. Times are therefore higher than on a quiet laptop.

### P-017 · 2026-12-24 18:35
- **What:** added isolated sections, tested daily operation, unusual files, full disk, frozen readers and damaged models; made large tables, the start and the memory use much better. Public and generated files only.
- **New: isolated sections (R-06).** `kg isolate` moves pages or a passage of a document into a document of its own that needs its own right. The rest stays invisible until the cut is complete. Older versions that contain the section can no longer be opened. If a changed file no longer has the section in exactly the same place, it is held back until the owner says where it is. Copies and quotations of the section are restricted too. 19 of 19 checks pass ([E19](docs/plan/evidence/E19/)).
- **New: totals per group.** `table_query` answers "which site had the most" for every value of a column. If a filter value does not occur, the answer says that the zero is probably not real and names values that do occur.

| Test on the current code | Result | Evidence |
|---|---|---|
| Access, 1,080 documents | 7,713 requests and 220 probes, 0 leaks; 83 hidden documents erased, 0 of 66 answers changed; no time difference between hidden, invented and deleted | [E09](docs/plan/evidence/E09/) |
| Rights removed in the middle of a request | 21 of 21 | [E09](docs/plan/evidence/E09/) |
| Unusual files, names, questions and a flood by one person | 63 of 63 | [E14](docs/plan/evidence/E14/) |
| Full disk, frozen readers, damaged models | 7 of 7 | [E18](docs/plan/evidence/E18/) |
| Setup, folders, backup, restore, update, going back | 31 of 31 | [E16](docs/plan/evidence/E16/) |
| Citations | 2,378 of 2,378 places | [E10](docs/plan/evidence/E10/) |
| Answers checked, connections, totals | 9 of 9; 18 of 18, 27 of 27, 191 of 191; 228 of 228 | [E15](docs/plan/evidence/E15/), [E08](docs/plan/evidence/E08/) |
| Formats | 171 of 173, the same two failures as before (one code misread in a damaged Bangla PDF) | [E03](docs/plan/evidence/E03/) |
| Search quality, 432 questions | right answer first 83.6%, in the first five 94.7%; 31 of 31 questions without an answer flagged | [E02](docs/plan/evidence/E02/) |
| Official MCP client library | connects, searches, opens, totals, checks | [E17](docs/plan/evidence/E17/) |

- **Problems found in the system and fixed:**
  - `kg connect` printed only the last character of the access key.
  - Restore could not read its own backup and left the system stopped. It now checks everything before it changes anything, and starts the old data again if something fails.
  - New files were noticed after up to 60 s. Now the folders are looked at every 5 s.
  - **Storing a table of 200,000 rows held the database for more than 15 s; in that time the owner could not restrict a document.** Large files are now written in small steps that nobody sees until the last one. Longest wait for a change of rights now: 2.9 s, while a 200,000-row table and a 2,000-page PDF were being stored.
  - The same table needed 1.5 GB in the importer. Now 0.55 GB.
  - Tables now store their cells by column in parts, so a total reads only what it needs (200,000 rows: 0.9 s, before 1.3–2.0 s).
  - Rows of long tables that contain no new word no longer get a meaning vector. The 200,000-row table took over 10 minutes before; the whole set of 541 files now settles in 150 s. Words and totals still find every row.
  - Excel files saved as "Unicode Text", web pages and CSV saved with the ending `.xls`, files without an ending and texts with a stray control sign were refused. They are read now.
  - `kg problems` explains each reason in words and says what to do.
- **Start and memory.** The search index was rebuilt from the database at each start. Finished blocks are now kept as checked files and mapped into memory:

| Passages | Start before | Start now | Memory of the gateway before | now, idle |
|---|---|---|---|---|
| 400,000 | 200 s on the busy laptop, 73 s on a quieter one | **0.4 s** | 1,011 MB | **31–97 MB** |
| 1,000,000 | 128 s (first time) | **0.8 s** | 971 MB | up to 900 MB in use, which the system can take back |

  A damaged, missing or outdated block is made again from the database.
- **Speed on a million-passage scale** (real Wikipedia texts, half of two texts joined; real vectors), 95% of questions:

| Passages | The AI sends its own translation: 1 person | 3 at once | Local translation: 1 person | 3 at once | Question with a code |
|---|---|---|---|---|---|
| 400,000 | 138 ms | 207 ms | 352 ms | 1,092 ms | 3–4 ms |
| 1,000,000 | 368 ms | 410 ms | 569 ms | 1,235 ms | 4–7 ms |

- **Targets missed:** 0.3 s for one person and 0.5 s for three are met at 400,000 passages when the AI sends its translation, and missed when this laptop translates. The targets stay as they are.
- **Errors, mine:** a helper of the tests reported "running" for a stopped system; the test of connections asked faster than the limit of 20 requests a second and showed 54 ms instead of 3; I first suspected the network and changed the gateway for it, found no effect and removed the change.

### P-018 · 2026-12-24 19:15
- **What:** repeated the crash and damage test (E13) on the current code, made it harder, and rewrote the plan documents for the system that was really built.
- **E13, first two runs: fail.** Three faults, all in the repair of silent damage:
  1. An original and its text were damaged at once: the file stayed "failed" although a good copy had arrived. Now every original is compared with its checksum before it is read.
  2. A damaged vector was made again from a text that was damaged too. The text was repaired later, the wrong vector stayed, with a valid checksum. Now a vector is only made from a text that fits its checksum.
  3. Repairing a text made a new version. Old citations then pointed to the old, damaged one. Now only the damaged rows are replaced, in their place, and the result must match a new checksum over the whole version (texts, tables, pictures). Before, the source texts and tables behind the search texts were not checked at all.
- **E13, third run: pass, 18 of 18** ([raw](docs/plan/evidence/E13/faults.json)). 60 kills during an import: the same 42 documents, texts, tables and vectors as without kills. Then damage in 30 search texts, 12 source texts, all tables, 40 vectors and one original: all made again, no new versions, all citations unchanged.
- **Error, mine, in the test:** it "damaged" an index block that did not exist at that moment. It now makes sure that there is one.
- **Documents:** requirements and decisions now show for each decision what became of it, with 20 new ones for the new core. Master plan, validation plan and the prompt for an AI developer describe the real system. Numbers from the size test and the long run are still missing.
- **Licences** of everything in the new core recorded ([E00](docs/plan/evidence/E00/)).
- **Next:** 10,000 files with somebody asking all the time, then access, citations and quality at that size, then the eight-hour run.

### P-019 · 2026-12-24 21:15
- **What:** an independent reviewer (a fresh AI session that had not written the code) read the whole code before the long tests. It reported **36 findings, 18 of them serious.** I stopped the 10,000-file test and fixed them first, because every change of the code makes the long tests worthless.
- **The most serious ones:**
  - A section could be opened by giving the commands in another order: restrict, isolate, unrestrict.
  - Charts, notes and pictures of an isolated sheet or passage stayed in the open part, because they were stored at the end of the document.
  - Copies and quotations that existed before the isolation stayed open.
  - A closed document came back under another name when a file first failed to be read, when its reading was approved, or after a restore.
  - `12,50` was read as 1250. In old Excel files the error `#DIV/0!` became the number 7. Merged cells moved values into the wrong column.
  - Contradictions between documents were shown with the two sides exchanged.
  - A switched-off person still received the answer to a question that was already running.
  - One text file without empty lines could block all imports for hours.
- **Proof that these were real:** the new reading test (E23) fails 45 of its 69 checks on the code before, and none on the code now ([E23](docs/plan/evidence/E23/)).
- **New test for everything the owner can do to close something (E22):** all orders of commands, copies, quotations, approval, refusal, erasing, links, a backup inside a watched folder, renaming, and going back to an old backup. Meanwhile a reader without the right asks for every closed word without a pause. **43 of 43 checks, 39,018 requests, no hit** ([E22](docs/plan/evidence/E22/)).
- **Also new:** `kg` refuses to put a backup into a watched folder or to take one in; the backup compares old copies by checksum, not by size; `kg connect` refuses names that nobody has and keeps an end date; the test question of every minute is now a real search for a real sentence, as a person without rights.

| All tests again, on the fixed code | Result |
|---|---|
| Access, 1,080 documents (E9) | 28 of 28 checks, 0 leaks, 0 of 82 answers changed after 83 hidden documents were erased |
| Rights removed in the middle of a request (E9) | 21 of 21 |
| Citations, compared by another program (E10) | 7,353 of 7,353 places, now also notes, charts, pictures and merged tables |
| Search quality (E2) | unchanged: first 83.6%, first five 94.7%, no answer 31 of 31 |
| Formats (E3) | 171 of 173, the same two as before |
| Faults, unusual files, commands, full disk, sections, answers (E13, E14, E16, E18, E19, E15) | 18 of 18, 63 of 64, 38 of 38, 7 of 7, 19 of 19, 9 of 9 |
| Fresh import of 1,088 files, with vectors | 530 s |

- **The one that is not passed (E14):** the longest wait for a change of rights during an import was 5.2 s instead of at most 3 s, while a calculation of mine used all processors at the same time. In the run without it the check passed. To be repeated on the final code.
- **Errors, mine:** two checks expected behaviour that had been changed on purpose; the first version of E22 used one sentence in several files, so the system rightly closed them all. When such a file is closed, `kg problems` now keeps showing why.
- **Next:** a second independent review that attacks the running system, then the freeze and the long tests.

### P-020 · 2026-12-24 23:40
- **What:** a second independent reviewer attacked the **running** system with own scripts, as an owner who makes mistakes, as a reader without rights and as somebody who wants to disturb others. It reported **23 findings.** All are fixed, and its scripts were run again on the new code.
- **The most serious ones:**
  - A few very heavy questions of one person switched off the search by meaning for everybody. A calculation with 20,000 conditions used up the memory of the gateway.
  - One damaged line in the record of rights made every later change disappear silently.
  - Merged cells repeat their value in each row. When the first row was isolated, the value stayed in the others.
  - A chart on an open sheet still showed the values of an isolated sheet.
  - After "rejoin" and a new "isolate" with the same name, old rights on the section came back.
  - An open file that was overwritten with nearly the same text as a closed one stayed open.
  - Rows that are totals themselves were added up again; dates with a time fell out of "until 31 March"; end dates were meant in the time of Greenwich.
- **Now:** limits on the work of a person, not only on the number of requests; a damaged record is saved line by line and says what is missing; each cell knows where its value came from; answers about tables name total rows, hidden rows and copies.
- **The reviewer's scripts again:** 64,704 requests during isolating, copying and changing: 0 leaks. 300 hidden documents with the same words, codes and tables: 102 different answers, not one byte changed. Kills in the middle of isolating: nothing visible. 12 of 12 and 25 of 25 questions of others answered in full while one person attacked.

| All tests on the new code | Result |
|---|---|
| Closing things (E22), reading (E23) | 63 of 63 with 43,188 requests and 0 hits; 98 of 98 |
| Access (E9), rights removed in the middle of a request | 27 of 28, 21 of 21 |
| Citations (E10), faults (E13), unusual files (E14), commands (E16), sections (E19), broken surroundings (E18) | all places; 18 of 18; 64 of 64; 38 of 38; 19 of 19; 7 of 7 |
| Search quality (E2), tables and links (E8), answers (E15), formats (E3) | unchanged; all; 9 of 9; 171 of 173 |
| Compact codes (E1), new: 106,453 different real passages, 1,198 questions of people | 99.95% of the exact ten nearest, gate 99% passed ([raw](docs/plan/evidence/E01/codes.json)) |
| Real questions of people on 119,755 real passages (E21) | right passage in the first five: Bangla 89.8%, English 98.2% ([raw](docs/plan/evidence/E21/real.json)) |

- **The one that failed in E9:** a repeated question took 61 ms instead of at most 60, while other tests ran beside it. One single measurement was too little; the test now takes the median of nine. To be repeated.
- **Found by the tests themselves, fixed:**
  - `kg backup` and `kg forget` did not recognise a folder that was written in the short form of Windows (`<USER>~1`), so a backup could have been put into a watched folder. The watcher would have refused it, but the first lock must hold too.
  - After an update the search index was always made anew: 4 minutes without answers with 400,000 passages, and `kg` gave up after 3. Now it is kept unless the part that makes it has changed, and `kg` waits and says why.
- **Three checks were wrong, not the system:** quotations cut in the middle of a word are refused on purpose now; taking back a right that does not exist is an error on purpose.
- **Frozen:** the state of the code from here on is in [state.txt](docs/plan/evidence/freeze/state.txt). The long tests run on it.
- **Next:** 10,000 files with somebody asking all the time.

### P-021 · 2026-12-25 03:21

- **What:** looked for bottlenecks with 10,000 files in the library, removed those that paid off, added a second lock for access and two new access tests. Every idea was measured; three were dropped.
- **Correction of this file:** at 01:17 an older state of this file had been saved over the newer one, probably from an open editor. The entries P-017 to P-020 and a part of P-015 were gone. They are back, word for word, from the record of the session.

| Bottleneck | Cause | Change | Before | After |
|---|---|---|---|---|
| Meaning search is ready late; the import gets slower with every file | Before each document, the vectors program looked through all imports for the next one | An index, and several short documents share one round | 2.1 s to choose a document, about 0.45 documents/s at 10,000 files | 0.004 s, about 23 documents/s |
| Storing a file, inside the time in which nobody else can write | Comparing with similar documents read the whole list of documents | The query names the document | 30 ms per comparison at 12,000 documents, growing with the library | below what the test can see |
| Listing documents | 10,000 titles were put in order again for every page | Put in order once per picture of the rights | 66 ms a page | 3 ms |
| Reading the 40 best passages again | One after the other | Four at a time | AI translates, one person: p50 42, p95 54 ms | 33, 42 ms |
| Three people without a translation from their AI | One translation at a time, with two processor threads that did not make it faster | Three side by side, one thread each | p95 832 and 882 ms | 654 and 623 ms |

- **The import is now limited by reading scans.** About every third PDF of the test set has a damaged Bangla text layer and is read as a picture: 2.3 s of processor time each, 0.8 a second with all processors. More readers at once (4 and 5 instead of 3) did not change that.
- **Tried and dropped:**
  - *Translate only when the search in the question's own language has no clear answer.* With a strict limit nothing was saved. With a looser one, Bangla questions lost their English documents (first five: 10% down to 0% in a comparison with a wrong set of rights, which made all numbers low but the loss clear) ([raw](docs/plan/evidence/E02/skip/)).
  - *Freeze the readers for a third of a second when somebody asks.* Answers 15–25% faster, but scans are read at half the speed while somebody asks. The targets are met without it.
  - *Update rights and word counts instead of working them out again after each file.* It would save about 10 ms for the first question after a change, in the most delicate part of the code. Not worth the risk.
- **New: a second lock.** Just before an answer leaves, the database is asked whether this person may read each document and citation in it, with rules written a second time in another language. If the two locks disagree, nothing leaves and all answers stop until the owner says `kg unlock`. Cost: 0.8 ms (p95 1.2). Once a minute the two are compared for everything that one random person may read.
- **The second lock stopped the system on its first day, and rightly so, because of my mistake in it:** for an answer that names no document (checking a quotation) it asked about an empty value and said no. My unit test had avoided exactly this case. Fixed, and the case is tested now.
- **New test E24, the referee:** a separate program works out from the written rules alone what each person may see, does random things as the owner, and compares every tool with its own result. 275 actions with 86,817 requests: every person saw exactly what they may, not more and not less. Then 2,623 changes of rights (17 a second) with 43,199 requests, during an import and five kills: 0 leaks ([raw](docs/plan/evidence/E24/referee_a.json)).
  - Its first alarms were mistakes in the test: the same texts in two runs (the system closed them as copies of closed documents, as it should), and requests judged before the change was confirmed.
- **New test E26, forged access:** 399 changed tokens, 4,040 changed citations, 27 broken or huge requests, web pages, and 15,000 time measurements. Two things were tightened: a citation had four spellings that all opened it, now one; and the gateway now refuses requests that were addressed to another computer's name. Hidden and invented documents take equally long (difference below 0.03 ms) ([raw](docs/plan/evidence/E26/forged.json)).
- **New test E27 and a unit test:** no query on the way of a question or a file may walk through a whole table. So the first two bottlenecks cannot come back unnoticed. They found two more missing indexes ([raw](docs/plan/evidence/E27/plans.json)).
- **Speed with 10,000 files stored, 2,001 of them readable,** 95% of answers: when the AI translates 46 ms for one person and 82 ms for three at once; translated here 363 and 586 ms, so the targets of 300 and 500 ms are still **missed** there. The comparison under equal conditions follows with E12.
- **Errors, mine:** two speed comparisons were worthless because the gateway still remembered the same questions, or because vectors of a large file were being calculated. Both were repeated; the speed test now starts with a fresh gateway.
- **Next:** all tests on the frozen code ([state](docs/plan/evidence/freeze/state.txt)).

### P-022 · 2026-12-25 04:10 · All functional tests on the frozen code, then again with 10,000 files

- **What:** every functional test on the frozen programs, 03:20–03:51, two at a time ([list](docs/plan/evidence/freeze/all_tests.txt)). Then quality, citations, forged access and query plans with 10,087 documents.
- **Result with 1,000 files: pass,** with one test repeated. Search quality 83.6% first and 94.7% in the first five, as before; 7,527 of 7,527 citation places; 228 of 228 totals; 18,163 access requests and 42,419 forbidden questions without a leak; 60 kills without a lost file.
- **E19 failed once in 19 checks:** "put back: visible again". The state in the database was right. The test asked in the moment between storing the text and loading it into the search, which happens every tenth of a second. The test now measures this time (0.1 s) instead of allowing none; three further runs passed.
- **E3 still misses 2 of 173 checks:** letters of one Bangla page that is read from its picture. Known limit.
- **Result with 10,000 files: pass so far.** The right passage first for 98.8% and in the first five for all 240 questions (there are no questions across languages in this larger set); every checked citation place right; no query walks through a whole table.
- **Next:** access and referee with 10,000 files, and an independent reviewer who attacks a running copy.

### P-023 · 2026-12-25 04:45 · The third independent review said "not ready", and was right

- **What:** a reviewer who knew nothing of my results attacked a running copy for about an hour. My own tests had all passed. The reviewer still found six critical faults, six serious ones and several smaller ones. All were shown with a script, none was only a suspicion. The code was therefore no longer frozen: every test result in P-022 belongs to the older code and is repeated.

| Fault found | Consequence | Now |
|---|---|---|
| A change was undone after a paragraph had been isolated | The old version came back with the isolated paragraph in it | Versions closed for good no longer count as "was readable before"; closed texts are looked for in every returning version |
| Old content of a restricted file, stored under a new name | Open to everybody | A new file is also compared with all earlier versions of closed documents |
| A section was isolated by its page number while a changed file waited, or the library was restored from an older copy | The wrong pages were cut out, the secret ones stayed open | The page number counts only for the file that the owner saw. For any other the document stays closed until the owner says again where the section is |
| PDF pages whose visible part does not begin in the corner | Lines lost, tables stored twice, wrong places, a leak when a part was isolated | Every page is first brought into the position in which it is seen; then both reading programs see the same places |
| PDF pages that are turned | Read letter by letter | The same, for 90, 180 and 270 degrees, and for text that runs sideways |
| Erasing for good while a large new version was being written | Text was left in the database; the first and last words of an isolated section stayed in the rights record | The rest is erased, also after a restart; only a checksum of those words is kept |
| One value of 20 MB in a file | One search could end the gateway | Long pieces are divided |
| Questions whose sender hangs up | Search by meaning was off for everybody | An abandoned question keeps its place until the work is really over |
| Large calculations could not be stopped | One person could keep the processor busy | They stop when the sender hangs up, or after 20 s |
| Only the right to search or only to read, on a linked document | "Busy" for ever, which hinted at a hidden document | Links are named only with both rights |
| `check_answer` said "supported" for 500 when the source said −500, for parts of dates and codes, and for years in file names | False certainty | Signs, dates, codes and quotations are compared as a whole |
| Totals over two tables below each other, over rows that are totals themselves, or after a quotation mark that was never closed | Wrong sums without a word | Two tables are two tables; rows with totals are named; the file with the quotation mark waits for the owner |

- **Also:** invisible characters no longer hide a copied text. `10kg` finds `10 kg`, `COVID-19` finds `covid19`, `investment` is found when it was divided at the end of a line. 10⁶ is no longer 106. Crossed-out text is marked `~~900~~`, hidden Word text is flagged.
- **What the reviewer could not break:** the second lock, forged citations, quotations put together from pieces, and plainly copied paragraphs.
- **New test E28:** every fault of the review as a test on a running copy, 65 checks. The reading tests E23 pass again with 98 of 98.
- **Errors, mine:** E28 first failed on its second run, because the system closed the texts as copies of what the first run had closed. That is right; the test now begins with fresh data.
- **E24 with 10,000 files, still on the older code, had one deviation:** after "undelete", one list did not yet contain the document. It was missing, not leaked. Opening something reaches the gateway within about a tenth of a second, later on a busy computer; closing has no such delay. The test now counts these cases separately and looks again after a second. It went through 475 random actions with 152,649 requests, then 6,649 changes of rights (16 a second) with 78,768 requests, 1,440 imported files and 15 kills: 0 leaks ([raw](docs/plan/evidence/E24/referee_10k.json)).
- **Known and left:** two tables side by side on one sheet are read as one. Amounts written as "(50)" or "75-" are not taken as numbers; they are counted as rows without a value. Names of isolated sections and files stay in the rights record after erasing.
- **Next:** all tests again on the new frozen code ([state](docs/plan/evidence/freeze/state.txt)), and a fourth reviewer for the changed parts.

### P-024 · 2026-12-25 05:55 · All tests pass, and a fourth reviewer still finds 18 faults

- **What:** all functional tests on the code of P-023, and beside them a fourth independent reviewer who looked at the parts changed after the third review and at parts nobody had looked at yet.
- **Tests:** search quality unchanged (83.6% first, 94.7% in the first five), 7,527 of 7,527 citation places, 0 leaks. Three failures, all of time or of the test:
  - *Adding up 200,000 rows took 4.3 s instead of about 1 s.* My fault: the wider search for rows that are totals looked at every cell in the slow way. A quick look now comes first: 0.6 s.
  - *Asking again took 91 ms.* Three copies of the system were running at once. Repeated below.
  - *E10 did not find its new file in the moment after the import.* Repeated below.
- **The most serious findings of the reviewer,** each shown on a running copy:

| Fault | Consequence | Now |
|---|---|---|
| The name of an isolated section was used again for another part, or a second section was cut out of the first | Until the cut, and through old citations also after it, the wrong person could read the old part. Neither lock noticed, because both asked only about the document and not about its sections | While any section of a document is not cut out, the document and all its sections are hidden, in both locks. Older versions of all sections are closed |
| A file with the same rows as an isolated sheet | Stayed open if its rows were short | Closed as well |
| One `kg isolate ... from ... to` on a table of 40,000 rows | Held up all imports for ten minutes | 16 s; a small file waits 4 s meanwhile |
| Dates seen in ordinary words: "20 marketing people" counted as proof for 20 March | Wrong "supported" | A month must stand alone; "may" counts only as "May" or with a year |
| Two stray quotation marks in a CSV file | Rows B to E were lost in one cell; sum 25 instead of 175 | Such a file waits for the owner |
| Two files that differ in one value, added together | No warning | The answer names both |
| Two editions of a handbook | An answer that stands in only one of them was left out when the other ranked higher | It keeps its place if it answers more of the question |
| Crossed-out numbers | Counted as evidence | They no longer count. Crossed-out cells in Excel are recognised too |
| Charts with two scales, repeated names, metres or decimal commas | Wrong values | No values |
| Old Excel files | Hidden rows not reported, two tables taken for one | As in new Excel files |
| `kg backup` after erasing a document | Ended with an error; going back brought the erased original back into the store | Both fixed |

- **Also:** `related` and calculations over several files name only documents that the person may also find by searching. CO2 finds CO₂. Text beside the visible page of a PDF is left out and reported. An erasing that is interrupted by a crash is finished at the next start.
- **What this reviewer could not break:** kills during five kinds of owner commands (45 commands, nine rounds), the record of rights compared with the database, rights with end dates and groups against a separate model, turned pages, 2,224 cancelled requests.
- **Tests grown:** E23 to 112 checks, E28 with six new parts.
- **What I learn from it:** four reviews found 36, 23, 16 and 18 faults. My own tests had passed before each of them. New code written in a hurry was the most fertile place, so from here on nothing is added any more; only faults are fixed.
- **Known and left:** white or invisible text in a PDF is read like any other, because scanned files use it for good reason. Hidden text inside a Word table is reported for the file, not for its row. Form fields whose value is stored in a parent field are not read.
- **Next:** all tests once more on the new state of the code ([state](docs/plan/evidence/freeze/state.txt)).

### P-025 · 2026-12-25 06:40 · All tests on the final code

- **What:** every functional test once more, after the corrections of P-024 ([list](docs/plan/evidence/freeze/all_tests.txt)).
- **Result:** pass. Access 28 of 28 and 21 of 21 when a right is taken away during a request, closed texts 63 of 63 with 41,006 forbidden questions, sections 19 of 19, faults of the reviews 117 of 117, difficult files 112 of 112, odd files 64 of 64, kills 18 of 18, commands of the owner 38 of 38, citations 7,435 of 7,435 places. Search quality is unchanged: 83.6% first, 94.7% in the first five.
- **Not perfect:** 171 of 173 format checks. Both misses are single letters of one Bangla page that is read from its picture. This was so before.
- **Citations (E10) failed at first, three times, always because of the test:**
  - A test file with 20,000 headings had come in from another test. Its vectors take a quarter of an hour, longer than E10 waits. It is no longer handed over.
  - The comparing program did not know two things that the system does on purpose: crossed-out cells are marked `~~100~~`, and values of a drawn chart are not written in the file as text.
  - The test used the same file name and text again after deleting it. The system keeps such a copy closed, as it should.
- **Seen on the way:** a new file is found by its words 0.2 to 0.3 s after its import is finished. When a file is replaced, it can be missing from results for a fraction of a second between the old version and the new one. A wrong or mixed version never appeared.
- **Once, `fetch` gave no evidence** in the first moment after a new user was created, while another copy of the system was being killed again and again beside it. I could not repeat it in 445 requests. The test now waits up to 5 s in such a case, and prints how long it took. It has not happened again.
- **Next:** 1,000 to 10,000 files on this code, then access, citations and the referee at that size.

### P-026 · 2026-12-25 08:35 · 10,000 files on the final code

- **What:** 1,000 to 10,000 files imported anew with the final code while somebody asked a question every second (E12), speed for 1, 3 and 20 people (E11), then quality, citations, forged access, database plans, access and the referee at that size.
- **Import:** the bottleneck of P-021 is gone. An hour counts until each file can also be found by meaning.

| Files in the library | Files an hour before | Now | 95% during the import, AI translates | 95%, translated here |
|---|---|---|---|---|
| 1,000 → 3,000 | 6,751 | **8,926** | 175 ms | 795 ms |
| 3,000 → 5,000 | 5,433 | **8,299** | 161 ms | 759 ms |
| 5,000 → 7,500 | 3,753 | **8,245** | 177 ms | 771 ms |
| 7,500 → 10,000 | not measured | **7,996** | 207 ms | 810 ms |

- **What got slower:** questions during the import. The import now uses the processor that used to wait for the database. Before, 95% took 205, 152 and 155 ms when the AI translates, and 835, 595 and 537 ms when translated here (first three rows). The target is 500 ms, met when the AI translates and missed otherwise.
- **Speed with all 10,000 files readable,** 95% of answers: AI translates 94 ms for one person, 100 ms for three, 704 ms for twenty. Translated here 365, 683 and 3,327 ms. Questions with a code 10 ms ([raw](docs/plan/evidence/E11/final.json)).
- **Targets missed, and shown as missed:** translated here, one person (300 ms), three at once (500 ms) and during an import (500 ms). The earlier figure of 363 and 586 ms was measured with only 2,001 of the files readable; this one is the fair one.
- **Correct at that size:** search 99.2% first and 100% in the first five, 31 of 31 "not found"; citations 21,894 of 21,894 places; forged access 18 of 18; referee 0 differences in 149,965 requests after 467 random actions, and 0 in 86,560 requests during 6,161 changes of rights, 1,640 imported files and 15 kills.
- **Two alarms, both looked into:**
  - *E27 reported a query that walks through a whole table.* It runs once, when the importer starts, and takes 8 ms. The test had an exception for it that no longer fitted after P-024 changed the query.
  - *E9 reported that a hidden code took longer than an invented one: 8.08 against 7.55 ms.* This would be a way to learn that a hidden document exists, so I took it as a fault until shown otherwise. The cause was the comparison: the invented codes had one digit more than the hidden ones and therefore fewer readable codes that look alike, which the answer names. With codes of the same length and the same number of look-alikes, 1,950 questions of each kind gave 8.75 against 8.69 ms (p = 0.40) and 8.27 against 8.23 ms (p = 0.61). After the hidden documents were erased for good it was 8.12 against 8.09 ms. No difference can be shown. The test now chooses its codes that way.
- **Next:** both corrected tests again, then three hours of normal life with 10,000 files.

### P-027 · 2026-12-25 08:55 · A clean installation, from nothing to a restored library

- **What:** the way a new owner goes, on port 8800, with a model store of its own, so that everything was really downloaded. 18 small generated files.
- **Result:** pass, without a manual step.
  - `kg setup` took 14 min 39 s, most of it for the models, while the endurance run was working on the same computer. The programs themselves were partly in Docker's store already; on another computer building them takes longer.
  - `kg add` took in 18 files within 45 s. `kg doctor`: everything in order, 18 of 18 test questions.
  - A real MCP program (Python SDK) connected, searched, opened a citation, noticed a wrong digit and added up a table exactly ([raw](docs/plan/evidence/E17/clean_install.json)).
  - An English question found the Bangla lease in 154 ms, a Bangla one in 131 ms, a code in 3 to 5 ms. A question without an answer got "Probably no answer".
  - After the backup the lease was restricted. Going back to the backup did **not** open it again. A file added after the backup was taken in again by itself.
  - Stop, start and the self-check afterwards: in order.
- **Removed:** the trial data, its containers and its own copy of the models. The finished programs (`v1`) and the checked models stay, so that the owner's own `kg setup` takes seconds.
- **For the owner:** `kg connect NAME` prints the line for Claude Code. It contains a secret token, so the owner runs it.

### P-028 · 2026-12-25 09:35 · The referee reports a difference, and is wrong itself

- **What:** while the endurance run was going on, the referee test (E24) with another random seed on a second copy.
- **Result:** one difference in 400,114 requests: `related` named a document that this person should not see. I treated it as a leak and stopped everything else until the cause was known.
- **Cause, shown by the records of rights and of answers:** a refusal for this document ended at 02:57:38.000 (Greenwich). The answer that named the document was given at 02:57:38.128. The same question 1.2 s earlier did not get it named. **The system was right to a tenth of a second.** The referee had worked out the rights at the beginning of its look, and on the busy computer the look lasted two seconds.
- **Changed:** only the test. A look during which a right begins or ends by itself is now repeated.
- **The rest of that run:** 801 random actions, 8,966 changes of rights under load, 1,960 imported files, 21 kills ([raw](docs/plan/evidence/E24/referee_seed4242.json)).
- **After the correction, with a third seed:** pass. 645 random actions with 229,181 requests, then 6,160 changes of rights with 96,799 requests, 1,400 files and 15 kills: 0 differences ([raw](docs/plan/evidence/E24/referee_seed777.json)).
- **Next:** the end of the endurance run.

### P-029 · 2026-12-25 11:50 · Three hours of normal life

- **What:** the endurance run (E20) with 10,086 documents at the start and 13,866 at the end: three people ask all the time, 25 new or changed files every minute, and every 20 seconds a document is closed, tried and opened again.
- **Result:** pass. 19,555 requests, 459 changes of rights, 170 batches of files, 3,780 documents added. 0 leaks, 0 errors, 0 restarts, 0 killed programs. Everything was imported 0.2 s after the end. Database and record of rights agree ([raw](docs/plan/evidence/E20/soak.json)).
- **Shorter than planned:** 3 hours, not 6 as planned today and not 8 as the release gate demands. The repeated tests after the two reviews took the time. The gate G-SOAK is therefore *partial*, not passed. `python -u tests/e20_soak.py soak.json 8` runs the long one.
- **Speed:** in the third hour, when nothing else of mine was running, 95% of answers took 130 ms when the AI translates and 511 ms when translated here (target 500, missed). In the first two hours the clean installation and the referee test ran on the same computer: 458 and 1,344 ms in the first.
- **Memory:** brain, importer and reader level. The gateway's average rose from 101 to 152 to 167 MB while the library grew. After a restart it needs 42 MB. A slow leak cannot be excluded after three hours. All programs together: 1.0 GB after a start, 1.3 GB at the end. The target of 1 GB is met only after a start.
- **Newly noticed: totals over many files are slow.** Over 780 files it takes about 1 s on a quiet computer, and up to 9 s during imports. The answer lists every file used, 70 KB, which is a lot for an AI program to read. I did not change it, because every test above belongs to this state of the code. It is the first thing to improve next.
- **Next:** fill in the results, clean up, report.

### P-030 · 2026-12-25 12:10 · Corrections before the end

- **Memory, corrected:** P-029 said that the gateway's memory rose "while the library grew". That is not the reason: after a restart it needs 42 MB for the same library. A new test asked 66,564 questions in 9 minutes without any import: 59 → 125 MB, slower towards the end, not yet level ([raw](docs/plan/evidence/E20/memory.json)). Probable reason, not proven: each connection to the database may keep 16 MB of pages, so the growth has an end. The point "no growing memory" of the gate is therefore open, and the target "less than 1 GB when idle" is missed: 1,012 to 1,035 MB after a start, 1,298 MB after three hours.
- **The command in P-029 for the 8-hour run was incomplete.** Right, and tried for two minutes: `SNAP=snap10 bash tests/snap.sh load`, then `python tests/e20_soak.py soak_8h.json 8`, both in `system`.
- **Search quality and speed belong together:** the 83.6% and 94.7% (E2) were measured with the translation of this laptop, not with that of an AI program.
- **Kept in the project, because results depended on files outside it:** the runner for 10,000 files (`tests/big.sh`), its key files, the time comparison of P-026 (`tests/e26_time.py`, [raw](docs/plan/evidence/E26/hidden_codes_time.json)) and the memory measurement ([raw](docs/plan/evidence/E11/idle_10k.json)).
- **The code of the system did not change** since the tests began: the checksum of P-024 is still the same.

### P-031 · 2026-12-25 12:20 · Cleaned up, state at the end

- **Removed:** 41 containers of my tests and of the RAGFlow prototype, their volumes and networks. The owner's other containers (dv, <other-project>, <other-project>, <other-project>), images and volumes were not touched. Nothing of this project is running.
- **Kept, so that every test can be repeated (about 1 GB, plus 1.4 GB of models and 1.8 GB of build cache):** the generated test files (`rfprobe_store`), the saved libraries with 1,000 and 10,000 files (`kgt_snap_*`, `kgt_snap10_*`), `kgt_files`, the image `rfprobe-lab:dev`. Tried: the library with 10,000 files starts from them.
- **To remove the test data as well:** `docker volume rm rfprobe_store kgt_files kgt_snap_data kgt_snap_originals kgt_snap10_data kgt_snap10_originals`, then `docker rmi rfprobe-lab:dev kg-gateway:dev kg-core:dev`.
- **Images of the first design, no longer needed, about 7.7 GB:** `docker rmi rfprobe-ragflow:v1.1.0-p1 rfprobe-gateway:dev infiniflow/ragflow:v1.1.0 docker.elastic.co/elasticsearch/elasticsearch:8.19.4 mysql:8.0.40 apache/kvrocks:2.16.0 nats:2.14.2 pgsty/silo:RELEASE.2026-08-06T00-00-00Z ghcr.io/ggml-org/llama.cpp:server`. Not done by me, because another project could use one of them.
- **Judgement:** ready for a trial with documents that are not sensitive, with somebody watching. Not yet for sensitive documents. Open: 8 hours without a break, a fresh reviewer for the corrections of the fourth review, real files of the owner (phase 9), real Bangla scans (phase 10), and the speed when the question is translated here.
- **Next:** `kg setup`, then phase 9 with about 100 files that are not sensitive. First improvement: shorter answers for totals over many files.

### P-032 · 2026-12-25 17:55 · Second round: what a real AI does with the library

The entries P-032 to P-037 were written together at 17:55. The work was done from 12:40 to 17:40, each step measured before and after.

- **Task from the owner:** fix the known issues, give the AI a table of contents that shows only what its user may see, examine and improve how new information connects with old, examine and improve how an AI and the system work together, make totals over many files fast, then run 8 hours.
- **New test E29** (`tests/e29_agent.py`, `tests/office.py`): Claude Haiku gets only the tools of this library, 64 generated office files in English and Bangla, and tasks with known answers: single facts, totals, "which version is valid", facts from two documents, "what is in here?", questions without an answer, questions about documents hidden from it.
- **Baseline, first version:** 40 of 41 right. Per task 15,209 characters read, 58,263 tokens, 11.7 s, 5.6 turns.
- **After the changes below, same 41 tasks:** 9,454 characters (−38%), 44,707 tokens (−23%), 9.2 s, 4.8 turns. All 50 tasks (9 are new): 49 marked right. The one marked wrong was a fault of the test (it expected 56 documents, 62 is correct), so 50 of 50. No leaks.
- **Not good yet in that run:** 94 of 109 citations could be opened. The other 15 were not citations: the AI had cited the number of a calculation, or the name of a collection. Cure: the field is now called `id_for_check_answer`, and `fetch` explains the mistake. Whether that helps is measured with new tasks (seed 2).
- **69 of 73 searches** came with a translation by the AI. This is the fast way: no translation on this laptop.
- [Raw results](docs/plan/evidence/E29/)

### P-033 · 2026-12-25 17:55 · A table of contents for the AI

- **New tool `contents`** (`gateway/contents.go`), three levels: the library; a collection or folder; one document with its headings (each with a citation), tables, versions and connections. Names that differ only in numbers become one line ("register #-#.csv, 575 documents"). It can be filtered by words in the name and by day.
- **When an AI connects,** it receives the outline of what its user may read, under 2,000 characters.
- **Rights:** every number and every name is made only from documents that the person may both find and read. The name of a collection is told only to somebody with a right to that collection. The second lock checks every document of the map before anything is sent.
- **Found while testing:** `contents` answered "busy" while files came in, because the map covers all documents and one of them always changed. Now an answer that gives only names and numbers may come from a moment when the replaced version was still valid. Rights are still checked at the end.
- **Speed with 10,000 files:** 95% within 82 ms (target 100). The first call after a change of rights takes about 214 ms. While files are imported: 234 ms, slowest 492 ms, no errors. Answers up to 4.4 KB (target 8).

### P-034 · 2026-12-25 17:55 · AI and system understand each other better

- **`check_answer`** now says `outdated` when a cited version was replaced, and gives the current text with its citation. Before, it called an old price "supported".
- **Search** names the documents that a passage refers to, and which of two versions is newer. When no passage answers the question directly, it names the table that may hold the answer. It also says when many documents have the same table, so that the AI asks for one total instead of reading files one by one.
- **Shorter answers:** places of neighbouring rows are joined, nothing is sent twice.
- **Errors say what to do:** a wrong argument is answered with the list of the right ones, a wrong column with the columns that exist. "Not found" stays the same for hidden, deleted and invented documents.

### P-035 · 2026-12-25 17:55 · How new information connects with old

- **New test E30** (`tests/e30_connect.py`): planted connections and decoys in both languages, and the same files in other orders of import.

| Connection | First version | Now |
|---|---|---|
| Contradictions | 3 true of 93 shown | 3 true of 3 |
| "Which is newer?" | 0 of 4 | 4 of 4 |
| Same document in Bangla and English | 0 of 3 | 3 of 3 |
| Tables that belong together | 0 of 1 | 1 of 1 |
| References | – | 21 of 21, also the direction |
| Similar | 33–48% true (E8) | 61 of 64, the other 3 are really similar |

- **Order of import:** three other orders gave the same 92 connections.
- **How "newer" is decided:** version, date or year in the name, then the date in the text, then the date of the file. The reason is given. If they contradict each other, it says "unclear".
- **"Changed copy"** instead of "duplicate" when a value differs, with the first difference.
- **Large test (E8, 1,000 files):** duplicates 18/18, versions 27/27, references 191/191, calculations 228/228. 153 false "near duplicates" are gone.
- **Not built:** shared names of firms and people as a connection. One search for the name gives the same.
- **Not measured:** how much the connections alone improve answers. E29 measures everything together.
- [Raw results](docs/plan/evidence/E30/)

### P-036 · 2026-12-25 17:55 · Fast totals over many files

- **New test E31** with 10,000 files, a total over 575 tables (the largest group in the test data):

| | First version | Now |
|---|---|---|
| Quiet: median / 95% | 510 / 608 ms | 43 / 85 ms |
| During an import: 95% | up to 9 s | 83 ms |
| Size of the answer | 109 KB | 1.4 KB |

- **How:** one query for all files instead of one for each, several files calculated at once, and a new start only when a file that was used has changed. The answer names 10 files and the number of all; the others come on request.
- **Once, when the laptop had slowed itself down because of heat,** 95% took 151 ms.
- [Raw results](docs/plan/evidence/E31/)

### P-037 · 2026-12-25 17:55 · Files that were read wrongly

- **Amounts** written `(50)` or `75-` count as negative, and the answer says so. **Two tables side by side** on one sheet are read as two tables. **PDF forms** give the values that are stored in a parent field. **Hidden text** inside Word tables is marked as hidden. **PDFs with an invisible text layer** are marked.
- **Reading test (E23):** 0 of 125 failed.
- **`kg retry -all`** reads every file again, so that a library made with the first version gets the new connections and headings.
- **Next:** all tests on the new code, an independent reviewer, 10,000 files, 8 hours.

### P-038 · 2026-12-25 18:45 · A six times faster translator, tried and not taken

- **Question:** the only speed targets still missed belong to questions that this laptop has to translate itself. Is there a faster way?
- **Found:** Mozilla's translation models for Firefox, English to Bangla and back, 17 MB each. No runtime for them fits our Python, so I wrote one with numpy (50 lines, [kept here](prototype/tests/tiny_translator.py)). Its translations are correct sentences.
- **Speed, both on the same busy laptop, median:** 94 ms instead of 552 ms.
- **Quality on the 463 questions of E2, translations given to the same search:**

| Translator | All, first / first five | English question, Bangla document (32) | Bangla question, English document (80) |
|---|---|---|---|
| Today (IndicTrans2) | 82% / 94% | 84% in the first five | 89% in the first five |
| Mozilla for English to Bangla only | 82% / 93% | 72% | 89% |
| Mozilla for both | 79% / 88% | 72% | 65% |

- **Decision D-70: not taken.** It leaves out words ("cold storage", "forklift") and misreads idioms. Correct evidence comes before speed. The targets for questions translated here stay missed; they are met whenever the AI sends its own translation, as it did in 69 of 73 searches in E29. [Raw](docs/plan/evidence/E02/translators/)

### P-039 · 2026-12-25 18:45 · First full test of the new code

- **Search quality (E2) fell from 83.6% / 94.7% to 81.9% / 93.8%, and I looked why.** In 5 of 432 questions the expected value stands in an old version, and a newer version with another value exists. Before, the old one came first; now the new version answers and names the old one beside it. That is what the change was for, so the test now accepts it, and counts how often it happens. The next run shows the figure by the new rule.
- **E17** could not start: a library for the test was missing in this session. It is repeated below.

### P-040 · 2026-12-25 19:30 · The fifth independent reviewer: 25 findings, all worked on

- **Verdict of the reviewer:** ready for a trial with harmless files. Findings 1–5 block sensitive documents, 6–9, 15 and 16 block relying on numbers. So the 10,000 files and the 8-hour test wait until these are fixed.
- **Clean according to the reviewer:** answers with and without a hidden twin of a document were equal to the byte, `not_found` was always the same, closing a document under load, end dates of rights, the text at connecting.

| Finding | What was wrong | Now |
|---|---|---|
| 1–5 | Somebody who may read a document but not find it, or the other way round, could notice it from numbers, advice, similar documents or the time an answer takes | Everything that counts, compares or advises works only on documents that this person may **both** find and read. Tables are looked up through the person's own documents, never through all with these columns |
| 5, 13, 24 | The version number and the date told that a version had been closed, and grew when a file was only read once more | Closed versions are not counted. The date is the day on which the content came |
| 6, 7 | `.5` was taken for 5, `75-` and `(5%)` for positive numbers | They are what they are, in files, questions and drafts |
| 8 | A total stayed "proven" after another file with the same columns had come in | "Another file with the same columns has come in since. Calculate again." |
| 9 | If the newer version is a file of its own (`contract v2.docx`), citations of the old file were called current. A number that today belongs to another thing (the hose costs 530, today the pump does) still counted as proven | Both are reported as outdated, with the current text |
| 10, 11, 14 | A copy that differs in a minus sign, brackets or a Bangla vowel sign was called an exact copy; 1,250 and 1250 were called a contradiction; differences far behind in a sentence were cut off | Compared by their meaning, shown from shortly before the difference |
| 12 | "Newer" was claimed for two different things ("New York office", rent for two markets, a pump with v220) | Only if the names are the same but for version, date or words such as draft, or if both carry the same number |
| 15 | A table and its translation were added up twice | Counted once if all figures are equal, otherwise a warning |
| 16, 18 | One sheet was split into two tables by too little proof; brackets on the second page of a table were not read as negative | Each side needs a column of numbers and must end at least two lines apart, or have the same headings; joined pages are looked at again |
| 17 | A document that was deleted and taken back had lost the connections to files that came in meanwhile | They are there |
| 19–21, 25 | Very long names made answers of up to 100 KB; folders and series beyond the 30th could not be reached; a crafted text could cost a lot of time | Every answer of `contents` stays below 8 KB, and `next` goes on through collections, folders, series, documents, headings and tables |
| 22, 23 | Two collections that differ only in capital letters were mixed; headings of columns and invisible signs from names went into the text at connecting | Exact name first; no headings of columns there any more; signs that nobody can see are taken out |

- **What this costs:** two tables side by side whose lines end only one line apart stay one table. Their totals are right all the same.
- **Tests:** 11 new unit tests (`gateway/review5_test.go`), 33 checks of the connection rules one by one (new test E32), 4 more for reading files (E23, now 0 of 129 failed).
- **A fault in my own test:** an older unit test expected the number of a closed version to be counted. That was finding 13 itself.

### P-041 · 2026-12-25 19:41 · The sixth independent reviewer: 21 findings, all worked on

I gave the repaired code to a new reviewer who knew nothing of my reasons. They wrote their own tests and ran them. The most serious findings:

| What was wrong | Now |
|---|---|
| `contents` stopped with an internal error when a folder list filled the page to the last letter (67 folders) | Tested with 60 to 90 folders: every folder and document comes exactly once |
| Two columns that changed places, or "the hose costs 480, the pump 530", still counted as a proof for "the hose costs 530" | A number must still be said of the same thing, by column, row and words |
| The opposite fault: rewording a sentence, or a new line above it, made a correct citation "outdated". So did a citation of a whole chapter | The cited text is compared with the whole present version. Only a changed fact counts |
| Of three versions the one imported last counted as the newest, not the highest number | The chain of versions is followed to its end |
| Receipts of January and February with the same name: the January one was called outdated | "Newer" needs a sign that one **replaces** the other, such as a version number. A later date alone gives a neutral notice: "later files of this kind" |
| Two daily files with equal figures were added up only once | Counted twice, with a warning |
| `list_documents` named files that a person may read but not find, or the other way round | It names only those with both rights |
| Many connections to closed documents made an answer up to 39 ms slower. That tells that something is there | 0.7 ms with 1,000 closed connections. The importer also stores at most 200 of a kind for each closed collection |
| The second lock did not hear of every document that an answer names (newer versions, similar tables) | It checks all of them, for both rights |

- **Correction to P-040:** I wrote there that two tables side by side whose lines end one line apart stay one table. The rule is now: they are split if they have the same headings, or if one side is at least twice as long and at least 3 rows longer. Otherwise they stay one table, and its totals are right all the same.
- **Limits that stay:** "The change is 75- in all" in the middle of a sentence is read as 75. Version numbers above 99 are not read as versions. If a collection grows while an AI goes through it page by page, a new document can be missed; the answer then says that the number has changed.
- **Tests:** 11 new unit tests (`gateway/review6_test.go`), connection rules now 64 checks (E32), reading files 131 checks (E23), 0 failed. The race detector of Go finds nothing.
- **Fresh import with the new code:** 1,086 documents in 564 s, about 6,900 files an hour, while the race detector ran beside it.

### P-042 · 2026-12-25 20:54 · The seventh reviewer: 6 blocking faults, and a test that knows the truth

The task was narrow this time: only leaks, wrong verdicts, wrong totals, crashes and wrong "newer version". Every point had to be proven by a test.

| What was wrong | Now |
|---|---|
| "30 days" said of payment **and** delivery: when only the delivery changed, the old sentence still counted as proven | The draft's own words decide which of the two is meant |
| `Tk.1,250` and `USD1,250` were read as 250 | Read as 1,250, in files, questions and drafts |
| "Budget 2023-24 draft" was called replaced by "Budget 2024-25 final" | Papers of two years never replace each other |
| The time of `check_answer` and of totals over many files told that closed documents are connected with open ones | The newer file is looked up once for each document, not once for each citation. For totals, connections to closed files are passed over in the index, and at most 30 of a kind are kept |
| An old citation of a long file took 5 s to open; 200 quotations with 60 citations had no answer after 60 s | 5 ms, and 0.8 s. Of a long text, only the passages that matter are compared, and the index finds them |
| **Plain new versions were missed:** "Safety rules old", Bangla words for final and updated, price lists with only new prices | Found |
| 31/03/2026 was not recognised as 31 March 2026, nor 5 lakh as 500,000, nor "10 to 15" as 10-15 | They are the same |
| Months that became weeks, or taka that became dollars, still counted as proven | Reported as outdated |
| A question for the receipt of January brought the one of February first | Only a paper that truly replaces another one may speak for it |
| "Total Dhaka" or "Carried forward" in a table was added up without a warning | Warned about if the row holds exactly the sum of the rows above it |
| `check_answer` could answer with 144 KB | At most about 50 KB |

**A better kind of test.** Seven reviewers each found examples that I had not thought of. So I wrote a test that does not depend on examples: it makes random price lists, registers and contracts of 12 to 3,000 items, then changes, moves, adds, removes and rewords parts of them. It knows for every statement whether the new version still says it.

- First run: 2 of 1,440 verdicts wrong. With items left out of the new version as well: 44 of 3,600.
- That showed a fault that no reviewer had found: "the glass hose costs 147" stayed proven after the glass hose had gone, if another hose cost 147. The words that tell one row from its neighbours must now be there.
- **Now 3 of 3,600 wrong (0.08%).** All three are items that were left out of a list of 3,000 whose every sentence was reworded. In these cases the answer still says that the citation is old and shows the new text. No correct statement was called outdated.

- **Limits that stay:** "The rent was raised from 500 to 650" still supports "the rent is 500". A year stays supported if it stands in another date of the new text. "CT 7788" is not recognised as CT-7788.
- **Tests:** 17 new unit tests (`gateway/review7_test.go`), the connection rules now have 92 checks (E32), 0 failed.
- **Full test before these changes:** all passed but two. E3 has its 2 known misses. E28 ran out of its 15 minutes, because the review ran beside it; it gets 40 now.

### P-043 · 2026-12-25 22:10 · All tests on the finished code, then frozen

- **Fresh import with the final code:** 1,086 documents in 483 s.
- **All functional tests on that copy:**

| Test | Result |
|---|---|
| E2 search quality, 432 questions | Right passage first 84.0%, in the first five 94.9%; "not found" 31 of 31. In 13 questions the newer version of the document answered |
| E3 formats | 171 of 173; the same 2 letters of one Bangla page as before |
| E8 connections and totals | All planted ones found, all totals exact |
| E9 access | 29 of 29 checks, 0 leaks; 21 of 21 when a right is taken away during a request |
| E10 citations | All agree with the originals |
| E13 kills, E14 hostile files, E15 drafts, E16 commands, E17 real MCP program, E18 full disk, E19 isolated sections | All passed |
| E22 closed things | 63 of 63; 0 hits in 42,863 forbidden questions |
| E23 difficult files, E32 connection rules | 131 of 131, 92 of 92 |
| E28 faults of earlier reviews | 116 of 117, then explained and repeated, see below |

- **The one failure in E28:** "search by meaning is back within 30 s after a restart" took 30.1 s. Cause: a helper program of the seventh reviewer hung in an endless loop and used a whole processor core. I had started that reviewer, so I ended the helper. Four repeats then passed (0.6, 4.9, 0.9 and 0.9 s). **All times measured on 25 December between 19:51 and 22:05 had one core less.**
- **E30 with two new sets of files** (seeds 5 and 6, never seen while developing): every planted connection was found (versions 4/4, references 21/21, contradictions 3/3, translations 3/3, "which is newer" 4/4). Every connection shown as a fact was true. "Similar" was true in 95% and 96%. `related` answers within 7 ms (95%). [Raw](docs/plan/evidence/E30/)
- **Frozen:** checksums of all program files in [v2.txt](docs/plan/evidence/freeze/v2.txt). Everything after this entry runs on this state.
- **Next:** 1,000 to 10,000 files, tests at that size, the real AI with new tasks, 8 hours.

### P-044 · 2026-12-26 00:00 · 10,000 files on the frozen code (v2)

**Import while somebody asks all the time (E12):**

| Files | Files an hour | 95% of answers: AI translates | Translated here |
|---|---|---|---|
| 1,000 → 3,000 | 8,149 | 194 ms | 944 ms |
| 3,000 → 5,000 | 7,779 | 189 ms | 834 ms |
| 5,000 → 7,500 | 7,516 | 206 ms | 867 ms |
| 7,500 → 10,000 | 7,762 | 243 ms | 821 ms |

- The target of 5,000 files an hour is met at every size. The import is 3–9% slower than before (7,996–8,926), because more connections are worked out. There are 12,267 connections instead of 28,843: fewer false ones.
- **Answers at rest (E11):** if the AI translates, 95% come within 51 ms for one person and 134 ms for three at once. **Translated here, both targets are missed again:** 354 ms instead of 300, 767 ms instead of 500.
- **Totals over 575 tables (E31):** 95% within 106 ms, 124 ms during an import; before, 608 ms and up to 9 s. The answer has 1.4 KB, before 109 KB. **Missed:** a total for each group has 6.3 KB, my target was 4.
- **`contents`:** 95% within 66 ms at rest, at most 4.3 KB. During an import the first level takes 304 ms, the outline of a document 337 ms. The target of 100 ms was set for a quiet system.
- **At 10,000 files:** search 240 of 240 first (questions in one language), citations 21,894 of 21,894, access 0 of 29 checks failed, forged access 0 of 18, no query walks through a whole table. Referee: 0 leaks.

### P-045 · 2026-12-26 00:30 · A real AI works with the library (E29)

Claude Haiku got only the tools of this library and 50 tasks with known answers. The files of each seed are new; the last ones were never seen while developing.

| | Before (seed 2) | New (seed 2) | New, after one more fix (seed 7) | Target |
|---|---|---|---|---|
| Right answers | 48 of 50 | 50 of 50 | **50 of 50** | 90% |
| Citations that can be opened | 140 of 140 | 95 of 102 (93%) | **103 of 105 (98%)** | 95% |
| Text read for a task | 16,772 characters | 9,337 | **9,725** | less than before |
| Seconds for a task | 11.7 | 9.6 | **9.3** | none |
| Leaks | 0 | 0 | **0** | 0 |

- **The middle column missed the target.** Cause: `check_answer` accepted the number of a calculation (`calc-…`) as proof, and the AI then cited it in its answer, where nobody can open it. Now `check_answer` names the rows to cite instead (`cite_instead`).
- The AI translated 75 of 78 searches itself. This is what makes the answers fast.
- About 247 of the 250 permitted runs are used, so no more runs follow. **The change of P-047 has therefore not been tried with a real AI.**
- [Raw](docs/plan/evidence/E29/)

### P-046 · 2026-12-26 03:20 · Frozen again (v3), all tests repeated, four failures explained

The fix of P-045 changed the gateway, so everything ran again on [v3](docs/plan/evidence/freeze/v3.txt). Four tests failed. None was a fault of the system, but two of my first explanations were not good enough:

| Test | What failed | Cause | Now |
|---|---|---|---|
| E16 commands of the owner | 8 of 38 | Data of the AI test was still in this copy; the test needs a clean one | Starts clean |
| E16, second run | 1 of 38: `kg doctor` found less than 0.7 GB of free memory | Not established. Another test copy ran at the same time, but stopping it freed nothing that could be measured | 38 of 38 alone |
| E19 isolated sections | 1 of 19 | The test looked once; the document came back a moment later. The next run crashed because a failed run keeps its data | Waits up to 10 s, starts clean: 19 of 19 |
| E28 earlier faults | 1 of 117: search by meaning was back after 19.5 s | A fixed limit that cannot be reached while other tests use the processor. Alone: 0.9–1.1 s; with four busy cores 1.4 s | Limit follows the speed of the computer: 117 of 117 |
| E24 referee | 1 difference | False alarm: the number of waiting documents that this person **may** see changed between two questions. Checked with vectors stopped: a hidden waiting document changes no byte | The referee knows this case; 0 differences in 243,677 requests |

- **Correction to P-043:** I wrote there that a hanging helper program caused the failure in E28. It was at most a part of it; the same check failed again without it.
- **Memory of the gateway:** 40 minutes, 226,000 questions of three people without a pause: 95 MB in minutes 10–15, 97 MB in minutes 35–40. The curve is level. [Raw](docs/plan/evidence/E20/memory_final.json)

### P-047 · 2026-12-26 05:05 · Stopped the 8-hour test to follow up a small number, and found a real weakness

A trial showed that the self-test finds only 15 of 20 sentences again. I explained this away and started the 8 hours. My reviewer insisted that it had to be measured first, so I stopped after minutes. That was right:

- Most misses were harmless: sentences that the test generator had put into thousands of files.
- **But a question with a rare amount failed.** "budget of 695,441 BDT" brought the one document with this amount first in **0 of 99** English cases. Closeness in meaning outweighed the exact number. No test had seen this, because my questions used codes (EQ-1234), which have a rule of their own.

| Questions | First, before | First, now | In the first five, before | Now |
|---|---|---|---|---|
| 900 with a rare amount, 10,000 files (E34) | 21% | **97%** | 37% | **99.9%** |
| 476 about 1,000 payslips and letters that differ only in name and amount (E33, seed 4) | 67% | **99.6%** | 85% | **100%** |
| 432 of the search test (E2) | 82% | 82% | 94% | 94% |

- **How:** a number or name that at most 50 readable passages contain gives the sentence that holds it extra weight. Only permitted passages are counted, so a hidden document changes nothing (unit test).
- **A trial that did harm:** the same rule for Bangla words made Bangla questions about English texts worse, from 85% to 35% first. It is not used for them; Bangla names are found without it.
- **A second fault:** when two people earn the same amount, only one paper was shown. The other was just named as "near duplicate". Both are shown now.
- **A third:** `kg doctor` would have raised a false alarm in a library with many similar papers. It now asks only for sentences that can be told apart: 240 of 240 found.
- **Faults in my own new test,** noticed before they counted: the same person in both scripts, and a reader who still had the right to an older set.
- **What stays:** "1,122 hours" also finds the document EQ-1122, sometimes first.
- **Speed:** unchanged ([E11](docs/plan/evidence/E11/v4.json)). Decisions D-77 to D-79.
- **Next:** frozen as [v4](docs/plan/evidence/freeze/v4.txt), all tests again, then 8 hours.

### P-048 · 2026-12-26 06:55 · All tests on v4; two results that needed an explanation

Everything ran again on [v4](docs/plan/evidence/freeze/v4.txt), one after another. All passed except for the two known misses of E3 and one check of E16.

| Test | Result |
|---|---|
| E2 search quality, 432 questions | First 84.0%, in the first five 94.9%; the same as before the last change |
| E9 access, 1,000 and 10,000 files | 29 of 29 both times, 0 leaks; 21 of 21 when a right is taken away during a request |
| E10 citations | 7,473 of 7,473 and 21,894 of 21,894 |
| E22 closed things | 63 of 63; 0 hits in 55,266 forbidden questions |
| E24 referee at 10,000 files | 0 differences in 270,950 requests, 7,746 changes of rights under load, 15 kills |
| E26 forged access, E27 queries at 10,000 files | 18 of 18; no query walks through a whole table |
| E28 faults of earlier reviews | 117 of 117 |
| E13, E14, E15, E17, E18, E19, E23, E32 | All passed |
| E33 papers of the same form, a new set (seed 5) | First 471 of 476, in the first five 476 of 476 |

**E16: 37 of 38. The cause of P-046 is now known.** `kg doctor` said "too little free memory" and was right: Windows had 0.5 GB left.
- Docker's virtual machine held 7.9 GB. Of these, 5.3 GB were only copies of files that Linux keeps for speed after tests that read many files. Windows does not get them back by itself.
- Proof: after these copies were dropped, the free memory of Windows rose from 0.5 to 1.1 GB within a minute, and later to 2 GB. E16 alone: 38 of 38.
- So stopping another test copy could not help, as seen in P-046. The advice of `kg doctor`, "close some programs", is not the whole truth. To be improved after the long run.

**E21: real questions of people are found a little less often than on 24 December.** In the first five: Bangla 88.8% instead of 89.8%, English 97.7% instead of 98.2%. In the first ten, Bangla 93.7% instead of 96.1%. Because a fault of the newest change would have made the long run worthless, I stopped it after minutes and looked first:

| Program | Bangla: first / five / ten | English: first / five / ten |
|---|---|---|
| 24 December, 23:31 | 68.6 / 89.8 / 96.1% | 88.9 / 98.2 / 99.4% |
| v1, 25 December in the morning | 65.9 / 88.8 / 93.7% | 88.7 / 97.6 / 99.5% |
| v3 | 65.9 / 88.8 / 93.7% | 88.7 / 97.6 / 99.5% |
| v4 | 65.9 / 88.8 / 93.7% | 88.8 / 97.7 / 99.6% |
| v4 with a more careful translator (two candidates instead of one) | 65.7 / 88.8 / 93.9% | 88.8 / 97.7 / 99.6% |

- Nothing that was done since v1 changed it, and the translator is not the cause either.
- **Not established:** what caused the difference between the evening of 24 December and v1. The code of that evening was not kept, and the test library was filled again since then. It is about 4 of 411 Bangla questions in the first five and 10 in the first ten. [Rank of each question](docs/plan/evidence/E21/ranks/), so that the next change can be compared exactly.
- **Lesson:** each state is frozen from now on, and tests keep the result of each question, not only the share.

**The 8-hour test** started from zero at 06:55 on v4, with nothing beside it.

### P-049 · 2026-12-26 17:00 · Eight hours without a leak or an error, but the test failed: memory grew

On v4, from 06:55 to 14:55, with 10,086 documents at the start and 13,639 at the end, and nothing of this project beside it. [Raw](docs/plan/evidence/E20/soak_8h_v4.json)

| Must hold | Result | State |
|---|---|---|
| 0 leaks | 0 in 73,673 requests, with 1,333 changes of rights | Pass |
| 0 errors, 0 restarts | 0 and 0; the database and the record of rights are in order, 20 of 20 test questions found | Pass |
| Gateway memory in hour 8 at most 5% above hour 5 | 90 → 97 MB, **7.8% more** | **Fail** |

| Average memory by hour, MB | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|
| Gateway | 69 | 80 | 82 | 86 | 90 | 94 | 94 | 97 |
| Importer | 61 | 66 | 70 | 75 | 78 | 82 | 88 | 92 |

**My first guess was wrong.** I thought that the 35% more documents explained it. But after a restart the gateway needed only 71 MB for the same library under the same questions.

**The cause:** the search index of new documents is made in memory, in blocks. Blocks are joined, and a block of 4,096 passages or more goes to a file. But joining leaves a block alone from 2,048 passages on, until there are eight of them. So blocks in between were neither joined nor written. After eight hours 5,845 passages were still in memory; the restart wrote them to a file at once. It is no endless leak: it stops at about eight such blocks. The caches of the eight database connections add up to 13 MB more, and then stay level (20 minutes under much heavier load).

**Proof by repeating it in 40 minutes** (the same files, one batch every 15 instead of 180 seconds): the memory really in use rose from 18 to 25 MB, and no file was written. The Go language keeps about twice of what is in use, which gives the rest.

**The importer** is not the cause and has no leak that could be found. Of its 102 MB, 34 are copies of database pages that Linux takes back when it needs them. After a restart its own memory was 15 MB lower, which fits its database cache of at most 16 MB.

**Answers were slower in hour 8.** 95% within 130 ms when the AI translates (100 ms in hours 3–7) and 557 ms when translated here (432–480 ms); half of all answers were as fast as before. Programs of the laptop were in use at that time (Windows recorded it at 14:33), and after the restart the same library answered within 74 ms. So the library is not the reason; that the other programs are, is INFERRED.

**Changed:**
- A block goes to a file from 2,048 passages on. New unit test: before the change 3,049 of 3,049 passages stayed in memory, now it passes.
- `kg doctor` also says that restarting Docker Desktop gives memory back (P-048).
- The limit of the test stays at 5%. The eight hours start again from zero, after all tests on the new state.

### P-050 · 2026-12-26 17:50 · The fix works, my explanation was only half of it; the rule for the next eight hours

The same 40 minutes with the change ([v4](docs/plan/evidence/E20/fast_v4.json), [v5](docs/plan/evidence/E20/fast_v5.json)): two blocks went to files, and about 3 MB less are in use. **But the memory in use rose again, from 16 to 22 MB.** So P-049 needs two corrections:

- The blocks that stayed in memory were only a part of the growth. The larger part is the library itself: titles, places in the index and the rights of each person need about 1.6 KB per document with four people asking, measured by loading the same library fresh. Go keeps about twice of that.
- The gateway may open 12 database connections, not 8. I saw their caches level at 20 MB; the highest possible is about 48 MB.

| Memory in use, median | Documents | MB |
|---|---|---|
| Fresh start, no new files | 13,639 | 23–24 |
| v4 after 40 minutes with new files | about 13,550 | 25 |
| v5 after 40 minutes with new files | 13,552 | 22–23 |

On v5 nothing is left over from the time before: it needs what a fresh start needs.

**What follows for the test.** Between hour 5 and hour 8 the library grows by 11%, which alone adds about 4 MB, or 5%. So the limit may be missed again without any fault. I do not change the limit afterwards, and I do not rebuild the access code only to reach a number. The rule, written down before the start:

1. The 5% are reported as they come out, reached or missed.
2. If they are missed, the memory in use in hour 8 is compared with a restarted gateway on the same library. If both are equal, the result is "missed, because the library grew". If hour 8 is clearly higher, it is a fault, and it is fixed.

Frozen as [v5](docs/plan/evidence/freeze/v5.txt): one number in the gateway, its unit test and one sentence of `kg doctor`. All tests are repeated on it before the eight hours.

### P-051 · 2026-12-26 19:20 · All tests repeated on v5, and the eight hours started again

The same tests as in P-048, on the frozen v5 (17:36–19:08). **Every one passes, and nothing got worse.** The complete outputs are [kept](docs/plan/evidence/freeze/v5_logs/).

| Test | v5 | v4 |
|---|---|---|
| Search quality (E2), 1,000 files, first / in the first five | 84.0% / 94.9% | 84.0% / 94.9% |
| The same at 10,000 files | 240 of 240 first | 240 of 240 first |
| Real questions (E21), rank of each right passage | the same for all 1,198 questions | – |
| Access (E9), 1,000 and 10,000 files | 0 leaks in 21,815 requests each | the same |
| Right taken away during a request | 21 of 21 | 21 of 21 |
| Referee (E24) | 430 actions, 8,113 changes of rights, 15 kills, 266,550 requests: 0 wrong | 0 wrong |
| Closed content (E22) | 63 of 63; 0 hits in 54,538 questions | 63 of 63 |
| Citations (E10), 1,000 and 10,000 files | 7,473 of 7,473; 21,894 of 21,894 | the same |
| Commands of the owner (E16) | 38 of 38 | 37 of 38 (P-048) |
| Kills and damaged data (E13), unusual files (E14), full disk (E18), sections (E19) | 18 of 18, 64 of 64, 7 of 7, 19 of 19 | the same |
| Difficult places in files (E23), rules for versions (E32), old faults (E28), forged access (E26) | 131 of 131, 92 of 92, 117 of 117, 18 of 18 | the same |
| Formats (E3) | 171 of 173, the two known misses | the same |
| Similar papers (E33) | first 471 of 476, in the first five 476 | the same |

Three lines in the outputs look like faults. I looked at each:

- "btreeInitPage() returns error code 11" (E13): the test damages a copy of the database, and this is the message that the damage was recognised.
- "WRONG brain is running" (E16): the test stops this service, and `kg doctor` has to notice it.
- A Python error in E24 while closing a pipe: the test had just killed the program at the other end.

**Not repeated on v5:** speed (E11), rare amounts (E34), totals (E31), import to 10,000 files (E12) and the real AI (E29). E11 follows after the long run, because the gateway changed.

The eight hours started at 19:10 with the freshly loaded library of 10,000 files, a change of rights every 20 seconds, and nothing beside it. For this run only, the gateway also writes down its memory after every clean-up (`GODEBUG=gctrace=1`). The code and the image are unchanged.

### P-052 · 2026-12-27 03:11 · Eight hours on v5: no leak, no error, no restart; the memory limit missed by a little

26 December 19:10 to 27 December 03:10, with 10,086 documents at the start and 13,639 at the end. Code and images were compared with the frozen v5 before and after: the same. [Raw](docs/plan/evidence/E20/soak_8h_v5.json), [memory by hour](docs/plan/evidence/E20/v5_8h/)

| Must hold | Result | State |
|---|---|---|
| 0 leaks | 0 in 75,307 requests, with 1,333 changes of rights | Pass |
| 0 errors, 0 restarts | 0 and 0; the database and the record of rights are in order, 20 of 20 test questions found | Pass |
| Gateway memory in hour 8 at most 5% above hour 5 | 93 → 98 MB, **5.4% more** (v4: 7.8%) | **Missed** |

| By hour, MB | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|
| Gateway, average | 73 | 85 | 89 | 90 | 93 | 93 | 96 | 98 |
| Of that really in use, median | 21 | 22 | 22 | 23 | 23 | 23 | 23 | 24 |

**By the rule of P-050:** the 5% are missed and stay so. The memory in use in hour 8 (24 MB) equals that of a fresh start with a library of the same size (23–24 MB). So the judgement is "missed, because the library grew", not a fault. **Weak point of this comparison:** the fresh start was measured on v4. It was not repeated on v5, because the owner ended the testing. Counted as a whole, a restarted gateway is smaller at first (71 MB on average in 45 minutes on v4), because its caches are still empty.

**Answers did not become slower:** 95% within 90 ms in hour 8 when the AI translates (108 ms in hour 1), and 443 ms when translated here (500 ms). The slower last hour of v4 did not come back.

**Other programs:** the importer rose from 71 to 107 MB, as on v4 (P-049). The five together used about 1,480 MB on average in hour 8, more than the 1,270 of v4. The difference is mostly in the part that makes vectors (282 instead of 140 MB) and in the reader. Both are level from hour 1, and their code is the same; why they start higher was not examined.

**End of testing.** The owner set the end for 09:00 and wants no more runs. Therefore open: the separate speed test (E11) on v5. The speed table comes from v4. The gate for changes of the gateway asks for this test, so it is the first thing to do before the next version.

### P-053 · 2026-12-27 03:12 · Cleaned up, state at the end

- **Ready to use:** the images `kg-gateway:v1` and `kg-core:v1`, which `kg setup` uses, are now the tested v5. They were only named, not built again. The clean installation (P-027) was not repeated with them.
- **Removed:** the 25 containers of my five test copies, their networks, 22 volumes, three old images and my temporary folders. Other containers, images and volumes of the owner were not touched. Nothing of this project is running.
- **Kept, so that every test can be repeated:** the generated files (`rfprobe_store`), the saved libraries (`kgt_snap_*`, `kgt_snap10_*`), the Wikipedia library (`kgm_data`, `kgm_originals`, `kgm_form`), `kgt_files`, `kgt_office`; together about 1.7 GB. Also `kg_models` (1.5 GB), which the library itself needs, and `kg_gocache` (3.5 GB), which only makes building faster.
- **To remove the test data:** `docker volume rm rfprobe_store rfprobe_models kgt_files kgt_office kgt_snap_data kgt_snap_originals kgt_snap10_data kgt_snap10_originals kgm_data kgm_originals kgm_form kg_gocache`, then `docker rmi rfprobe-lab:dev kg-gateway:dev kg-core:dev`. The commands for the images of the first design are in P-031.
- **Judgement:** ready for a trial with documents that are not sensitive, with somebody watching. Not yet for sensitive ones.
- **Open, in this order:** the speed test on v5 (E11); about 100 real files of the owner (phase 9); real Bangla scans (phase 10); an independent look at the last corrections.

### P-054 · 2026-12-27 · A guide for the owner

- **Written:** [docs/GUIDE.md](docs/GUIDE.md): how to start and connect, what the system can do, every command, how to ask through an AI, how files are handled, care and trouble, how it works, limits and results. The README links to it.
- **Checked:** commands and options against `kg.ps1` and `admin.go`, tools and inputs against the gateway code, links by a script.
- **Not run:** no command of the guide was tried on a running library, because the owner ended the testing.
- **Found while writing:** `.ini` files are skipped by the watcher although the README listed settings files as read; `kg` accepts the rights `open` and `download`, which no tool uses; the command `claude` is not known in this laptop's terminals, so the guide shows how to use the program of the VS Code extension.

### P-055 · 2026-12-28 · Admin page, step 1: the screens with made-up data

The owner asked for an admin page: sleek, easy, connecting any AI program on this laptop, tested part by part. Plan approved. Choices: one library folder with drag and drop, this laptop only, password sign-in, ChatGPT and DeepSeek websites left out because they cannot reach a server on this computer.

Built: `system/gateway/web/` (the real page files: library, people board, person panel, connect steps), `system/tests/ui/` (made-up data, preview server on 127.0.0.1:8899, photographs, a click-through). Not built yet: the service behind the page, sign-in, library folder, several connections per person, Activity and Settings.

A review then found places where the page said something untrue about access (a toast after removing a right that a team still gives, partial readers not named, a switched-off person shown as reading) and a main action that was nearly invisible; corrected, each with a click-through step. Checked: all 19 click-through steps pass in Chrome with no page errors; no screen is wider than its window in the photographed cases. This says nothing about the real system, which the page does not talk to yet. Photographs: `docs/design/preview/`.

Probe: a container with the service's restrictions (read-only, user 65532, no capabilities) can write, rename and delete in a Windows folder, also with Bangla names. Names differing only in capitals collide. It also accepts `a:b.txt`, which Windows cannot show as typed, so the service must check names itself.

### P-056 · 2026-12-28 · Admin page, step 1 again: grey design with a side menu

The owner rejected the green, asked for shades of grey, easier navigation, and that every job in the guide be a button. New approved plan: the same service, plus a small Windows helper that runs a fixed list of jobs (start, backup, restore, update). Neither is built yet.

Rebuilt `system/gateway/web/` with six places (Home, Documents, People, Activity, Care, Settings), worded board cells (Reads, Via a team, Blocked), search with Ctrl+K, and a dark version that follows Windows. Two variants for the owner to choose: light side menu (A) and dark side menu (B, `?side=dark`). The photographs showed the "Their AI" column cut off at 1366 px and a long team name truncated; both corrected.

Then, from the photographs and a review: all six menu places now show on a narrow window; a switched-off person's rights read "Paused" instead of "Reads"; "Partial" became "Limited", which does not read like "Some files".

Checked on made-up data only: 23 click-through steps pass in Chrome with no page errors (`system/tests/ui/try.py`); `shots.py` reports no console errors and no page wider than its window. It does not notice a column hidden inside a scrolling table or a menu item off screen; both of those were found by looking. Care, Settings, "Protect a part" and "give just this file" are pictures and do nothing yet. Nothing is connected to the real system; no service, importer or container was changed. Photographs: `docs/design/preview/`. Waiting for the owner's choice.
