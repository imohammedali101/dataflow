# Validation and reliability plan

How each part is tested, what was measured, and what must pass before a release. Requirement and decision numbers refer to [REQUIREMENTS_AND_DECISIONS.md](REQUIREMENTS_AND_DECISIONS.md); phases to [MASTER_DEVELOPMENT_PLAN.md](MASTER_DEVELOPMENT_PLAN.md).

## 1. How to read the results

- **Pass, fail, partial, not run** are the only states. A partial result says what is missing.
- All results come from **generated or openly licensed files** on the target laptop. They show that a part works; they do not predict accuracy on the owner's documents. That needs phase 9.
- **Speeds are upper limits.** Programs outside this project used 100–400% of 800% processor time during most tests.
- A failed test stays in the record ([process.md](../../process.md)). Targets are not lowered to fit a result.
- E-tests ran on the system in `system/`; T-tests on the first design with RAGFlow (section 9).
- **Which state of the code:** five states were frozen with checksums ([list](evidence/freeze/)). On the newest, **v5,** ran E2, E3, E8–E10, E13–E19, E21–E24, E26–E28, E32 and E33 ([outputs](evidence/freeze/v5_logs/)). E11, E31 and E34 ran on v4; E12, E30 and E31 during an import on v2; the last part of E29 on v3. E1, E5, E25 and the million passages are older and were not repeated. After v2 only the gateway changed: naming the rows to cite (v3), the order of results and the questions of the self-test (v4), and when parts of the index go to files (v5).

## 2. Results of the system

| Test | What | Result | State | Data |
|---|---|---|---|---|
| E1 | Models: which one, and the short form of the vectors | 99.95% of the exact ten nearest passages among 106,453 | Pass | [raw](evidence/E01/) |
| E2 | Search quality, 432 questions, 1,000 files | Right passage first 84.0%, in the first five 94.9%. "Not found" 31 of 31 | Pass | [raw](evidence/E02/quality.json) |
| E2 | The same at 10,000 files, without questions across languages | First 100% and in the first five 100% of 240. "Not found" 31 of 31 | Pass | [raw](evidence/E02/quality_10k.json) |
| E3 | Formats: 26 files, 173 checks | 171. Both misses are letters of one Bangla page read from its picture | Pass, limit known | [raw](evidence/E03/) |
| E5 | Charts drawn in a PDF | On 150 new charts all 914 values given are right (within 2%); 10 charts give no values, only the picture | Pass | [raw](evidence/E05/) |
| E8 | Planted connections and totals | 236 of 236 planted connections; 228 of 228 totals exact | Pass | [raw](evidence/E08/links_tables.json) |
| E9 | Access: 13 kinds of people × documents × tools, times, erased documents | 0 leaks in 21,815 requests at 1,000 files and 21,815 at 10,000; 0 of 98 answers changed; 21 of 21 when a right is taken away during a request | Pass | [raw](evidence/E09/) |
| E10 | Citations compared with the originals by another program | 7,473 of 7,473 places at 1,000 files; 21,894 of 21,894 at 10,000 | Pass | [raw](evidence/E10/) |
| E11 | Speed for 1, 3 and 20 people, up to a million passages | Section 4 | Partial: targets missed when the question is translated here | [raw](evidence/E11/) |
| E12 | 1,000 → 10,000 files while somebody asks | 7,516–8,149 files an hour, at every size (measured on v2) | Pass | [raw](evidence/E12/) |
| E13 | 60 kills during an import, damaged data | 18 of 18; the same documents, texts and vectors as without kills | Pass | [raw](evidence/E13/) |
| E14 | 541 unusual and hostile files, odd questions, a flood | 64 of 64; rights can be changed at any time, at the longest 0.9 s | Pass | [raw](evidence/E14/) |
| E15 | Checking a draft | 76 of 76 wrong digits noticed, 76 of 76 right ones accepted; 9 of 9 checks | Pass | [raw](evidence/E15/) |
| E16 | Every command of the owner, backup, restore, update, going back | 38 of 38, now also inside the full repeat. On v4 it was 37 there, because the laptop had too little free memory (P-048) | Pass | [raw](evidence/E16/) |
| E17 | A real MCP program (Python SDK 2.4.1) | Connects, searches, opens a citation, checks, calculates | Pass | [raw](evidence/E17/) |
| E18 | Full disk, frozen reader, damaged model | 7 of 7 | Pass | [raw](evidence/E18/) |
| E19 | Isolated sections | 19 of 19 | Pass | [raw](evidence/E19/) |
| E20 | 8 hours of normal life at 10,000 files | 75,307 requests, 1,333 changes of rights, 160 batches of files: 0 leaks, 0 errors, 0 restarts. The gateway's memory in hour 8 was 5.4% above hour 5, allowed were 5% (P-052) | Partial | [raw](evidence/E20/) |
| E21 | Real questions of people on 119,755 Wikipedia passages | In the first five: Bangla 88.8%, English 97.7%. On 24 December 89.8% and 98.2%, cause not found (P-048) | Pass | [raw](evidence/E21/) |
| E22 | Everything the owner can do to close something, in any order | 63 of 63; 0 hits in 54,538 forbidden questions | Pass | [raw](evidence/E22/) |
| E23 | Difficult places in Office, HTML and PDF files | 131 of 131 | Pass | [raw](evidence/E23/) |
| E24 | The referee: rights worked out independently, compared after random actions and under load | Newest run, with `contents` and the map at connecting: 430 actions, 8,113 changes of rights under load, 15 kills, 266,550 requests: 0 leaks. Three earlier runs: 962,619 requests, 0 leaks. Two false alarms of the test (P-028, P-046) | Pass | [raw](evidence/E24/) |
| E25 | Speed while files are imported | Section 4 | Measured | [raw](evidence/E25/) |
| E26 | Forged tokens and citations, web pages, time | 0 opened of 4,040 changed citations and 399 changed tokens; 18 of 18 checks at 10,000 files | Pass | [raw](evidence/E26/) |
| E27 | Queries that walk through whole tables, at 10,173 documents | 0 | Pass | [raw](evidence/E27/) |
| E28 | Every fault of the third to seventh review, as a test on a running copy | 117 of 117 | Pass | [raw](evidence/E28/) |
| E29 | A real AI (Claude Haiku) with only these tools, 50 tasks | 50 of 50 right, 103 of 105 citations can be opened, 0 leaks, 42% less text than before. Measured on v3; v4 and v5 not tried with a real AI | Pass | [raw](evidence/E29/) |
| E30 | Connections of new files, with decoys, two new sets | All planted ones found; every kind shown as a fact 100% true, "similar" 95–96%; newer version right in 8 of 8 (measured on v2) | Pass | [raw](evidence/E30/) |
| E31 | Totals over 575 files and the table of contents, 10,000 files | 95% of totals within 83 ms, 124 ms during an import (v2). `contents` 49 ms at rest, but 304 ms during an import. Answers up to 6.3 KB when grouped, target 4 | Partial: size of grouped totals missed | [raw](evidence/E31/) |
| E32 | Rules for newer versions, changed copies and translations | 92 of 92 | Pass | [raw](evidence/E32/) |
| E33 | 1,000 payslips and letters that differ only in name and amount | Right paper first 471 of 476, in the first five 476 of 476 | Pass | [raw](evidence/E33/same_form.json) |
| E34 | 900 questions with a rare amount, 10,000 files | First 97.2%, in the first five 99.9%; before the change 21% and 37% | Pass | [raw](evidence/E34/numbers.json) |

All of these ran on the final state of the code ([checksums](evidence/freeze/state.txt)), except E1, E21, E25 and the part of E11 with a million passages. Those measure models and speed; they ran on earlier states and were not repeated.

### Failures that changed the system

| Found by | What happened | What changed |
|---|---|---|
| E13 | A vector was made from a damaged text and stayed wrong after the text had been repaired | A vector is only made from a text that fits its checksum |
| E13 | Repairing a text made a new version, so old citations pointed to the damaged one | Damaged rows are replaced in their place, compared with a checksum over the whole version |
| E13 | An original and its text were damaged at once; the file stayed "failed" | Every original is compared with its checksum before it is read |
| E14 | A table of 200,000 rows held the database for 15 s; the owner could not restrict a document | Large files are written in small steps. Longest wait now 2.9 s |
| E16 | Restore could not read its own backup and left the system stopped | Everything is checked before anything is replaced; the old data starts again |
| E9 | The limit on connections counted restricted documents | Limits count only what the reader may see |
| E2 | The translator changed digits in codes | Codes are not given to it |
| E1 | The 8-bit model gives other numbers when texts are computed together, so a hidden text could influence a visible one | Each text is computed alone |
| E13 | Two healthy scans were marked as failed after many crashes | A crash counts only while a file is read alone |
| Review 1 | 36 faults in the code, 18 of them serious: ways around isolated sections, closed copies that opened again, wrong numbers and columns from some files | All fixed; two new tests, E22 and E23. On the code before, 45 of the 69 checks E23 then had fail |
| Review 2, attacking the running system | 23 faults: one person's heavy questions slowed or stopped answers for others, a damaged record of rights lost later changes, filled cells of a table repeated values of an isolated part | All fixed; E22 and E23 grew to 63 and 98 checks |
| Review 3, attacking the running system after all tests had passed | 6 critical faults: an undone change or a new name opened closed text again, sections were cut by the page number of another version, turned or cut PDF pages lost lines or came twice, erasing left text behind. Also wrong "supported" verdicts, wrong totals, and three ways for one person to stop answers for others | All fixed; new test E28 repeats each fault |
| Review 4, looking at the parts changed after review 3 | 18 faults: until a section was cut out, another section of the same document could show it; copies of short rows stayed open; dates seen in ordinary words; rows lost behind stray quotation marks; wrong values from charts with two scales | All fixed; E23 grew to 112 checks, E28 to 92 |
| E24, first day of the second lock | An answer that names no document was taken for one that nobody may read, and the system locked itself | An empty list is handled, with a unit test; the earlier unit test had hidden this case |
| E26 | One citation could be written in four ways; the library answered under a foreign name for this computer | One spelling only; foreign names are refused |
| E12 | Import slowed down from 6,751 to 3,753 files an hour while the library grew | An index was missing; E27 now watches for this |
| Review 5–7, before the freeze | 25 and 21 findings, then 6 blocking faults: words that changed places still counted as proof, true citations called outdated, totals that told by their time of closed connections, plain new versions missed ("Safety rules old") | All worked on; three more unit test files, E28 and E32 |
| E29 | The AI cited the number of a calculation, which nobody can open | `check_answer` names the rows to cite |
| E33, E34, after a small number in the self-test | A rare amount or name lost against closeness in meaning: right document first in 21% | Numbers and names that few permitted passages contain get extra weight: 97% |
| E11 | The start took 73–200 s with 400,000 passages | Finished index blocks are kept as files |

## 3. Search quality (E2)

| Kind of question | Questions | Right passage first | In the first five | In the first five at 10,000 files |
|---|---|---|---|---|
| Code or number, English | 40 | 100.0% | 100.0% | 100.0% |
| Code or number, Bangla | 40 | 100.0% | 100.0% | 100.0% |
| A row of a table | 40 | 100.0% | 100.0% | 100.0% |
| By meaning, English | 40 | 95.0% | 100.0% | 100.0% |
| By meaning, Bangla | 40 | 85.0% | 100.0% | 100.0% |
| Mixed text | 40 | 100.0% | 100.0% | 100.0% |
| New wording, English | 40 | 90.0% | 97.5% | — |
| Completely reworded, English | 40 | 55.0% | 82.5% | — |
| Bangla question, English text | 40 | 67.5% | 90.0% | — |
| The same, new wording | 40 | 77.5% | 87.5% | — |
| English question, Bangla text | 16 | 81.2% | 87.5% | — |
| The same, new wording | 16 | 12.5% | 81.2% | — |
| **All** | 432 | 84.0% | 94.9% | — |

- All 31 questions without an answer in the library were answered with "not found".
- **Weakest:** English questions in new words about Bangla texts. The right passage is among the first five in 13 of 16, but first in only 2.
- **New wording and other languages were asked at 1,000 files only.**
- The weights were chosen on one half of the questions and checked on the other. New wordings were written afterwards and never used for tuning.
- The generated files are hard on purpose: hundreds of nearly equal records that differ only in place, thing and number.

## 4. Speed (E11, E12)

### Import

| Files | Files an hour before | Files an hour now | 95% of answers during the import: AI translates | Translated here |
|---|---|---|---|---|
| 1,000 → 3,000 | 6,751 | **8,149** | 194 ms | 944 ms |
| 3,000 → 5,000 | 5,433 | **7,779** | 189 ms | 834 ms |
| 5,000 → 7,500 | 3,753 | **7,516** | 206 ms | 867 ms |
| 7,500 → 10,000 | not measured | **7,762** | 243 ms | 821 ms |

- "An hour" counts until each file can also be found by meaning. The files are small and mixed; scans are much slower (section 5).
- *Before* is the same test before the bottleneck was removed: the program for vectors searched the whole library for its next document, 2.1 s each time at 10,000 files. It takes 0.004 s now.
- Measured on state v2. The state before was 3–9% faster (7,996–8,926 files an hour), because it worked out fewer connections correctly.

### Answers

| At 10,000 files, in ms: mean / p50 / p95 / p99 | AI sends the question in both languages | Question is translated here | Target for 95% |
|---|---|---|---|
| One person | 43 / 43 / 55 / 62 | 230 / 224 / 369 / 426 | 300 |
| Three at once | 92 / 77 / 161 / 214 | 453 / 426 / 710 / 936 | 500 |
| Twenty at once | 448 / 453 / 750 / 866 | 2,637 / 2,880 / 3,381 / 3,616 | none |
| Question with a code, one person | 7 / 7 / 9 / 13 | 10 / 9 / 15 / 23 | 100 |

- **Targets missed:** translated here, for one person, for three at once, and during an import. The limit is the processor: one translation takes 170–300 ms.
- During an import, 95% of the answers to an AI that translates come within 243 ms.
- With scans in the import: 116 ms and 464 ms (E25).

### Totals over many files and the table of contents (E31)

575 tables, 10,090 documents, 25 calls of each kind. "Before" is the state at the start of this work.

| 95% within, in ms | Before | At rest | During an import (v2) | Target |
|---|---|---|---|---|
| Sum over all files | 608 | 83 | 124 | 200 at rest, 500 during an import |
| Largest value for each group | not measured | 128 | 224 | the same |
| `contents`, the whole library | — | 49 | 304 | 100 at rest |
| `contents`, one collection | — | 12 | 295 | 100 at rest |
| `contents`, one document | — | 37 | 337 | 100 at rest |

- A sum has 1.4 KB, before 109 KB. **Missed:** the answer for each group has 6.3 KB, the target was 4.
- The largest answer of `contents` has 4.3 KB, the target was 8.
- During an import the first question after a change builds the outline anew. That takes up to 0.3 s.

### Eight hours of normal life (E20)

On v5, 26 December 19:10 to 27 December 03:10. Three people ask, new or changed files arrive every 3 minutes, a right changes every 20 s, 10,086 → 13,639 documents. Nothing of this project ran beside it. 75,307 requests, 1,333 changes of rights: **0 leaks, 0 errors, 0 restarts** ([raw](evidence/E20/soak_8h_v5.json)).

| Hour | AI translates: p50 / p95 | Translated here: p50 / p95 | Totals over all files: p95 | Gateway memory, average |
|---|---|---|---|---|
| 1 | 40 / 108 ms | 219 / 500 ms | 106 ms | 73 MB |
| 2 | 38 / 102 ms | 216 / 475 ms | 96 ms | 85 MB |
| 3 | 40 / 102 ms | 213 / 444 ms | 98 ms | 89 MB |
| 4 | 39 / 88 ms | 214 / 441 ms | 101 ms | 90 MB |
| 5 | 39 / 95 ms | 212 / 414 ms | 90 ms | 93 MB |
| 6 | 40 / 100 ms | 219 / 438 ms | 93 ms | 93 MB |
| 7 | 41 / 114 ms | 222 / 477 ms | 127 ms | 96 MB |
| 8 | 38 / 90 ms | 213 / 443 ms | 105 ms | 98 MB |

Answers did not become slower over the eight hours.

**The memory limit was missed narrowly:** 93 → 98 MB from hour 5 to hour 8 is 5.4% more, allowed were 5%. The limit was not changed. The memory really in use rose from 21 MB in hour 1 to 24 MB in hour 8 while the library grew by 35%. A freshly started gateway needs 23–24 MB for a library of the same size (measured on v4, P-050). So by the rule fixed before the start: missed, because the library grew. The comparison was not repeated on v5.

The first run of eight hours, on v4, had also 0 leaks and errors, but 7.8% more memory; that led to a real fault, which v5 fixes (P-049). An earlier run of three hours is [kept](evidence/E20/soak.json).

### A million passages

Measured before the second lock and the last corrections; not repeated.

| Passages | AI translates, 95% | Translated here, 95% | Question with a code, 95% |
|---|---|---|---|
| 400,000 | 138 ms | 352 ms | 4 ms |
| 1,000,000 | 368 ms | 569 ms | 7 ms |

### What the speed work changed

| Bottleneck | Before | After |
|---|---|---|
| Choosing the next document for vectors, 10,000 files | 2.1 s | 0.004 s |
| Vectors, documents a second | 0.45 | 23 |
| Listing documents | 66 ms | 3 ms |
| Three people at once, translated here, 95% (same test) | 832–882 ms | 623–654 ms |
| Adding up 200,000 rows | about 1 s; 4.3 s after a mistake of P-023 | 0.6 s |
| Isolating a passage in a table of 40,000 rows | 10 min | 16 s |
| Start with 400,000 passages | 73–200 s | 0.4–0.8 s |

## 5. Reading scans (T4, unchanged)

Tesseract 5.5, generated pages with real text, 5 Bangla and 2 Latin fonts. "Poor" means smaller, blurred, slightly turned and speckled.

| Text | Standard models, wrong characters | Larger models, wrong characters | Codes and numbers right, larger models |
|---|---|---|---|
| English, clean | 0.3% | 0.2% | — |
| English, poor | 0.7% | 0.5% | — |
| Bangla, clean | 12.2% | **3.4%** | — |
| Bangla, poor | 5.8% | **4.1%** | — |
| Mixed, clean | 3.4% | 6.5% | 39 of 40 |
| Mixed, poor | 11.2% | **3.4%** | 36 of 40 |

- 3–5 s a page with the standard models, 7–13 s with the larger ones, two pages at once.
- The larger models are used for pages with Bangla, the standard ones for English only.
- **A number from a scan needs a look at the page.** The answer marks it as read by machine.

## 6. Experiments still to run

Each compares one change with the current setting, on the same questions, files and rights.

| ID | Assumption | Compared with | Data and measure | Budget | Taken when | If not |
|---|---|---|---|---|---|---|
| X-1 | The page check finds damaged Bangla text in real files | Current rule → tuned limits | 200 real pages judged by a person; share found, false alarms | 1 day and a reader | ≥ 95% found, ≤ 10% false alarms | Old limits |
| X-2 | A second reading protects numbers in scans | One reading → second one for codes and digits | 300 codes and amounts from real scans | 1 night | Wrong numbers without a mark fall by half | Switched off |
| X-3 | Word pairs of the owner help with technical terms | Without → `kg word` with 50 pairs | 60 questions in the other language | 2 h | +5 points, nothing else worse | Pairs removed |
| X-4 | Other passage sizes suit real documents better | 330 tokens → 200, 500 | 60 questions of phase 9 | 1 night each | +3 points, nothing else worse | Old size |

Order: X-1, X-2 (right text first), then X-4, X-3.

## 7. Test sets

| Set | Contents | Used by |
|---|---|---|
| Tasks for a real AI | 50 tasks with known answers for each seed, on new files ([test](../../system/tests/e29_agent.py)) | E29 |
| Papers of the same form | 1,000 payslips and letters in both languages that differ only in name and amount ([test](../../system/tests/e33_same_form.py)) | E33 |
| Connections and decoys | 62 files for each seed, with planted connections and files that only look connected ([test](../../system/tests/e30_connect.py)) | E30 |
| Referee | Documents, groups and rights made up at random by [the test](../../system/tests/e24_referee.py), on top of the large set | E24 |
| Files with difficult places | 17 Office, HTML and PDF files with merged cells, charts, notes and odd numbers, made by [the test itself](../../system/tests/e23_reading.py) | E23, E10 |
| Faults of the third and fourth review | Turned and cut PDF pages, tables below each other, undone changes, enormous values, several sections in one document; made by [the test itself](../../system/tests/e28_review.py) | E28 |
| Formats | 26 files with a written answer key, 7 of them hostile ([generator](../../prototype/fixtures/gen_formats.py)) | E3 |
| Large set | Up to 10,000 mixed files with questions, planted connections and exact totals ([generator](../../prototype/fixtures/gen_bulk.py)) | E2, E8, E9, E10, E12, E20 |
| Unusual files | 541 files: odd names, encodings, sizes, damaged and huge ones, made by [the test itself](../../system/tests/e14_edges.py) | E14 |
| Real text | 119,755 passages of Wikipedia in Bangla and English with 1,198 questions of people (MIRACL) | E1, E11, E21 |
| Owner's files | 100 non-sensitive files, 60 questions | Phase 9 |
| Bangla pages | 30 real pages typed by a person | Phase 10 |

## 8. Method per gate

### 8.1 Access

**People:** administrator without rights, reader through a collection, a group, one document or several groups, reader with a refusal, former owner of a restricted document, expired right, expired membership, no rights, reader of another collection, switched-off account, expired token, no token.

**Documents:** open, restricted, deleted, refused to this person, in another collection, older version, section of a visible document, being imported.

**Ways in:** every tool and every parameter that takes an ID, list pages, health check, unknown addresses.

**For each combination:** what is permitted is returned; what is not permitted gives, byte for byte, the answer for an ID that never existed; neither title, text, count, link nor order gives it away.

| Special case | How | Must hold |
|---|---|---|
| Right taken away during a request | Pause inside the request, take it away, go on (`e9_race.py`) | Nothing of it in that same answer |
| Hidden or invented, by time | 250 requests of each kind in turns | No significant difference |
| Hidden documents influence others | The same questions with hidden documents present and then erased for good | 0 answers change by a byte |
| Somebody else asked the same | New question against one asked by another person | No faster answer |
| Everything the owner can do to close something, in any order | Restrict, isolate, refuse, delete, approve, rename, copy, purge, restore, while a reader without the right asks for every closed word without a pause (`e22_closed.py`) | Not one hit |
| The rules, worked out independently | A separate program knows only the written rules, does random things as the owner, and compares all tools with its own result; also while files are imported and programs are killed (`e24_referee.py`) | Never a difference |
| Forged access | Changed tokens and citations, broken and huge requests, requests from web pages, time of hidden and invented documents (`e26_forged.py`) | Refused, and nothing to learn from it |
| Old citation, forged ID | Used after the right was taken away; random and changed IDs | `not_found` |
| Old backup | Restore, then compare rights | Nothing taken away comes back |

**A single leak blocks the release,** whatever the other results are.

### 8.2 Failures

| Failure | How | Must hold |
|---|---|---|
| Any program killed at any moment | 60 kills at random times during an import | The same documents, texts and vectors as without kills |
| Silent damage | Bytes changed in texts, tables, vectors, originals, index blocks | Noticed, made again, citations unchanged |
| Damaged database | Pages overwritten | Recognised; restore from the copy |
| Hostile files | Bombs, unsafe paths, XML entities, passwords, cut off, wrong type | Refused with a reason; the reader goes on |
| Full disk, frozen reader, damaged model | `e18_hard.sh` | Nothing lost; goes on by itself |
| Question model away | Stopped | Words still answer, and the answer says so |
| Backup damaged | One file changed | Refused before anything is replaced |

## 9. Results of the first design (T-tests)

They explain why RAGFlow was left (D-31). Unchanged parts are still in use.

| Test | Result | State |
|---|---|---|
| T1 Start and memory | About 2.4 GB idle, more than 10 services | Partial: no long run |
| T2 RAGFlow patch | Builds in 17 min, finds what the built-in search misses | Pass |
| T3 Formats | 171 of 173 | Partial |
| T4 Scans | Section 5. RAGFlow's own reader: 92–100% wrong characters in Bangla | Pass as a measurement |
| T5 Picture charts | Granite-Docling puts values under wrong labels, 65–80 s per chart | Fail |
| T6 Embedding models | EmbeddingGemma 2 chosen, without having tried the small model: a mistake | Pass, later replaced |
| T7 Search quality | 85% in the first five; 9 of 40 Bangla questions about English texts | Fail |
| T8 Connections | 236 of 236 planted ones | Pass |
| T9 Access | 0 leaks in 36,839 requests; in the same index hidden documents changed 19 of 21 answers | Pass only with one index per audience |
| T10 Citations | 2,240 of 2,240 places | Pass |
| T11 Speed | 95% within 1.0–1.7 s for one person, 2.4–2.9 s for three | Fail |
| T12 Import | 1,000 small files in 59 min | Pass |
| T13 Failures, restore | 16 documents stuck in RAGFlow's queue after a database crash | Partial |

## 10. Size stages

A stage is entered only when the one before has passed.

| Files | State | What was or must be shown |
|---|---|---|
| 1,000 | Passed | Everything in section 2 |
| 3,000, 5,000, 7,500, 10,000 | Passed | Import with somebody asking all the time; at 10,000 also access, citations, quality and the long run |
| 1,000,000 passages | Passed (E11) | Start, memory, speed |
| 50,000 files and more | Projection only | Needs more disk (D-07) |

**Stop during an import when:** less than 0.7 GB of memory is available in Windows for long, less than 15 GB of disk is free, more than 2% of files fail for the same reason, or any access or citation test fails.

## 11. Release gates

| Gate | Condition | State |
|---|---|---|
| G-ACCESS | The whole matrix and all special cases: 0 leaks | Pass: 0 leaks in 21,815 and 21,815 requests, E22 63 of 63. Referee, newest run: 430 actions one by one, 8,113 changes of rights under load, 15 kills, 266,550 requests: 0 leaks. Three earlier runs with 962,619 requests: 0 leaks. Two false alarms of the test (P-028, P-046) |
| G-CITE | At least 95 of 100 citations right, compared with the original by another program; every ID opens | Pass: 7,473 of 7,473 places, 21,894 of 21,894 at 10,000 files |
| G-NUMBER | All totals exact | Pass: 228 of 228 |
| G-IMPORT | Every file accounted for; at least 95% of valid files readable without help | Pass: all 9,004 files of the size test readable; 171 of 173 format checks |
| G-SEARCH | Right passage in the first five for at least 90% of questions, at least 75% for each kind | Pass: 94.9%; the weakest kind 81.2% (13 of 16) |
| G-ABSTAIN | "Not found" is said for questions without an answer and never names something restricted | Pass: 31 of 31 |
| G-SPEED | 95% of questions: one person 0.3 s, three at once 0.5 s, during an import 0.5 s, with a code 0.1 s | **Missed** when the question is translated here; pass when the AI translates, also during an import, and for codes. Measured on v4; on v5 only inside the eight hours |
| G-SOAK | Eight hours of import and questions: no restart, no killed program, no growing memory, 0 leaks | **Partial:** eight hours, 75,307 requests, 1,333 changes of rights, 160 batches of files: 0 leaks, 0 errors, 0 restarts. The memory limit is **missed**: 5.4% growth from hour 5 to 8, allowed 5% (section 4) |
| G-RESTORE | A real restore, compared, with later refusals applied | Pass (E16) |
| G-PORT | One port, on `127.0.0.1` only; programs that touch documents have no network | Pass (`kg doctor` on the clean installation, E16) |
| G-BUILD | Images made from fixed versions; models compared with their checksums | Pass |
| G-RECORD | `README.md` and `process.md` match the system | Pass: `check_docs.py` without a failure |

**When which gate is needed again**

| Change | Gates |
|---|---|
| Any change in the gateway | G-ACCESS (with E22, E24, E26 and E28), G-CITE, G-NUMBER, G-SPEED |
| Reading, passages, connections | G-CITE, G-IMPORT, G-SEARCH |
| Models, weights | G-SEARCH, G-ABSTAIN, G-SPEED |
| Database, backup | G-RESTORE, G-IMPORT |
| Services, ports | G-PORT, G-BUILD |
| Phase 12 | All, through the public address |

G-RECORD applies to every change.

## 12. While it is in use

These run by themselves:

| Check | How often | What happens |
|---|---|---|
| Can somebody without rights see anything? | Every minute | All answers stop until `kg unlock` |
| Are 20 random sentences found again? | Every hour | Shown in `kg status` |
| Originals, texts, tables, vectors against their checksums | One part in 24 every hour | Made again |
| Index blocks | Every half hour | Made again |
| Does each program show progress? | All the time | Ended and started again |

By the owner: `kg doctor` when something is unclear, `kg problems` after each import, a backup each week, and a restore on another computer or folder twice a year.

## 13. Running the tests again

They run against test copies of the system (projects `kgt`, `kgm`, `kgf` on ports 8801–8803), never against the real one. They need the test files in the volume `rfprobe_store`; the generators are linked in section 7.

```
cd system
bash tests/kgt.sh up -d --wait            # a test copy
python tests/fresh.py sealed new          # fill it with 1,000 files
bash tests/snap.sh save                   # keep it: E9 destroys documents
bash tests/all.sh LOGFOLDER               # E2, E3, E8-E10, E13-E19, E22, E23, E28, in about half an hour
python tests/e24_referee.py out.json 300 90   # referee: seconds one by one, seconds under load
python tests/e26_forged.py out.json           # forged tokens and citations
TRACE_SCANS=500 bash tests/kgt.sh up -d --wait && python tests/e27_plans.py out.json
python tests/e11_speed.py out.json label bulk tests/data/questions.json 100
python tests/e12_scale.py out.json        # 1,000 to 10,000 files, about 70 minutes
SNAP=snap10 bash tests/snap.sh save       # keep the 10,000 files
bash tests/big.sh LOGFOLDER               # E2, E9, E10, E24, E26, E27 with 10,000 files, about 45 minutes
SNAP=snap10 bash tests/snap.sh load && python tests/e20_soak.py soak_8h_v5.json 8   # 8 hours of normal life
python tests/e20_memory.py out.json 60 3  # memory of the gateway: minutes, people
python tests/e29_agent.py                 # a real AI; read the head of the file first: it uses your Claude account
python tests/e30_connect.py               # connections; arguments are in the head of the file
python tests/e31_totals.py                # totals and contents; the same
# E32, the rules for connections, is a part of all.sh
KG_PROJECT=kgm KG_PORT=8802 python tests/e33_same_form.py out.json 7   # 1,000 papers of the same form, seed
python tests/e34_numbers.py out.json 7 300    # rare amounts, seed, passages; needs the 10,000 files
```
