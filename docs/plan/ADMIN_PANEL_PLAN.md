# Plan: a redesigned admin panel that does everything, with no typing

## Context

You saw the first preview. You don't like the colour, you want better design and taste, and you don't want to type commands: everything in the guide must be possible in the panel. The answer to your question was **no**: the earlier plan left backup, restore, update, parts of documents, translation words and more in `kg`.

Your new choices: **black, white and shades of grey**, **super professional, easy to navigate and understand**, and **a small Windows helper** so that every job is a button.

## What was wrong with the first preview

My own critique, run with the design skills:

| Problem | Fix |
|---|---|
| Empty circles look like "choose one" radio buttons, but each is an independent right | Cells say it in words: **Reads**, **Via Finance**, **Blocked**, or an "add" mark on hover |
| The board needs a legend, a paragraph of instructions and a sentence bar to be understood | With worded cells all three go |
| No starting point: a new admin doesn't know what to do first | A Home screen with the steps and their state |
| Large blank space on the right in a wide window | Full-width layout with a side menu |
| Weak top bar and a plain file list; nothing shows where you are | Grouped side menu, page titles, clear file types and status |

## The new design

**Shades of grey with near-black.** Depth comes from a fixed grey scale, not from colour:

| Grey | Used for |
|---|---|
| Near-black `#111113` | Main buttons, titles, the selected menu item, "Reads" |
| Dark grey `#44444A` | Body text |
| Mid grey `#71717A` | Secondary text, icons (still readable: 4.8 to 1) |
| Light grey `#E4E4E7` | Lines, field borders, "Via a team" |
| Pale grey `#F4F4F5` | Side menu, table headers, hover |
| White | Where you work |

Colour appears only when something needs you: amber for "needs a look", red for blocked and erase, a small green dot for "running". State is always also written in words. The dark version uses the same scale reversed and follows Windows.

**Easy to navigate and understand:**

- A side menu with six places, always in the same spot, named in everyday words.
- Every screen: a title, one line saying what it is for, one main button.
- **Home** shows the four first steps until they are done, then only what needs you, each with a button that takes you there.
- One search box (also `Ctrl+K`) finds any document, person, collection or action.
- Details always open in the same kind of side panel, and the back button and Escape work.
- No jargon: "Documents", "People", "Connect an AI"; never "token", "purge" or "handle".
- No decoration, no cards around everything. Bangla looks as good as English.

```
 Library            |  Who can read what                        [Add person]
                    |  Click a cell to give or take back access.
 Home               |
 Documents          |                Contracts     HR policies   Finance
 People             |  Finance team  [Reads]           +         [Reads]
 Activity           |  Amina          Via Finance   [Reads]       Via Finance
 Care               |  Rahim         [Reads to 30 Jan] +          Blocked
 Settings           |
                    |
 ● Running          |
 [Stop answers]     |
```

**You choose from real pictures.** I first build Home, People and a document panel in two versions of the grey design (a light side menu, and a dark side menu), and you pick before the rest is built.

## Everything from the guide, as buttons

| In the guide | In the panel |
|---|---|
| `setup`, `start`, `restart`, `stop` | Double-click `Open Library.cmd`; Restart and Shut down in Care |
| `add`, `folders`, `forget` | Documents: drag and drop, **Add a folder from this computer** (a normal Windows folder window opens), Stop watching |
| `status`, `problems`, `approve`, `retry`, `retry -all` | Home shows what needs you; Accept, Read again, Read everything again |
| `docs`, `cite` | Search all documents; open one to see its citations |
| `user`, `connect`, `token`, `user-off/on`, `users`, end dates | People and each person's panel, including "no end date" |
| `group`, `member`, `member-remove` | Teams on the board and in the panels |
| `allow`, `deny`, `revoke`, `undeny`, `-op` | Board cell and its menu; "find only" and "read only" under More |
| Rights on one document, `who`, `restrict`, `unrestrict` | Document panel: who can read it, give one person just this file, close it |
| `rights` | Each person's "What their AI can see" |
| `isolate`, `rejoin` | Document panel, **Protect a part**: choose pages, a sheet or a passage, see exactly what gets hidden and the warnings, then confirm |
| `delete`, `undelete`, `purge` | Remove, Bring back, Erase for good |
| `word`, `word-remove`, `words` | Settings, Translation words |
| `lock`, `unlock` | Stop answers button, always visible |
| `audit` | Activity |
| `doctor`, `check`, `test`, `logs` | Care: one "Check everything" button with plain results and fixes; technical logs below |
| `backup`, `restore` | Care: choose a folder in a Windows window; list of backups; restore asks you to confirm; warning if there is no backup or it is old |
| `update`, `rollback` | Care: with progress, and "Go back to the earlier version" |
| Port and other settings, forgotten password | Settings; `Reset admin password.cmd` to double-click |

**What stays outside the panel:** installing Docker Desktop once, and double-clicking `Open Library.cmd`. If Docker itself is broken, the start window says so in plain words.

## The helper

`system/helper.ps1`, started hidden by `Open Library.cmd`, on Windows.

- The panel leaves a request in a shared folder; the helper reads it, does the job through the existing `kg.ps1`, and writes progress back. No new network port.
- **Fixed list of jobs only.** The panel cannot send a command or a folder path. Folders are chosen by you in a Windows window that the helper opens. So even a broken-into panel cannot reach the rest of your disk.
- The panel is not given control of Docker, which would amount to full control.
- If the helper is not running, those buttons say so and tell you to double-click `Open Library.cmd`. Everything else keeps working.
- During restore or update the panel shows progress and reconnects by itself.

## How the rest is built

Unchanged from the approved plan and still required: separate `admin` service on `127.0.0.1:8801`; all changes through `change()` in `journal.go`; password sign-in; library folder with its own watcher; several AI connections per person (`tokens` table); every AI program on this laptop, but not the ChatGPT or DeepSeek websites.

Added:

- Data-returning versions of `who`, `rights`, `cite`, `problems`, `status`, `audit` (today they print text) in `system/gateway/admin.go`, used by both the panel and `kg`.
- `isolate` split into "show what would happen" and "do it".
- From the review of step 1: cells carry result and setting separately (already in the preview); token checks in both access locks with triggers on `tokens`; `disconnect` counts as tightening; strict content rules sent by the preview server too; restoring a backup after going back to `v1` is tested and handled.

| File | Change |
|---|---|
| `system/gateway/web/` | Redesign: `app.css`, `app.js`, `index.html` |
| `system/gateway/web.go` (new), `admin.go`, `main.go`, `journal.go`, `schema.sql`, `store.go`, `lock.go`, `support.go` | Service and shared functions |
| `system/helper.ps1`, `Open Library.cmd`, `Reset admin password.cmd` (new), `system/kg.ps1`, `compose.yml` | Helper and start |
| `system/importer/watcher.py`, `scan.py` | Library folder |
| `README.md`, `docs/GUIDE.md`, `process.md` | Panel first, commands as an appendix |

## Order of work

1. **Redesign, two versions, pictures for you.** Stop and wait for your choice.
2. Service, sign-in, Home, Documents, People, Connect on real data.
3. Library folder and helper: add folder, backup, restore, update, health.
4. Activity, parts of documents, words, settings.
5. Full testing, corrections, documents.

## Verification

- **Command by command:** every row of the table above is done in the panel in a real browser and checked against what `kg` and MCP then report. A command with no passing panel test counts as missing.
- **Every control** (Playwright, checklist in `system/tests/ui/CHECKLIST.md`): normal use, wrong input, double-click, waiting and failure states, keyboard only, light and dark, laptop, small and phone widths, long English and Bangla names, empty and very full.
- **Easy to understand:** a fresh reviewer who knows nothing about the system does the main tasks from the screen alone; wherever it hesitates, the screen changes. Clicks and time for the main tasks are counted.
- **Design:** `design-critique`, `ux-copy` and `accessibility-review` plus the automatic axe check on every screen; contrast of every grey in both versions. These are AI reviews; your own try is the best test.
- **Access:** after every kind of change the same question is asked through MCP; `e9_access.py` shows 0 leaks; Go tests pass; no request works without sign-in.
- **Helper:** unknown jobs and injected paths are refused; cancel in the folder window; helper stopped mid-job; failed restore and failed update leave the running data as it was.
- **AI programs:** really connected where possible without an account, otherwise marked "format checked only".
- **Whole path:** empty state to a cited answer, three times in a row, without typing a single command.
- Test data only, in a separate test project that is removed afterwards. Your files, other containers and AI settings are not touched. Failures are reported.
