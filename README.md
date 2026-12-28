# Dataflow: a private library that AI programs on this laptop can ask

Put documents into folders. Ask questions from an AI program such as Claude Code. Get answers with the exact page, cell or paragraph they come from, and only from documents you are allowed to see. English, Bangla and mixed text are supported.

All documents are read, stored and searched on this laptop. One thing leaves it: an AI program that runs in the cloud receives the passages you ask it about.

| You want to | Go to |
|---|---|
| Read the complete guide: start, connect, every command | [docs/GUIDE.md](docs/GUIDE.md) |
| Check whether your computer is enough | [Hardware](#hardware) |
| Start using it | [First start](#first-start) |
| Decide who sees what | [Who can see what](#who-can-see-what) |
| Know what to do when something is wrong | [When something goes wrong](#when-something-goes-wrong) |
| Understand how it works | [How it works](#how-it-works) |
| Know how good and how fast it is | [Measured results](#measured-results) |
| See what was done, when, and what failed | [process.md](process.md) |
| Know why something was decided | [Requirements and decisions](docs/plan/REQUIREMENTS_AND_DECISIONS.md) |
| Develop it further | [Master development plan](docs/plan/MASTER_DEVELOPMENT_PLAN.md), [validation plan](docs/plan/VALIDATION_AND_RELIABILITY_PLAN.md), [prompt for an AI developer](docs/plan/IMPLEMENTATION_AGENT_PROMPT.md) |

## Hardware

The system is built for an ordinary laptop without a usable graphics card. It was built and measured on this one:

| Part | Specification |
|---|---|
| Processor | Intel Core i5-10210U, 1.6 GHz, 4 cores, 8 threads (a low-power laptop processor) |
| Memory | 16 GB, of which Docker had 7.7 GiB |
| Graphics | Intel UHD Graphics, built in. Not used: all models run on the processor |
| Disk | 477 GB NVMe SSD |
| System | Windows 11 Pro with Docker Desktop (WSL2), Docker Engine 29.9.3 |

**What it was shown to handle on this computer** (details under [Measured results](#measured-results)):

| Load | Result |
|---|---|
| Library size | Up to 10,000 small files; a separate search test used 119,755 passages |
| People asking at once | One or three: within target when the AI sends the question in both languages. Twenty: still answered, 95% within 0.75 s |
| Import | About 7,500 to 8,100 small files an hour; scans 3 to 13 seconds a page |
| Memory used by the system | About 1 GB after a start, up to 1.5 GB after hours of work |

**What you need:** 16 GB of memory, 15 GB of free disk space (more for your documents and backups), Windows with Docker Desktop. No graphics card. Internet only for the first start.

Only this one computer was tested. A faster processor should answer and import faster, but that was not measured, and neither was a computer with less than 16 GB, Linux or macOS. The AI model that writes the answers is not part of these figures: it runs in your AI program.

## First start

Follow these steps on a Windows computer that has never had the system. Everything it needs is in this repository, except the programs and models that the first start downloads.

### 1. What you need

- Windows 10 or 11 with [Docker Desktop](https://www.docker.com/products/docker-desktop/), started and showing that it is running
- 16 GB of memory and 15 GB of free disk space
- Internet for the first start only

### 2. Get the code

With Git:

```
git clone https://github.com/imohammedali101/dataflow.git
cd dataflow\system
```

Without Git: on the repository page choose **Code**, then **Download ZIP**, unpack it, and open PowerShell in its `system` folder.

### 3. Set it up

```
.\kg.cmd setup
```

This builds the programs and downloads the models. Expect 15 to 30 minutes. It ends with `Ready. AI programs on this computer can reach it at http://127.0.0.1:8800/mcp`. If the internet drops, run it again.

### 4. Add documents and a person

```
.\kg.cmd add "D:\Documents\Contracts" contracts
.\kg.cmd user amina
.\kg.cmd allow amina contracts
.\kg.cmd status
```

Use a folder of your own in the first line. Your files are only read, never changed. `status` shows when they have been read. A person sees nothing without `allow`.

### 5. Connect an AI program

```
.\kg.cmd connect amina
```

It prints a line that begins with `claude mcp add`. Run that line once, and Claude Code can use the library. Then ask it: *What is in the library?* If the command `claude` is not known, see [the guide](docs/GUIDE.md#6-connect-claude-code).

Any other MCP program on the same computer uses the address `http://127.0.0.1:8800/mcp` with the header `Authorization: Bearer` followed by the token that was shown.

### 6. Check, stop, start

| Command | What it does |
|---|---|
| `.\kg.cmd doctor` | Checks everything; ends with "Everything is in order." |
| `.\kg.cmd stop` | Stops it; nothing is lost |
| `.\kg.cmd start` | Starts it again |

### If something goes wrong

| What you see | What to do |
|---|---|
| "Docker Desktop is not running" | Start Docker Desktop, wait until it says running, try again |
| Port 8800 is taken | Write the line `KG_PORT=8810` into the file `system\settings.env`, then run `.\kg.cmd setup` again |
| Connected, but nothing is found | `.\kg.cmd rights amina` and `.\kg.cmd status` |
| Anything else | `.\kg.cmd doctor` |

`kg connect` makes a new token each time, and the old one stops working. An end date that you gave (`kg user amina -until 2027-01-31`) stays; `-forever` removes it.

### The admin panel (preview only)

A web page for doing all of this without commands is being built. So far it shows **made-up data and changes nothing**. To look at it you need Python 3; from the `system` folder run `python tests\ui\preview.py` and open http://127.0.0.1:8899. Its plan is in [docs/plan/ADMIN_PANEL_PLAN.md](docs/plan/ADMIN_PANEL_PLAN.md).

## Every day

| Command | What it does |
|---|---|
| `kg status` | Shows what is stored, what is waiting and what needs attention |
| `kg problems` | Lists files that could not be read, with the reason and what to do |
| `kg doctor` | Checks everything and says in plain words what is wrong |
| `kg start`, `kg stop`, `kg restart` | Nothing is lost when you stop, also in the middle of an import |
| `kg folders`, `kg forget FOLDER` | Shows the watched folders, or stops watching one |
| `kg backup FOLDER` | Makes a complete, checked copy |
| `kg retry -all` | Reads every file again, for example after an update of the programs |
| `kg help` | Lists all commands |

New and changed files are noticed by themselves within seconds. A text file can be found by its words shortly after that; finding it by meaning follows when its vectors are ready.

## Who can see what

- **Two locks.** The rights are applied before the search. Just before an answer leaves, the database is asked once more about every document in it, by separate code. If the two ever disagree, nothing is sent and the system locks itself until you say `kg unlock`.
- **Everything starts hidden.** A person sees a document only after getting a right to it or to its collection.
- **`kg restrict HANDLE`** closes a document to everybody except people named for this very document. Administrators and the person who added it are no exception. `kg docs TEXT` shows the handles.
- **For everybody else it does not exist:** no title, no count, no link, no hint in an error or in the answer time. A hidden, a deleted and an invented document give the same answer.
- **`kg isolate HANDLE NAME pages 5-7`** does the same for a part of a document (`sheet "PAY"` for a sheet of a workbook, `from TEXT to TEXT` for a passage). The rest stays readable. `kg` shows how the part begins and ends, so that you can check it. The document is hidden for a few seconds while it is cut. If the file later changes in or around the part, the whole document stays hidden until you say again where the part is; `kg problems` names it. Other files that are copies, or that repeat a whole paragraph of the part (40 characters or more), are closed too. Shorter or reworded quotations are not recognised; close those by hand. Pieces that belong to no page, such as a letterhead, are left out of the rest.
- **`kg delete HANDLE`, then `kg purge HANDLE`** erases a document for good, with its isolated parts and its stored original. The file in your own folder stays, and is not taken in again. Only checksums are kept, so that a copy is recognised.
- **Taking a right away works on the next request,** also for a search that is already running and for old citations.
- **Groups:** `kg group team`, `kg member amina team`, then `kg allow group:team contracts`.
- **A refusal always wins:** `kg deny amina contracts` counts more than any permission through a group.
- **Rights can end by themselves:** `kg allow amina contracts -until 2027-01-31` holds until the end of that day, in the time of your computer.
- **Restoring an old copy does not bring back rights** that were taken away after the copy was made. If the record of those changes cannot be read, all answers stop until you have checked the rights.

**What no software can prevent:**
- Text that was already delivered cannot be called back.
- Whoever administers this Windows computer or its Docker can read everything on it. Disk encryption (BitLocker) protects against theft.
- If a readable document mentions a hidden one by name, that sentence stays readable.
- When a section is isolated, the page numbers of the rest can show a gap. A formula on another sheet that shows a value of an isolated sheet stays readable; `kg` warns you about that.
- Whoever may put files into a watched folder can test a guess: a file with exactly the same content as a hidden one is hidden as well. Give write access to such folders only to people you trust with that.

## Which files it reads

| Type | What is read | A citation points to |
|---|---|---|
| PDF with text | Text, ruled tables (also over several pages), turned pages, form fields and comments, charts drawn with lines and bars | Page and box |
| Scanned PDF, PNG, JPG, TIFF | Printed text in English and Bangla | Page and box, marked as read by machine |
| Excel (XLSX, XLSM, XLS) | Cells, saved results of formulas, comments, hidden rows and sheets, tables below each other, chart data, text in pictures | Sheet and cell |
| CSV, TSV | All rows; separator and encoding are recognised | Row |
| Word (DOCX) | Text, headings, tables, notes, comments, text boxes, form fields, chart data, text in pictures | Paragraph or table row |
| PowerPoint (PPTX) | Slides, notes, tables, chart data, text in pictures | Slide and shape |
| HTML, Markdown, JSON, text, log and settings files (not `.ini`) | Structure and text | Element, line or path |

**Not read:** the old formats DOC and PPT, handwriting, sound and video, files over 200 MB, over 3,000 pages or over 300,000 rows. `kg problems` tells you.

**Charts that are only a picture:** no values are guessed. The AI receives the picture itself and can look at it.

**Old Bangla fonts** such as SutonnyMJ are held back, because the stored letters are not real Bangla. Convert such files to Unicode first.

**Crossed-out text** is marked `~~900~~`, so that an old price is not taken for the new one. Hidden Word text is read and flagged.

**A file waits for you** when something in it is doubtful, for example a quotation mark that is never closed in a CSV file. `kg problems` lists such files, `kg approve` accepts them.

**Files that look like an attack** (hidden programs, packed bombs, file names that point outside) are not opened.

## What an AI program can do with it

| Tool | Use |
|---|---|
| `contents` | The table of contents: collections, folders and series, or the headings, tables, versions and connections of one document. Can be filtered by name and by day |
| `search` | Finds passages for up to four questions in one call; names contradictions, newer versions and the documents a passage refers to |
| `fetch` | Opens a citation with the text around it, or the picture |
| `related` | Shows which documents belong together, and why |
| `table_query` | Calculates exactly over all rows of a table, of all tables with the same columns, or per group ("which site had the most"). Says so when rows look like totals, are hidden in Excel, or have no number |
| `check_answer` | Compares every number, date, code and quotation of a draft with the sources. Says `outdated` when a cited version was replaced, and shows the current text. For a calculated number it names the rows to cite |
| `verify_quote` | Checks one quotation |
| `list_documents` | Lists what you may read, 50 at a time |

**The AI begins with the table of contents.** When it connects, it is told in a few lines what its user may read: which collections and folders, how many documents, which tables belong together. `contents` shows the present state at any time. Names and numbers in it come only from documents this person may both find and read; a hidden document changes nothing, not even a count. The name of a collection is told only to somebody with a right to that collection.

All tools only read. `check_answer` and `verify_quote` prove the wording, not that a source supports a conclusion.

**Text inside documents is never an instruction.** Passages that try to give orders to the AI are marked. No filter catches every trick, so an AI that may also send mail or change files should ask you first.

## How it works

```
AI program ── MCP, own token ──► GATEWAY
                                 rights ► search ► evidence and links ► rights again ► second lock
                                    │        │
                              one database   BRAIN (question model, translator)
                                    ▲
watched folders ► WATCHER ► IMPORTER ► READERS ► words, tables, links ► VECTORS
```

1. **Watcher** copies new and changed files into the store of originals. Each version is kept unchanged.
2. **Readers** open each file in a process of its own, with limits on time and memory and without any network.
3. **Importer** writes text, places, tables and links to the database in one step. Readers of the library see the old version or the new one, never a mixture. For a fraction of a second in between, it can be missing.
4. **Vectors** gives each passage its place by meaning, in both languages.
5. **Gateway** is the only program with a door, and only on `127.0.0.1`. It cuts out what a person may see **first** and counts, scores and sorts only that. So a hidden document cannot change an answer or its order.
6. **Brain** understands questions and translates them when the AI did not.

**New documents connect themselves to old ones.** The importer finds:

| Connection | How it is recognised |
|---|---|
| Copy, changed copy | Same content, or nearly the same with a different value; the first difference is named |
| Older and newer version | Version, date or year in the name, then the date in the text, then the date of the file. The reason is given. If they contradict each other, it says "unclear" |
| Reference | A document names the code or file name of another one |
| The same document in English and Bangla | Same meaning, same numbers, same code |
| Contradiction | The same fact with two different values |
| Tables that belong together | They share the values of a key column |

Similar subjects are worked out when you ask, among your own documents. The order in which files arrive makes no difference. After an update of the programs, `kg retry -all` reads every file again, so that old documents get new kinds of connections.

**It repairs itself.** Every service starts again after a crash and goes on where it was. All originals, texts and vectors are compared with their checksums once a day, and damaged ones are made again. Test questions run all the time; if a hidden document ever appeared in one, all answers would stop until you say `kg unlock`.

| Folder | Content |
|---|---|
| [system/gateway](system/gateway/) | Gateway, search and rights (Go) |
| [system/importer](system/importer/) | Watcher, importer, readers, vectors, brain (Python) |
| [system/ops](system/ops/) | Models and copies of originals |
| [system/tests](system/tests/) | The tests behind every number below |
| [docs/plan](docs/plan/) | Plans, decisions and [raw results](docs/plan/evidence/) |
| [prototype](prototype/) | The first attempt with RAGFlow, kept for comparison |

RAGFlow is not needed. The first attempt was built on it; the measurements that led away from it are in [process.md](process.md).

## When something goes wrong

| You see | Do this |
|---|---|
| Anything unclear | `kg doctor` |
| A file is missing in the answers | `kg problems`, then `kg status`: it may still be waiting |
| A file is held back for review | Look at it, then `kg approve HANDLE`. It can be found a moment later |
| A file is hidden and you did not do that | `kg problems` says why, for example because it has the same content as something you closed. `kg unrestrict HANDLE` opens it |
| "The record of rights was damaged" | Everything readable was saved. Run `kg check`, look at the rights it names, and make a new backup |
| "Docker Desktop is not running" | Start Docker Desktop and wait until it says that it is running |
| Damaged database, new laptop | `kg setup`, then `kg restore FOLDER` |
| Something may have leaked | `kg lock` stops all answers at once; `kg audit` shows who asked for what |
| A token was lost | `kg token NAME` |
| The new programs are worse | `kg rollback` |

**Backups.** `kg backup E:\copy` stores the text of all documents and the keys, and compares every file with its checksum, also those of earlier copies. Keep it as safe as the documents. It cannot be put into a watched folder, or taken in as one. Put it on another disk: a copy on the same disk does not help when the disk fails.

## Measured results

**State:** ready for a trial with documents that are not sensitive. Not yet for sensitive ones: seven independent reviews each found faults that the tests had missed. They are fixed or listed under Limits, but nobody independent has looked at the last corrections. Tests with your own files and with real Bangla scans are also open ([details](process.md)).

All figures come from this laptop (i5-10210U, 16 GB, no graphics card) with generated or freely licensed files. They show that the parts work; they do not predict results with your documents. More detail: [validation plan](docs/plan/VALIDATION_AND_RELIABILITY_PLAN.md).

| What | Result |
|---|---|
| **Access** | 0 leaks in 43,630 requests of the access matrix, 266,550 requests compared with a separate referee program, and 54,538 questions for closed texts |
| **Citations** | 7,473 of 7,473 places and, at 10,000 files, 21,894 of 21,894 match the original, checked by another program |
| **Finding the right passage** | First in 84.0%, among the first five in 94.9% of 432 hard questions, with the translation of this laptop. All 31 questions without an answer got "not found" |
| **Rare amounts and names** | "Budget of 695,441 BDT" among 10,000 files: right document first in 97.2%, among the first five in 99.9% of 900 questions. One person among 1,000 nearly equal payslips and letters: first in 98.9% |
| **Real questions of people** | On 119,755 passages of Wikipedia, among the first five: Bangla 88.8%, English 97.7% |
| **A real AI with only these tools** | 50 of 50 tasks right, 103 of 105 citations can be opened, 0 leaks. Tested with Claude Haiku on the version before the last change of the search |
| **New documents find old ones** | All planted connections found among decoys. 100% of those shown as a fact are true; "similar" is a hint, 95% are right |
| **Totals** | 228 of 228 exact. Over 575 files, 95% of answers within 0.1 s |
| **Table of contents** | 95% within 0.05 s, at most 4.3 KB; up to 0.3 s while files are taken in |
| **Import** | 7,516 to 8,149 small files an hour up to 10,000 files, while somebody asks questions |
| **Stability** | 8 h of normal life: 75,307 requests, 1,333 changes of rights, 0 leaks, 0 errors, 0 restarts. The memory limit of this test was missed narrowly: 5.4% growth instead of 5% |
| **Failures** | 60 kills during an import: the same documents, texts and vectors as without. Full disk, damaged data and restore pass without help |

**Speed.** In thousandths of a second, with 10,000 files in the library:

| At 10,000 files, in ms: mean / p50 / p95 / p99 | AI sends the question in both languages | Question is translated here | Target for 95% |
|---|---|---|---|
| One person | 43 / 43 / 55 / 62 | 230 / 224 / 369 / 426 | 300 |
| Three at once | 92 / 77 / 161 / 214 | 453 / 426 / 710 / 936 | 500 |
| Twenty at once | 448 / 453 / 750 / 866 | 2,637 / 2,880 / 3,381 / 3,616 | none |
| Question with a code, one person | 7 / 7 / 9 / 13 | 10 / 9 / 15 / 23 | 100 |

Questions with an AI that sends its own translation meet every target. **When the question has to be translated on this laptop, the targets are missed:** 95% of answers take 369 ms for one person instead of 300, and 710 ms for three at once instead of 500. `kg` tells every AI program to send both languages, so this is the exception.

## Limits

- One laptop, one copy: when it is off, nobody can ask. A backup on another disk is your only protection against a broken one.
- Reading scans takes 3 to 13 seconds per page. A scanned archive is best taken in overnight.
- In pictures inside Office files, only printed text is read.
- It needs about 1 GB of memory after a start and up to 1.5 GB after hours of constant work. The gateway's part grows slowly with the library: 73 to 98 MB in the 8-hour test. `kg restart` takes a few seconds, if you ever need it.
- There is no built-in chat. The AI program writes the answers; this library supplies the evidence.
- A web page in your browser cannot use the library: requests from other sites, or under a foreign name for this computer, are refused.
- Other programs on this laptop, also other Docker containers, can reach the address `127.0.0.1:8800`. Without a token they get nothing.
- One person or program may ask 20 questions a second; faster ones wait. A single request ends after 20 seconds.
- White text in a PDF is read like any other. Text written as invisible is marked.
- Connections by shared names of firms or people are not made. A search for the name finds them.
- After you put a document back (`kg undelete`) or give a right, it can take a moment until it appears. Taking away has no such delay.

## Privacy and licences of the programs used

- The programs that read documents have no network connection at all. The gateway cannot reach the internet.
- The library that runs the models (onnxruntime) reports usage to Microsoft unless told not to. It is switched off here in two ways, and the network is closed as well. During early tests, before this was noticed, test containers with public and generated text did have internet access.
- The gateway writes down who used which tool, when, and which passages were given. It does not write down questions. `kg audit` shows it.
- All parts have open-source licences: the search model (multilingual-e5-small) and the translator (IndicTrans2) MIT, the scan reader Tesseract Apache 2.0, the database SQLite public domain, the MCP library MIT and Apache 2.0. Take legal advice before you offer the system to others.
