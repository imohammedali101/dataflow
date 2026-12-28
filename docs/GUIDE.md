# Dataflow: the complete guide

Dataflow is a private library on this laptop. You put documents into folders. An AI program such as Claude Code asks the library questions and gets back passages with the exact page, cell or paragraph they come from, and only from documents its user is allowed to see. English, Bangla and mixed text work.

State of 27 December 2026. The commands in this guide were checked against the program code; they were not run again for the guide.

## Contents

1. [Start and connect](#start-and-connect)
2. [In one page](#in-one-page)
3. [What it can do](#what-it-can-do)
4. [Every command](#every-command)
5. [Asking through an AI](#asking-through-an-ai)
6. [How new and changed files are handled](#how-new-and-changed-files-are-handled)
7. [Care and trouble](#care-and-trouble)
8. [How it works inside](#how-it-works-inside)
9. [Limits and measured results](#limits-and-measured-results)

## Start and connect

This takes you from a switched-off laptop to the first answer.

### 1. Start Docker Desktop

Open Docker Desktop and wait until it says that it is running. To have it start by itself after a restart, switch on "Start Docker Desktop when you sign in" in its settings.

### 2. Open a terminal in the `system` folder

Get the code as described in the [README](../README.md#2-get-the-code), then in PowerShell:

```
cd dataflow\system
.\kg.cmd help
```

The commands in this guide are written `.\kg`. On a new computer PowerShell usually refuses `.\kg` with "running scripts is disabled": type `.\kg.cmd` instead, which always works. In the old Command Prompt, plain `kg` works.

**To type `kg` from any folder** (optional), add the `system` folder to your user path once, while you are in it, then open a new terminal:

```
[Environment]::SetEnvironmentVariable('Path', [Environment]::GetEnvironmentVariable('Path','User').TrimEnd(';') + ";$PWD", 'User')
```

### 3. First time only: set it up

You need 15 GB of free disk space.

```
.\kg setup
```

On a new computer it builds the programs and downloads the models, which takes 15 to 30 minutes and needs internet. Later it only checks what is there. It ends with:

```
Ready. AI programs on this computer can reach it at http://127.0.0.1:8800/mcp
```

The library starts empty. The test libraries used during development are separate.

### 4. Later, and after a restart of the laptop

| You want to | Command |
|---|---|
| Start it | `.\kg start` |
| See what is stored and what is waiting | `.\kg status` |
| Check everything | `.\kg doctor` (it ends with "Everything is in order.") |
| Stop it | `.\kg stop` (nothing is lost, also during an import) |
| Restart it | `.\kg restart` |

The programs are set to start again by themselves when Docker Desktop starts, unless you stopped them with `kg stop`. If in doubt, run `.\kg start`; it does no harm.

### 5. Put in documents and decide who sees them

```
.\kg add "D:\Documents\Contracts" contracts
.\kg user amina
.\kg allow amina contracts
```

- `add` takes in the folder into the collection `contracts` and keeps watching it. Your files are only read, never changed.
- `user` makes a person (or a program) known. It prints a secret token once. You do not need it if you use `connect` in the next step.
- `allow` lets that person read the collection. Without this step the person sees nothing.

Try it first with about 100 files that are not sensitive. `.\kg status` shows how far the import is.

### 6. Connect Claude Code

**Step 1: make the Claude Code command available.** If you use Claude Code only inside VS Code, the command `claude` is not known in the terminal. The program comes with the extension. Run this in PowerShell, again in each new terminal:

```
$claude = (Get-ChildItem "$env:USERPROFILE\.vscode\extensions\anthropic.claude-code-*\resources\native-binary\claude.exe" | Sort-Object LastWriteTime | Select-Object -Last 1).FullName
```

(If you have installed the Claude Code command line program, type `claude` wherever this guide writes `& $claude`, and skip this step.)

**Step 2: make a token.**

```
.\kg connect amina
```

It prints one line that begins with `claude mcp add` and holds a real token.

**Step 3: run that line with `& $claude` in place of `claude`:**

```
& $claude mcp add --scope user --transport http knowledge http://127.0.0.1:8800/mcp --header "Authorization: Bearer kg_..."
& $claude mcp list
```

`mcp list` should show `knowledge` as connected. Then start a new Claude Code session, type `/mcp` to see the library and its tools, and ask: *"What is in the library?"* and then a question about one of your documents.

Claude Code keeps the token in its own settings file. Treat that file as a secret.

### 7. Connect another MCP program

Any program on **this computer** that speaks MCP over HTTP and lets you set a header:

| Setting | Value |
|---|---|
| Address | `http://127.0.0.1:8800/mcp` |
| Header | `Authorization: Bearer <token>` |

Programs on other computers, web pages and cloud services cannot reach it. This is deliberate.

### 8. When connecting does not work

| What you see | What to do |
|---|---|
| The program cannot reach the address | `.\kg doctor`; Docker Desktop must be running |
| "Unauthorized" (401) | The token is old or wrong. Run `.\kg connect NAME` again, then `& $claude mcp remove knowledge` and the new line (set `$claude` first, step 6) |
| Connected, but nothing is found | The person has no rights yet (`.\kg rights NAME`), or the files are still being read (`.\kg status`) |
| Port 8800 is taken by another program | Put `KG_PORT=8810` in the file `system\settings.env`, run `.\kg restart`, and connect again with the new address |
| You want to disconnect | `& $claude mcp remove knowledge`; to lock the person out, `.\kg user-off NAME` |

`kg connect` and `kg token` make a new token each time, and the old one stops at once. One token belongs to one person, so give each person or program their own name.

## In one page

| Question | Answer |
|---|---|
| What is it for? | Asking an AI about your own documents, with proof for every answer and strict rights per person |
| Where does it run? | Entirely on this laptop, in Docker |
| What leaves the laptop? | Nothing by itself. A cloud AI such as Claude receives the passages it asks for, and the outline of what its user may read |
| Can it change my files? | No. It only reads them |
| Can the AI change anything? | No. All its tools only read |
| Who writes the answers? | The AI program. Dataflow supplies the evidence; it has no chat of its own |
| Is it ready? | For a trial with documents that are **not sensitive**, with somebody watching. Not yet for sensitive ones |

## What it can do

### Reading files

| Type | What is read | A citation points to |
|---|---|---|
| PDF with text | Text, ruled tables (also over several pages), turned pages, form fields, comments, charts drawn with lines and bars | Page and box |
| Scanned PDF, PNG, JPG, TIFF | Printed English and Bangla (OCR) | Page and box, marked as read by machine |
| Excel (xlsx, xlsm, xls) | Cells, saved formula results, comments, hidden rows and sheets, several tables on a sheet, chart data, text in pictures | Sheet and cell |
| CSV, TSV | All rows | Row |
| Word (docx) | Text, headings, tables, notes, comments, text boxes, form fields, chart data, text in pictures | Paragraph or table row |
| PowerPoint (pptx) | Slides, notes, tables, chart data, text in pictures | Slide and shape |
| HTML, Markdown, JSON, text, log, YAML, CFG and CONF files | Structure and text | Element, line or path |

- **Not read:** old DOC and PPT files, handwriting, sound, video, files over 200 MB, over 3,000 pages or over 300,000 rows.
- **Old Bangla fonts** (Bijoy, SutonnyMJ) are held back, because the stored letters are not real Bangla. Convert them to Unicode.
- **Crossed-out text** is marked `~~like this~~`, so an old price is not taken for the new one. Hidden text is read and flagged.
- **Charts that are only a picture:** no values are guessed. The AI can look at the picture itself.
- **Files that look like an attack** (packed bombs, hidden programs, file names that point outside) are not opened.
- `.\kg problems` lists every file that was not read, with the reason and what to do.

### Finding

- Search by words and by meaning, in English and Bangla, also a question in one language about a text in the other.
- Codes, rare amounts and rare names get extra weight, so "budget of 695,441 BDT" finds the one document with that number.
- If nothing answers the question, it says so.

### Understanding the library

- **Table of contents:** collections, folders, series of similar files, and for one document its headings, tables, versions and connections.
- **Totals:** exact sums, averages, minimum, maximum and counts over one table or over all tables with the same columns, also per group.
- **Connections:** copies, changed copies, older and newer versions, references, translations, contradictions, tables that belong together, similar subjects.
- **Checking an answer:** every number, date, code and quotation of a draft is compared with the sources, and an outdated source is reported.

### Protecting

- Rights per person and group, for a collection, a single document or even pages of a document.
- What you may not see does not exist for you: no title, no count, no hint in an error or in the time an answer takes.
- A record of who used which tool and which passages were given. Questions are not recorded.

### Looking after itself

- Programs that crash start again and go on where they were.
- Stored originals, texts and vectors are compared with their checksums once a day; damaged ones are made again.
- A test question runs every minute. If a hidden document ever appeared, all answers would stop until you unlock.

## Every command

Type these in the `system` folder with `.\kg` in front. `.\kg help` shows the list.

### Folders and files

| Command | What it does | Example |
|---|---|---|
| `add FOLDER COLLECTION` | Takes in a folder and watches it | `.\kg add "D:\Payroll" payroll` |
| `folders` | Lists watched folders, marks those that are away | |
| `forget FOLDER` | Stops watching; the documents stay in the library | `.\kg forget "D:\Payroll"` |
| `status` | Numbers, waiting files, free disk, services | |
| `problems` | Files that could not be read, need a look or disappeared | |
| `approve HANDLE` | Accepts a reading that was held back | |
| `retry` | Reads all failed files again | |
| `retry -all` | Reads every file again, for example after an update | |
| `docs [TEXT]` | Finds documents and shows their handle | `.\kg docs invoice` |
| `cite HANDLE` | Shows citations of a document | |

A folder that contains a backup or the program itself is refused. Folders may not overlap.

### People and groups

| Command | What it does |
|---|---|
| `user NAME [-until DATE]` | Makes or renews a person; shows a token once |
| `connect NAME [-until DATE \| -forever]` | New token, with the line for Claude Code |
| `token NAME [-until DATE \| -forever]` | Replaces a lost or leaked token |
| `user-off NAME`, `user-on NAME` | Switches a person off or on |
| `users` | Lists people, end dates and groups |
| `group NAME` | Makes a group |
| `member NAME GROUP [-until DATE]` | Puts a person into a group |
| `member-remove NAME GROUP` | Takes them out |

Dates are written `2027-01-31` (to the end of that day) or `2027-01-31T17:00`, in your time. An end date stays until you give another one or `-forever`.

### Rights

WHO is a name or `group:NAME`. WHAT is a collection name or `doc:HANDLE`.

| Command | What it does |
|---|---|
| `allow WHO WHAT [-op OP] [-until DATE]` | Gives a right |
| `deny WHO WHAT` | Refuses. A refusal always wins over any permission |
| `revoke WHO WHAT [-op OP]` | Takes a permission back |
| `undeny WHO WHAT [-op OP]` | Takes a refusal back |
| `who HANDLE` | Who can see this document |
| `rights NAME` | How many documents this person can reach |
| `restrict HANDLE`, `unrestrict HANDLE` | Closes a document to everybody except people named for this very document, also administrators and the person who added it |

```
.\kg group finance
.\kg member amina finance
.\kg allow group:finance payroll -until 2027-06-30
.\kg restrict abc123
.\kg allow amina doc:abc123
```

`-op` can be `search` (may find) or `excerpt` (may read passages). Without `-op` you give everything, which is what you normally want: a document is only named to somebody who may both find and read it. (The program also accepts `open` and `download`; no tool uses them today.) Write `group:finance`, not `@finance`, because PowerShell swallows the `@`.

Taking a right away works on the next request, also for old citations and searches already running.

### Parts of a document

| Command | What it does |
|---|---|
| `isolate HANDLE NAME pages 5-7` | Pages or slides get rights of their own |
| `isolate HANDLE NAME sheet "PAY"` | The same for a sheet |
| `isolate HANDLE NAME from "TEXT" to "TEXT"` | The same for a passage |
| `rejoin HANDLE NAME` | Puts it back |

The command shows the handle of the new hidden section. Give rights with `.\kg allow NAME doc:SECTIONHANDLE`. The document is hidden for a few seconds while it is cut. If the file later changes in or around the section, the whole document stays hidden until you say again where the section is. Exact copies and documents that repeat a whole paragraph of it are closed too; shorter or reworded quotations are not recognised. Read the warnings the command prints, for example about formulas on other sheets.

### Removing

| Command | What it does |
|---|---|
| `delete HANDLE` | Removes a document from every answer |
| `undelete HANDLE` | Brings it back |
| `purge HANDLE` | Erases a deleted document and its stored copy for good |

The file in your own folder stays. After `purge` it is not taken in again. Older backups still contain it.

### Words for translation

`word BANGLA ENGLISH` teaches a pair of words that belong together, `word-remove BANGLA ENGLISH` removes it, `words` lists them. Use it for your own terms.

### Care

| Command | What it does |
|---|---|
| `setup`, `start`, `stop`, `restart` | See [Start and connect](#start-and-connect) |
| `doctor` | Checks everything in plain words |
| `check` | Checks the database against the record of rights |
| `test` | 60 test questions from random documents |
| `audit [COUNT]` | The newest entries of the record of use |
| `logs [SERVICE]` | `gateway`, `brain`, `reader`, `importer`, `vectors` or `watcher` |
| `lock`, `unlock` | Stops or resumes all answers |
| `backup FOLDER`, `restore FOLDER [NAME]` | See [Care and trouble](#care-and-trouble) |
| `update`, `rollback` | New programs, and back again |

## Asking through an AI

You talk to the AI in normal language. It uses these tools. When it connects, it is told what its user may read.

| Tool | What it does | Main inputs |
|---|---|---|
| `contents` | Table of contents: library, a collection or folder, or one document | `in`, `document`, `series`, `name_contains`, `since`, `after` |
| `search` | Finds passages | `query`, `query_in_other_language`, up to 3 `more_queries`, `limit` (1 to 20, default 6) |
| `fetch` | Opens a citation, with the text around it or the picture | `evidence_id`, `context` (0 to 10), `picture` |
| `related` | Documents connected to one, and why | `document` |
| `table_query` | Exact calculation over tables | `document`, `op` (describe, sum, avg, min, max, count), `column`, `filters`, `group_by`, `all_files_with_same_columns` |
| `check_answer` | Checks a draft before you get it | `answer`, `evidence_ids` |
| `verify_quote` | Checks one quotation | `evidence_id`, `quote` |
| `list_documents` | Lists readable documents, 50 at a time | `after` |

### Questions that work well

- "What is in the library? Which registers share the same columns?"
- "What does the Meghna contract say about late delivery? Cite the source."
- "Which version of the safety rules is valid now?"
- "Total annual maintenance budget by site, over all registers."
- "Does anything contradict the price in this quotation?"
- "বিলম্বে সরবরাহের জরিমানা কত?"

### Reading the answers

- A **citation** (`evidence_id`) can be opened again with `fetch` and names file, version and place.
- **`check_answer`** marks each statement `supported`, `outdated` (only an older version says it), `elsewhere` (only another document says it) or `not_found`. It checks wording and numbers, **not** whether a source really supports a conclusion.
- **"Not found"** is the same for a document that does not exist, was deleted, or that you may not see.
- **Text inside documents is never an instruction.** Passages that try to give the AI orders are marked. No filter catches every trick, so if your AI can also send mail or change files, let it ask you first.

Ask for citations and, when numbers matter, ask the AI to run `check_answer`. A person may ask 20 times a second; a single request ends after 20 seconds.

## How new and changed files are handled

```
file in your folder
  -> watcher notices it (every few seconds) and copies it into the store
  -> reader opens it in a closed process: text, tables, places
  -> importer stores it and connects it with what is there
  -> words searchable ........ shortly after
  -> meaning searchable ...... when its vectors are ready
```

| What you do | What happens |
|---|---|
| Add a file | Read and searchable by itself. Scans take 3 to 13 seconds a page |
| Change a file | A new version is stored. The old version stays, is marked not current, and search gives the new one |
| Save the new text under a new name (`contract v2.docx`) | Recognised as a newer version if the names match apart from version, date or words like draft. Old citations are reported as outdated |
| Move or rename a file inside the folder | It stays the same document, with its rights and history |
| Remove a file from the folder | It **stays in the library** and is reported as no longer in its folder. Use `delete` to remove it |
| Disconnect the disk | Nothing changes until it is back |

Temporary and half-downloaded files, `.ini` files, hidden files starting with a dot, shortcuts and links are ignored.

### Connections between documents

| Connection | How it is recognised |
|---|---|
| Copy or changed copy | Same content, or nearly the same with a different value; the first difference is named |
| Older and newer version | Version, date or year in the name, then the date in the text, then the file date; the reason is given, "unclear" if they disagree |
| Reference | One document names the code or file name of another |
| Same document in English and Bangla | Same meaning, same numbers, same code |
| Contradiction | The same fact with two values |
| Tables that belong together | Shared values of a key column |
| Similar | Worked out when asked, among your own documents. A hint, not a fact |

In tests, everything shown as a fact was true; "similar" was right about 95% of the time. Connections by shared names of firms or people are not made; search for the name instead. After an update, `.\kg retry -all` gives old documents the new kinds of connections.

## Care and trouble

### Backup and restore

```
.\kg backup E:\dataflow-backup
.\kg restore E:\dataflow-backup
```

- A backup holds the text of all documents **and the keys**. Keep it as safe as the documents.
- Put it on **another disk**. A copy on the same disk does not help when the disk fails.
- Every file is checked against its checksum. Rights you took away after the backup stay taken away after a restore. A restore that fails leaves the running data as it was.

### Updating

`.\kg update` builds the current source, tries it on a copy of your data and switches only if that passes. `.\kg rollback` goes back.

### When something is wrong

| Problem | Do this |
|---|---|
| Anything unclear | `.\kg doctor` |
| A file is missing in the answers | `.\kg problems`, then `.\kg status` |
| A file is held for review | Look at it, then `.\kg approve HANDLE` |
| A file is hidden and you did not hide it | `.\kg problems` says why; `.\kg unrestrict HANDLE` opens it |
| Free memory is low | Close programs; restarting Docker Desktop gives memory back, nothing is lost |
| Disk nearly full | Free space; new files wait, nothing is lost. Keep 15 GB free |
| "The record of rights was damaged" | `.\kg check`, look at the rights it names, make a new backup |
| All answers stopped | The system locked itself. `.\kg audit` and `.\kg check`, then `.\kg unlock` when you are sure |
| Something may have leaked | `.\kg lock` at once, then `.\kg audit` |
| New laptop or damaged database | `.\kg setup`, then `.\kg restore FOLDER` |

## How it works inside

### The programs

```
AI program -- MCP + token --> GATEWAY (127.0.0.1:8800)
                               |  rights -> search -> evidence -> rights again -> second lock
                               |                |
                          one database        BRAIN (question model, translator)
                               ^
your folders -> WATCHER -> IMPORTER <- READERS
                               |
                            VECTORS
```

| Service | Job | Network | Memory limit |
|---|---|---|---|
| gateway (Go) | The only door: rights, search, tools, record of use | This computer only, no way out | 1,200 MB |
| brain | Understands questions, translates them | Private, inside only | 1,400 MB |
| reader | Opens files, each in its own process | None | 1,800 MB |
| importer | Writes text, places, tables, connections | None | 1,100 MB |
| vectors | Gives each passage its place by meaning | None | 900 MB |
| watcher | Looks at your folders, mounted read-only | None | 1,100 MB |

The limits are ceilings. In use it needs about 1 GB after a start, and up to about 1.5 GB after hours of constant work. All run without root, read-only, with all extra powers removed.

### The path of a question

1. The gateway finds the person from the token.
2. It works out what that person may find and read, **before** searching. Only that part is counted, scored and sorted, so a hidden document cannot change an answer or its order.
3. It searches by words and by meaning, adds the other language (yours, or its own translation), and joins the two lists.
4. It builds citations and names connections.
5. It looks at the rights again, in case you changed them in the meantime.
6. A **second lock**, written separately, asks the database once more about every document in the answer. If the two disagree, nothing is sent and the system locks itself.

### Storage

One SQLite database for text, tables, connections and rights, a store of original files in which each version is kept unchanged, and search index files. They live in Docker volumes starting with `kg_`. Do not edit them by hand. The models are multilingual-e5-small (search), IndicTrans2 (translation) and Tesseract (scans), all with open licences.

The code is in [system/gateway](../system/gateway/), [system/importer](../system/importer/) and [system/ops](../system/ops/).

## Limits and measured results

All figures are from this laptop (i5-10210U, 16 GB, no graphics card) with generated or freely licensed files. They show that the parts work. They do **not** predict results with your documents.

### Results

| What | Result |
|---|---|
| Access | 0 leaks in 43,630 requests of the access matrix, 266,550 checked by a separate program, 54,538 questions for closed texts |
| Citations | 21,894 of 21,894 places correct at 10,000 files |
| Finding (432 hard questions) | Right passage first 84.0%, in the first five 94.9%. All 31 questions without an answer got "not found" |
| Real questions on Wikipedia | In the first five: Bangla 88.8%, English 97.7% |
| Rare amounts, 10,000 files | First 97.2%, in the first five 99.9% |
| A real AI (Claude Haiku) | 50 of 50 tasks right, 103 of 105 citations can be opened, 0 leaks |
| Totals over 575 files | 95% within 0.1 s |
| Import | 7,500 to 8,100 small files an hour, up to 10,000 files |
| 8 hours of use | 75,307 requests: 0 leaks, 0 errors, 0 restarts |
| Failures | 60 kills during an import, full disk, damaged data: recovered |

Speed with 10,000 files, 95% of answers:

| | AI sends the question in both languages | Translated on the laptop | Target |
|---|---|---|---|
| One person | 55 ms | **369 ms** | 300 ms |
| Three at once | 161 ms | **710 ms** | 500 ms |

The library asks every AI to send both languages, so the slow case should be the exception.

### What was missed or not tested

- **Speed is missed** when the laptop has to translate the question.
- **Memory:** in the 8-hour run the gateway used 5.4% more in hour 8 than in hour 5; 5% were allowed. It matches the growth of the library.
- **Grouped totals** are longer than aimed for (6.3 KB, target 4).
- **Not repeated on the final version:** the speed test, rare amounts, totals, the import up to 10,000 files, the connections test with decoys (where the "shown as a fact" and 95% figures come from) and the real AI. The final version differs from the earlier ones only in the gateway.
- **Never tested:** your own files, and real Bangla scans.
- Seven independent reviews each found faults the tests had missed. They are fixed or listed here, but the last corrections have not had an independent look.

### Limits that stay

- One laptop, one copy. When it is off, nobody can ask.
- Text already delivered cannot be called back.
- Whoever administers this Windows computer or its Docker can read everything on it. Use disk encryption (BitLocker) against theft.
- If a readable document mentions a hidden one by name, that sentence stays readable.
- Whoever may put files into a watched folder can test a guess: a file identical to a hidden one is hidden too.
- Other programs and containers on this laptop can reach the address, but get nothing without a token.
- A statement such as "raised from 500 to 650" still counts as support for "500". A year counts as supported if it stands in another date of the text. "CT 7788" is not recognised as CT-7788. Version numbers above 99 are not read as versions.
- After you give a right or undelete, it can take a moment to appear. Taking away has no delay.
- White text in a PDF is read like any other.

## More

- [README](../README.md): the short introduction
- [process.md](../process.md): what was done, when, and what failed
- [Validation plan](plan/VALIDATION_AND_RELIABILITY_PLAN.md): every test and its data
- [Requirements and decisions](plan/REQUIREMENTS_AND_DECISIONS.md)
