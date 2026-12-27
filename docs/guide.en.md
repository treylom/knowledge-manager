# Knowledge Manager Detailed Guide (English)

> [← Back to README](../README.en.md) · [Changelog](../CHANGELOG.md)

This guide covers every Knowledge Manager (KM) command, option, safety rule, and troubleshooting step in detail. General usage comes first; repository cloning, direct CLI commands, hooks, and config keys are grouped in the **Developer Guide** at the end.

---

## Table of Contents

- [Install and Update](#install-and-update)
- [Suggested Command Without Typing It (Auto-Routing)](#suggested-command-without-typing-it-auto-routing)
- [`/km:search` — Search Your Vault](#kmsearch--search-your-vault)
- [`/km:knowledge-manager` — Turn Material into Notes](#kmknowledge-manager--turn-material-into-notes)
- [`/km:setup` — First-Time Setup](#kmsetup--first-time-setup)
- [`/km:interview` — Vault Design Consultation](#kminterview--vault-design-consultation)
- [`/km:reform` — Bulk Changes (Plan First, Apply Separately)](#kmreform--bulk-changes-plan-first-apply-separately)
- [`/km:bulk` — File a Whole Folder (Plan Table First, Filing After You Confirm)](#kmbulk--file-a-whole-folder-plan-table-first-filing-after-you-confirm)
- [`/km:tofugraph` — Run the GraphRAG Search Engine](#kmtofugraph--run-the-graphrag-search-engine)
- [`/km:km-update` — Update the Plugin](#kmkm-update--update-the-plugin)
- [How Notes Are Stored](#how-notes-are-stored)
- [Korean Document Conversion — kordoc](#korean-document-conversion--kordoc)
- [Troubleshooting](#troubleshooting)
- [Developer Guide](#developer-guide)

---

## Install and Update

Type these three lines inside Claude Code, in order.

```text
/plugin marketplace add treylom/tofukyung-plugins
/plugin install km@tofukyung-plugins
/km:setup
```

The third line, `/km:setup`, walks you through the vault path, tool installation, and a short "how do you work?" interview. **Don't know your vault path?** Open Obsidian → ⚙️ (Settings, bottom left) → "Files and links" → copy the "Vault path" shown at the top. On Windows, write forward slashes (`/`) instead of backslashes (`\`): `C:/Users/...`.

To update the plugin to a newer version, run these two lines in a terminal, in order, and restart Claude Code. If you installed it as `km@knowledge-manager` before, write `knowledge-manager` in place of `tofukyung-plugins` in both lines.

```bash
claude plugin marketplace update tofukyung-plugins
claude plugin update km@tofukyung-plugins
```

**With auto-update on**, you don't have to run these two lines yourself. Go to `/plugin` → **Marketplaces** → **tofukyung-plugins** → **Turn on auto-update**. Other plugins you installed from the same marketplace are updated too.

### Moving from the Old Marketplace

If you installed KM with `/plugin install km@knowledge-manager`, you don't have to move. You keep getting new versions from that marketplace. Move only if you want to manage it together with our other plugins. Close Claude Code, run these three lines in a terminal, in order, and open it again.

```bash
claude plugin uninstall km@knowledge-manager
claude plugin marketplace add treylom/tofukyung-plugins
claude plugin install km@tofukyung-plugins
```

- Your notes, your settings, and the search index are kept outside the plugin folder, so they stay as they are. You don't need to run `/km:setup` again.
- Don't skip the first line. With KM from both marketplaces turned on, the old one may be used instead of the one you just installed. If you already have both, run only the first line.
- Auto-update is set for each marketplace. Even if you had it on before, turn it on once more after you move, as described above. If you already answered for the old marketplace, `/km:km-update` does not ask again.

---

## Suggested Command Without Typing It (Auto-Routing)

In Claude Code, a plain request also gets **one** matching `/km:` command suggested to Claude. For example: "list all my notes on trip planning" → `/km:search-w` · "save this to my vault <link>" → `/km:knowledge-manager` · "km q machine learning" → `/km:search-q`.

- It only suggests; it never runs the command. Without a vault word (vault · km · my notes) it suggests nothing, and it ignores text inside quotes or code, "how does it work?" questions, web or code searches, distances like `5km`, and bot messages (`sender_is_bot`).
- Write commands are suggested carefully: `/km:bulk` up to the plan table, `/km:reform` up to plan/check only (never apply; when a note does not show up in search it suggests `find`, which edits a note only after you choose). `/km:setup` and `/km:km-update` run only after you confirm.
- Turn it off with `KM_AUTO_ROUTE=off`, or `"routing": {"auto": false}` in `km-config.json`.
- To have your notes searched first even when a question has no vault word, run `/km:setup search-first on` once (off at first · recommended · `off` turns it off).
- Where hooks are not available (Codex and others, or a project-only install without the plugin), the trigger words in each command description guide the choice. (For internal hook and script details, see [Auto-Routing Hook Architecture](#auto-routing-hook-architecture) under Developer Guide.)

---

## `/km:search` — Search Your Vault

**When to use it**: When you think "I wrote that down somewhere." You don't need the note's title — ask a question.

**How to type it**
```text
/km:search What is MCP?
/km:search --deep compare prompt engineering techniques
/km:search --quick obsidian shortcuts
```

To pick the mode yourself, use the three short commands. They run in that mode whatever the question looks like, with a cap on how many evidence notes are read.

```text
/km:search-q obsidian shortcuts                    # quick (QUICK) · up to 3 evidence notes
/km:search-d compare prompt engineering techniques # deep (DEEP) · up to 8
/km:search-w list every meeting note               # wide (WIDE) · up to 20
```

Each one calls `/km:search` with the mode fixed, so the search order and answer format are the same. `/km:search-d` stops at 8 notes even when evidence is still missing and does not move up to the wide mode (plain `/km:search` may move from deep to wide).

The 3 · 8 · 20 read limits are instructions the command text gives Claude; no tool blocks a read past that number. The only count fixed by the mode is how many candidates are requested from the search server (5 · 10 · 20); the local candidate list is not cut by mode.

`search.graphrag: false` in `km-config.json` works the same way. You can write it in the folder where you ran the setup, at the top of the vault, or in `~/.config/km`; KM sees that it is off whichever folder you search from. There is one catch: if you wrote it anywhere other than the top of the vault and then rename or move the vault folder, KM no longer recognizes it. Run `/km:setup` again in the folder that has that settings file. KM also misses it if the settings name a subfolder of the vault and you point the search at the whole vault. With more than one vault, only the settings of the vault you are searching apply. The search procedure tells Claude to skip the search server, and the procedure's own blocks and the rule-lookup script do not contact it. It is not a tool-level block, though: if Claude skips the procedure and calls the configured server address directly, nothing stops that request (seen once in 200 public test questions).

With no flag, the command picks a mode from the shape of your question: one to three keywords or a "what is X?" question gets QUICK (a direct answer in 3–5 lines); a full sentence or a "compare / how to / difference" question gets DEEP (a structured analysis plus the surrounding link context). Add `--no-moc` to skip MOC notes (Maps of Content — index notes) and search only atomic notes. The search engine is chosen for you: GraphRAG server (if installed) → Obsidian CLI → Obsidian MCP → plain text search, falling through whenever a stage is missing.

**Where the result goes**: Only into the chat reply. This command is **read-only** — it never creates or edits a note. The last line of the reply, `검색: <tier> …`, tells you which engine answered.

### Left-Out Folders (`/km:index exclude`)

Folders left out with `/km:index exclude` are saved in the vault's own `km-config.json` (`search.excludeDirs`). The list is still there after the index cache is deleted, and when this file moves with the vault, those folders stay out of search on another machine or account too. If you keep `km-config.json` out of git, it does not reach your other machine, so leave the folders out there as well.

- **Left-out folders stay out of KM's search and saving** (and out of the index and the maps). If you ask Claude to open a file in such a folder directly, it opens. This is not a way to protect secrets.
- The link audit and `/km:reform` still look at left-out folders. Names of notes in them appear in the lists, and if you approve a plan those notes can be moved or edited too. Check the plan for left-out folders before you approve it. The report the link audit saves is also a note, so it can come up in a later search and show the names of left-out notes written in it.

### Past Conversations Too (Optional · Separate Plugin)

To search your past Claude Code conversations as well as your notes, install the [memory-bank](https://github.com/jung-wan-kim/memory-bank) plugin yourself. KM neither contains it nor installs it for you, but once it is installed and turned on, `/km:search` finds and uses it on its own — there is nothing to connect.

```text
/plugin marketplace add jung-wan-kim/memory-bank
/plugin install memory-bank@memory-bank-dev
```

After installing, start Claude Code again and ask anything with `/km:search`. The end of the answer's last line, `+ 메모리뱅크 …`, shows the current state (`ok` = searched · `글자 찾기만` = searched by words only, because the model that searches by meaning could not be downloaded · `준비 중` = not ready yet · `absent` = not installed · `꺼짐` = turned off). If it says `준비 중(부품 없음)`, some parts of memory-bank are not installed yet, and the «🧠 메모리뱅크» section of the answer shows one line that starts with `npm --prefix`. Copy that line, run it once in a terminal, and when it finishes, start Claude Code again; your past conversations are indexed from then on. If it still says `부품 없음` after that, run the new line shown in that answer once more. If it says `준비 중(부품 까는 중)`, memory-bank is installing those parts right now: leave it alone and do not run an `npm` line yet. Search again after a few minutes, and if it still says `부품 없음` then, run the line shown in that answer. If it says `준비 중(색인 빔)`, nothing is indexed yet: start Claude Code once more and search again a little later.

The first time a piece of a past conversation goes into an answer, you see one note (in Korean) that says: past conversations are searched too; the search runs on your PC and the pieces it finds are passed to Claude when it writes the answer; memory-bank also uses Claude (Haiku) to tidy up conversations. It ends with how to turn this off, naming the actual file on your computer.

- **Before you install it**: memory-bank reads every Claude Code conversation on this computer and keeps a copy and an index of them on the computer. Passwords or keys typed into a conversation are copied as they are. Some of it goes to Claude: (1) the pieces `/km:search` finds (three at most) when an answer is written, (2) decisions taken from past conversations with every message you send (memory-bank adds these by itself, with or without KM), (3) conversations when a session starts or ends, to tidy them up (Claude Haiku, a little of your usage). Folders left out with `/km:index exclude` are left out of note search only: if a conversation once quoted a note from such a folder, that piece can still come up. It takes about 1 GB of disk (measured with 1.11.0), plus a copy of your past conversations. The first time, it downloads the model that searches by meaning (about 130 MB) from huggingface.co. If your office network blocks that address, past conversations are searched by words only; start Claude Code once on another network and the model is downloaded in the background.
- **Turning it off**: when the plugin is disabled or uninstalled, KM stops reading past conversations too. To keep the plugin but leave it out of KM, put `"search": { "memoryBank": false }` in `~/.config/km/km-config.json` (read from every folder; for one folder only, use the `km-config.json` in that folder). If that file does not exist, create it with this one line: `{ "search": { "memoryBank": false } }`. This stops (1) only; to stop (2) and (3) as well, disable the plugin. To be asked first, write `"ask"` instead of `false`. Until you change it to `true`, past conversations are not searched and KM only tells you how to turn them on.

**Common mistake**: Typing `/km:search` with no question only prints the usage line. If you see "no related material in the vault", the material isn't there yet — add it first with `/km:knowledge-manager`.

---

## `/km:knowledge-manager` — Turn Material into Notes

**When to use it**: Whenever you meet a link, PDF, or video worth keeping. It summarizes, tags, links to related notes, and saves.

**How to type it**
```text
/km:knowledge-manager https://example.com/article
/km:knowledge-manager /path/to/document.pdf
/km:knowledge-manager https://threads.net/@user/post/123
/km:knowledge-manager https://youtube.com/watch?v=XXX
```

Accepted input: ordinary web URLs · YouTube · Threads/Instagram posts · PDF · Korean word-processor (HWP, HWPX) files · Word, Excel, and PowerPoint documents · Notion pages · "synthesize what's already in my vault".

HWP/HWPX, PDF, and PowerPoint (PPTX) files are converted to Markdown with [kordoc](https://github.com/chrisryugj/kordoc) first (PDFs always, whatever the page count or file size, without asking); Excel/Word files with complex tables also go through kordoc when the default reader can't handle them well (see "Korean Document Conversion — kordoc" below).

Web pages and social posts are opened with whichever browser is installed (Aside → ego lite) — km picks it by itself. With neither, it reads through Claude Code's built-in computer-use (on a Mac where you turned it on; it only looks at a page already on screen) or a plain fetch (WebFetch); it never asks you to install a browser tool. To save the images as well, add "include images" after the link.

The first time, it asks about detail level and how strongly to link; once the `/km:setup` interview has produced a profile (`_meta/USER-PROFILE.md`), those answers become defaults and you only confirm. Before saving, Claude looks for duplicates, contradictions, and gaps, and a script checks that links to related notes were actually written in. Smaller models sometimes skip this step.

If the notes in the target folder clearly follow a naming form such as `2026-12-24 Title`, a new note is named the same way. If you gave a name that does not fit, km suggests a fitting one once; say no and your name is used. Existing notes are never renamed. To set the form yourself, write something like `"YYYY-MM-DD title"` in `storage.obsidian.noteName` of `km-config.json`; write `false` to turn suggestions off. `/km:bulk` only tells you at the end how many names differ.

**Where the result goes**: Into your vault. Material you authored yourself goes under `Mine/`; everything else under `Library/` (for example, web and YouTube notes → `Library/Zettelkasten/<topic>/`, papers → `Library/Papers/`). When it finishes, a "processing report" lists every note with its path, and one line is appended to `_km-log.md`.

**Common mistake**: Converting a PDF with another tool before feeding it in. You don't need to — pass the PDF as it is, and km converts it to Markdown with kordoc whatever the page count or file size, then builds the note (it doesn't ask whether to convert). kordoc runs through `npx`, so Node.js must be installed. If the conversion fails, km tells you and carries on by reading the PDF directly.

---

## `/km:setup` — First-Time Setup

(= `/km:knowledge-manager-setup`)

**When to use it**: Once, right after installing. Again whenever you want to change the vault path. The two names run the same command (`setup` is the short alias).

**How to type it**
```text
/km:setup
```

It asks, in order: ① whether you use Obsidian → ② your vault path (or a local folder if you don't) → ③ tool connections (Obsidian and Notion are optional; no browser tool is installed) → ④ a **profile interview** of six questions about how you work (a conversation, not multiple-choice) → ⑤ generation of the config file `km-config.json` → ⑥ three "front door" documents for the vault (`000-START-HERE/`: START-HERE · VAULT-STRUCTURE · MOC-Map).

**Where the result goes**: `km-config.json` in your project folder; `_meta/USER-PROFILE.md` and the three `000-START-HERE/` documents in your vault.

**Common mistake**: Writing a Windows path with backslashes. Use `C:/Users/...`, not `C:\Users\...`.

### Managing Files with Tokens

**Keep files with tokens out of git**: that means a `km-config.json` that holds your Notion token, its copies (`km-config.backup.*.json`), and `.mcp.json`. If you change or remove the token, also delete the earlier settings files in `.km-kept` in the same folder (git ignores that folder on its own). If git tracks the folder they are in, go to that folder in a terminal and do this.
1. Add `km-config*.json` and `.mcp*.json` to `.gitignore`, one per line (create the file if there isn't one). On a Mac, add `.DS_Store` too; otherwise a new one can stop `/km:reform apply`.
2. If the file was ever committed, that alone does not stop it from being committed again. Run `git rm --cached km-config.json`. The file stays; git just stops tracking it. Do the same for the copies and `.mcp.json`.
3. Commit, including the changed `.gitignore`: run `git add .gitignore`, then `git commit -m "Keep token files out of git"`. What you removed in step 2 goes into the same commit.
4. If you ever pushed it, the token is still in the old commits. Issue a new token in Notion.
- If you also use this folder on another machine through git, pulling the commit from step 3 on that machine (`git pull`) deletes its `km-config.json` and `.mcp.json`. Before you pull, copy both files on that machine to a folder outside the vault, such as the desktop, and put them back afterwards. Without `km-config.json`, notes in left-out folders (`/km:index exclude`) and past conversations you turned off (`memoryBank`) can show up in searches again.
- If the file was edited on that machine, the pull stops and git tells you to commit your changes. Don't commit them. First copy the file outside the vault, then run `git checkout -- km-config.json` in a terminal (use `.mcp.json` if that is the one you edited) and pull again. Afterwards, put the copy back.
- If you use git yourself to go back to a tag or commit made before step 2, `km-config.json` goes back to its old content and is tracked again. Keep a copy outside the vault before you roll back.
- The list of left-out folders is in this file, so git no longer carries it. When you leave out another folder, do the same on your other machine.

---

## `/km:interview` — Vault Design Consultation

**When to use it**: When you're stuck on "how should I split folders, what should my MOCs be?" A 15-minute conversation produces a design.

**How to type it**
```text
/km:interview
```

It asks five anchor questions one at a time and follows up once on each answer (no option clicking). If you stop partway, what you've answered so far is saved with `completeness: partial`.

**Where the result goes**: A **single file**, `_meta/KM-DESIGN.md` in your vault. If one already exists, the earlier one is kept in the vault's hidden `.km-kept` folder.

**Common mistake**: Expecting this command to move notes or folders. It doesn't — to apply the design's §G, run `/km:reform plan` (next section).

---

## `/km:reform` — Bulk Changes (Plan First, Apply Separately)

**When to use it**: When hundreds of notes need their folders, frontmatter (the metadata block at the top of a note), or links changed at once.

**How to type it**
```text
/km:reform plan
/km:reform apply _meta/REFORM-PLAN-<timestamp>.md
/km:reform check
/km:reform find <the note you missed>
```

Commit your vault before you type `apply`. It does not start while anything is uncommitted.

`plan` (also the default with no argument) writes **only a plan** and touches no notes. `move`, `frontmatter`, and `links` are shortcuts for a plan limited to that one kind of change. `apply` takes the plan file as its argument. If anything is uncommitted (new notes included) it tells you what is left; otherwise it saves a git tag (`km-reform-pre-<timestamp>`) and begins. It leaves alone the notes git ignores (those listed in `.gitignore`). If a note with the same name is already in the target folder, it does not move the note and shows you the name. Links and canvas cards that pointed to a moved note are updated, and you get the names of the links and files (bases, bookmarks) it could not update. When it finishes, it counts whether every note from before is still there and tells you. `check` is the gate that verifies no links were broken.

**When a note does not show up in search**: type `/km:reform find <note name>`, or just say "my note does not show up in search". It first checks whether the note sits in a left-out folder or the index is out of date. If not, it tells you which words of your question the note lacks, then shows, word for word, what could be added: an alias (another name for the note), a line in an index note, or a link from a related note. Only what you pick is written. It then rebuilds the index, runs the same question again, and shows how the rank changed, including any other note the alias pushed down. Say no and nothing is touched. A copy is kept from before the edit, so you can ask to undo it.

**Where the result goes**: `_meta/REFORM-PLAN-<timestamp>.md` (the plan) and `_meta/REFORM-REPORT-<timestamp>.md` (what was applied). To roll back, ask Claude ("undo that reform"). It first shows which notes go back to where they were and which notes it leaves alone, and always asks whether to go ahead. Only notes the reform itself changed are rolled back, and only if they have not been touched since. Notes you edited afterwards, new notes, and everything else in the vault stay as they are; you get their names. KM never commits a reform or a rollback. It lists what changed, and you commit it yourself. Earlier commits stay. Don't run `git reset --hard` yourself: it also wipes what you wrote after the reform. Avoid editing notes while a reform is running, because a note that both you and the reform changed is left out of the rollback. KM cannot roll back a vault on an external exFAT disk, or in a Windows folder used from WSL (`/mnt/c`). There it says so before the reform starts and asks whether to go ahead.

**Common mistake**: Running `apply` on a vault that isn't a git repository, or with uncommitted notes — it stops. Run `git -C <vault> init` and commit your current notes first. Do not commit a `km-config.json` that holds your Notion token: list it in `.gitignore` (see «Keep files with tokens out of git» under `/km:setup`).

---

## `/km:bulk` — File a Whole Folder (Plan Table First, Filing After You Confirm)

**When to use it**: When a folder of source material (`.md`, `.txt`, `.pdf`) should become notes in one go. Each file is handed to its own subagent (a separate worker agent, `bulk-worker`) that writes one note — up to 4 at once.

**How to type it**
```text
/km:bulk ~/sources --plan
/km:bulk ~/sources
```

`--plan` shows **only a table** — which files would go in and which are skipped, with the reason — and writes nothing. Without `--plan` it shows the same table, asks once "file as listed · only some · stop" (the only question — the note style comes from your profile or the defaults and is shown as one line under the table), and then the workers turn the files into notes (one by one where the Agent tool is unavailable). Hidden files, links, empty files, files over 20 MB and other file types are skipped, each with its reason. Files whose name (or subfolder name) contains `$`, a backtick, a double quote, a backslash or a line break are skipped too — rename them and run the command again.

**Where the result goes**: Notes land in the save folder listed for each file in the plan table (a script picks it from words in the file name, first heading and opening text — the same material always lands in the same folder; the note file is named after the source file; sources already filed show as "already there" and are skipped), and each folder's index note (MOC) gets a link line. At the end you get an "added · skipped · failed" summary with a "handed to N workers · delegation check" line. If you have built the local body index, it is refreshed automatically after saving. Files in the source folder are only read. Run records such as worker receipts stay in a temp folder outside the vault.

**Common mistake**: Editing notes in another editor and leaving the index as it was. Run `/km:index rebuild` so search uses the new text (details: [local body index](body-fts-search.md)).

---

## `/km:tofugraph` — Run the GraphRAG Search Engine

**When to use it**: When you want to add semantic search and graph search to `/km:search`. GraphRAG is a search server that also follows the links between notes; this command installs, checks, and repairs it. Without it, `/km:search` still works through the local body index and the next engine in line.

**Runtime environment and memory**: Installing the search server requires Python 3.10+ and 5 GB of free disk space, and installation stops if the machine has less than 8 GB of memory. Because it uses significant memory while running, it is not recommended on 8 GB machines — use KM without the search server on those. A dedicated GPU is not required: without one it runs in regular memory (RAM), and on a Mac the integrated GPU shares that memory. With an NVIDIA GPU it may use graphics memory (VRAM); we have not measured how much. It uses about 3.4 GB of memory while running and up to about 4.8 GB with deep search, and it hardly goes down until you stop the server (default model, a vault of 1,000 notes, measured on a Mac). A larger vault can use more. After switching to bge-m3 in the settings, building the index for 1,000 notes used more than 11 GB (2.1 GB with the default model). While the server is running, it keeps models loaded in memory — if memory is tight on your machine, you can leave the server off and use only the local body index (`/km:index`). There is no command yet to stop a server started by the installer script; it stops when you restart the computer and does not come back until you run `/km:tofugraph serve`.

**How to type it**
```text
/km:tofugraph
/km:tofugraph build
/km:tofugraph record
/km:tofugraph serve
/km:tofugraph search <question>
/km:tofugraph status
/km:tofugraph heal
/km:tofugraph auto
```

With no argument it opens a five-step setup guide the first time, and runs `doctor` (diagnosis plus a fix for each problem) once setup is done — start here. `build` constructs the index (if the engine isn't installed, it shows the install command and asks before running it), `heal` is a one-time repair, and `auto` installs a daemon that watches and self-heals every hour. `auto` works only with the `.team-os` layout. It is not available yet when you set the server up with the installer script (if the server is off, run `/km:tofugraph serve`). `guard-set` resets the baseline only after you've deliberately removed notes.

**Where the result goes**: The search index and server state. Note files are never touched. Diagnosis is summarized in chat; any `[FAIL]` or `[WARN]` item comes with its fix line.

**If you have more than one vault**: the search server only shows results for the vault you ran `build` on last. When you search from another vault, its results are hidden and you get that vault's local results. To use the server there too, run `build` and `serve` again in that vault. The index holds one vault at a time, so when you build another vault, the previous vault's index is kept next to it with `.before` added to its name. When you build the previous vault again, it picks up from there. This uses extra disk space for each vault. You can delete the ones you don't need, but any relations you edited by hand in them are deleted too.

**If your index was built with 2.0.4 or earlier**: after updating, run `/km:tofugraph serve` once. It checks that the index belongs to this vault and writes that into the index. Until then the server's results stay hidden. To write it without restarting the server, use `/km:tofugraph record`.

**Common mistake**: Expecting it to fix low-disk or OS-update warnings too. Those are reported only — nothing is deleted automatically.

---

## `/km:km-update` — Update the Plugin

**When to use it**: When you want the latest version.

- If you installed from a marketplace (as in "Install and Update" above), run `claude plugin marketplace update tofukyung-plugins` and `claude plugin update km@tofukyung-plugins` in a terminal, in order, and restart Claude Code. Running `/km:km-update` prints the right two lines for you.
- `/km:km-update` also asks once whether to turn on auto-update. If you say yes, new versions are downloaded for you from the next time you start Claude Code. Other plugins from the same marketplace are updated too. The earlier `~/.claude/settings.json` is kept in `~/.claude/.km-kept` (on Windows, or on a disk that cannot swap two files, KM shows what to add instead of changing it); if you say no, no setting changes. To switch it by hand, open `/plugin` → Marketplaces tab → `tofukyung-plugins` (`knowledge-manager` if you installed it as `km@knowledge-manager`) → `Turn on auto-update` (or `Turn off auto-update`).
- If you use a clone of the repository, this command updates it without losing your vault-path settings (see [Updating a Cloned Repository](#updating-a-cloned-repository) under Developer Guide).

**Common mistake**: Running it on a cloned setup while plugin files you edited by hand are still uncommitted — it stops with "Uncommitted changes detected". Stash or commit first, then re-run. If what you want is to **change** the vault path, re-run `/km:setup` instead.

---

## How Notes Are Stored

With Obsidian, notes go into your vault; without it, into the local folder you chose in `/km:setup` (`km-notes/`), as Obsidian-compatible Markdown. The skeleton is the same either way.

```text
Your-Vault/
├── 000-START-HERE/     ← the three front-door documents from /km:setup
├── _meta/              ← USER-PROFILE · KM-DESIGN · REFORM-PLAN/REPORT
├── Mine/               ← things you wrote
└── Library/            ← everyone else's material (Zettelkasten · Papers · Clippings …)
```

**The hidden folder `.km-kept`**: when KM replaces a note, a document, or its settings file with new text, the earlier file is not deleted; it is kept here. If a window still had that file open and saves later, the text goes here too. The next `/km:reform` or `/km:tiro`, or the next settings change, tells you where. Search never shows it. KM does not empty the folder, so delete it yourself when you no longer need it. It also holds the record KM uses to undo a `/km:reform`; once you delete it, that reform can no longer be undone. Remove `.kept` from the end of a file name to get the original file back. On an external exFAT disk, on Windows, or for a vault in a Windows folder used from WSL (`/mnt/c`), two files cannot be swapped in one step, so KM leaves your existing notes alone and shows what to add or puts the new text in a separate file. Saving new notes works as usual. The settings file, the structure documents, and the design document are still replaced there, and the earlier file is kept. Their name is empty for a moment while that happens, so if the computer goes off right then it stays empty; KM then tells you where the earlier file is, and you move it back. We have not tested this on Windows or on `/mnt/c` in WSL ourselves.

---

## Korean Document Conversion — kordoc

km uses **[kordoc](https://github.com/chrisryugj/kordoc)** to turn Korean word-processor files (HWP, HWPX), PDFs, and PowerPoint (PPTX) files into Markdown (PDFs always, whatever the page count or file size), and also for Excel/Word files with complex tables when the default reader can't handle them well. The km repository does not copy or modify kordoc's code. Each conversion runs the latest version of the original package ([npm `kordoc`](https://www.npmjs.com/package/kordoc)) as-is (`npx -y kordoc@latest` — npx downloads it only when a newer version is out). The first use on a computer can take a few minutes because the download is large; for a PDF, km tells you in one line before it starts.

- kordoc also does the text recognition (OCR): image files get OCR automatically, and for a scanned PDF with no extractable text km runs it once more with `--ocr-mode on` (`--formula-ocr` for formulas). There is no separate OCR tool to install.
- Author: 딴짓하는 류주임 — Threads [@chris_gomdori](https://www.threads.com/@chris_gomdori) · GitHub [@chrisryugj](https://github.com/chrisryugj)
- Original repository: [github.com/chrisryugj/kordoc](https://github.com/chrisryugj/kordoc) · MIT License
- You can also use kordoc on its own, without km (CLI · MCP server · Claude Code plugin — see [its README](https://github.com/chrisryugj/kordoc#readme)).
- If a conversion looks wrong, try the same file directly with `npx -y kordoc@latest <file> -d <folder>`. If it looks the same there, please report it to [kordoc's issues](https://github.com/chrisryugj/kordoc/issues); if it only happens in km, use the [Feedback form](https://github.com/treylom/knowledge-manager/issues/new?template=kit-feedback.yml).

---

## Troubleshooting

- **Check tool connections**: `claude mcp list` should show the obsidian server. In Antigravity: Agent panel → ⋯ → MCP Servers → Refresh.
- **Search keeps falling back to text search**: Run `/km:tofugraph` for a diagnosis. The default GraphRAG server address is `http://127.0.0.1:8400`.
- **Related links**: [Claude Code](https://code.claude.com) · [Claude Code Plugins](https://claude.com/blog/claude-code-plugins) · [MCP Protocol](https://modelcontextprotocol.io) · [Obsidian](https://obsidian.md) · [Antigravity MCP setup guide](https://composio.dev/blog/howto-mcp-antigravity)

---

## Developer Guide

The sections below cover cloning and project-only installation, direct CLI usage, hooks, agent tool scope, and config keys.

### Cloned Repository and Project-Only Install

Instead of the plugin marketplace, you can clone the repository and install directly into a single project:

```bash
bash scripts/install-to-project.sh /your/project
```

In that case, drop the `km:` prefix from every command name (for example, `/knowledge-manager`).

### Running the Local Body Index (SQLite FTS5) CLI Directly

To let `/km:search` also find candidates by full note body and H2/H3 sections, build a local SQLite FTS5 index of your vault with Python's built-in `sqlite3`. By default the database lives in a local cache folder outside your vault, so it stays out of git (if you pass `--db`, choose a path outside your vault and repository). Inside Claude Code, you can build and refresh it with a single command: `/km:index rebuild` (check status with `/km:index status`, exclude a folder with `/km:index exclude add <folder>`). To look something up in this index alone, type `/km:index search <question>` or say "search the local index": it skips the server and past conversations and shows up to 10 matching notes right away. Only when building directly from a terminal, for a plugin install, run these two lines (these commands are for Bash; native Windows PowerShell has not been verified yet):

```bash
KM_FTS="$(find "$HOME/.claude/plugins/cache" -path '*/km/*/scripts/km_fts5_ws.py' 2>/dev/null | sed -E 's#^.*/km/([^/]+)/scripts/#\1 &#' | sort -V | tail -1 | sed 's/^[^ ]* //')"
if [ -f "$KM_FTS" ]; then python3 -I -B "$KM_FTS" build --vault "/path/to/your/vault"; else echo "km_fts5_ws.py not found — run claude plugin marketplace update tofukyung-plugins, then claude plugin update km@tofukyung-plugins (knowledge-manager in both if you installed km@knowledge-manager), to install 1.8.18+ and try again"; fi
```

- Cloned repo: use `scripts/km_fts5_ws.py`. Project install (`install-to-project.sh`): use `.claude/scripts/km_fts5_ws.py`.
- Once built, `/km:search` adds body and section candidates (`[fts]` lines). One-line excerpts (`[fts-snip]`, snippet body capped at 160 UTF-8 bytes) appear only when `KM_BODY_FTS_SNIPPET=on` is set in the shell environment before starting Claude Code. When GraphRAG is not active and the local index finds hits, the reply footer reports `검색: 로컬 본문 색인(FTS5) …`.
- Once built, the index is rebuilt in the background every time you save through KM. Notes you add or edit yourself in Obsidian or another editor go in when you run `/km:index rebuild` or the same `build` command. For screen demos, add `--format lines` to `build` and `status` for a few readable Korean lines instead of JSON, and use `build --exclude <vault-relative folder>` (repeatable) to keep folders out of the index.
- With no database, or with `export KM_BODY_FTS=off` set before starting Claude Code, search quietly falls back to the usual engines. Details (Korean): [docs/body-fts-search.md](body-fts-search.md).

### Auto-Routing Hook Architecture

- Word table: `scripts/km_route_words.json` (Korean · English)
- Detector: `scripts/km_route_detect.py` (Python standard library only · no network, no vault reads)
- Hook definition: `hooks/hooks.json` (macOS · Linux · Windows)
- Disable: `KM_AUTO_ROUTE=off`, or `"routing": {"auto": false}` in `km-config.json`

### Agent Tool Scope (`tools:`)

The `knowledge-manager` agent ships without a `tools:` line — it inherits the tools your session has. To narrow them, add a `tools:` line to the agent file in your own install. Updating the plugin replaces the agent file with the new version, so add the line again after each update.

### Config File Locations and Keys

- **Plugin config reference file**: `km-config.json` in your project (example: `km-config.example.json`)
- **MCP registrations**:
  - Claude Code CLI: `~/.claude.json` (user scope)
  - Claude Desktop: `%APPDATA%\Claude\claude_desktop_config.json`
  - Antigravity: `~/.gemini/antigravity/mcp_config.json`
- **Search server address**: `linking.semantic_adapter.endpoint` in `km-config.json` (default `http://127.0.0.1:8400`). If another program is using 8400, the search server starts on the next free port and KM writes the new address here. An address you wrote yourself is left as it is
- **A search server KM cannot check**: one on another computer, in Docker, under another account, one in WSL used from Claude Code on Windows, or any server while Claude Code runs in its sandbox. If that server did index this vault, write its address in `search.sameVaultServer` in this vault's `km-config.json`. Until you do, KM hides that server's results and shows only local ones. A server you start on this computer is checked automatically and needs no setting
- **Link weights and MOC gate**: `linking.scheme` (`"v2"` by default) and `linking.mocGate` (`"auto"` by default; `"confirm"` proposes one candidate and asks) in `km-config.json`

### Updating a Cloned Repository

When you run `/km:km-update` on a cloned setup, it runs `bash scripts/km-update.sh`, which ① unlocks the protected config files → ② restores the templates → ③ runs `git pull` → ④ re-applies your vault path → ⑤ locks the files again. The plugin folder itself is updated, and the vault path from `km-config.json` is re-applied to the skill files.
