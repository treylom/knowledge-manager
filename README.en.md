# Knowledge Manager

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/readme/hero-dark.webp">
    <img src="docs/assets/readme/hero-light.webp" alt="Articles, videos, and documents pass through an arch, become linked notes, and come back as an answer to a question" width="100%">
  </picture>
</p>

**A Claude Code plugin that turns links, PDFs, and HWP documents into linked Markdown notes—and finds them back with sources whenever you ask.**

[![Version](https://img.shields.io/github/v/release/treylom/knowledge-manager?label=version)](https://github.com/treylom/knowledge-manager/releases/latest)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Claude Code Plugin](https://img.shields.io/badge/Claude%20Code-Plugin-purple)](https://claude.com/blog/claude-code-plugins)
[![GitHub Stars](https://img.shields.io/github/stars/treylom/knowledge-manager?style=social)](https://github.com/treylom/knowledge-manager/stargazers)

- **Start right away with no server.** Your local index alone searches your notes.
- **Sources become answers, and answers become sources.** Collect, search, save to a project, and reuse in one continuous loop.
- **Your notes stay yours.** Plain Markdown files on your computer—even if you remove KM, every note stays intact.

[Install](#install-3-lines) · [Full cycle](#one-note-goes-full-circle) · [Benchmarks](#how-well-does-it-find-notes-benchmarks) · [한국어](README.md)

---

## Install (3 lines)

All you need is Claude Code and Python 3. Obsidian is not required.

```text
/plugin marketplace add treylom/knowledge-manager
/plugin install km@knowledge-manager
/km:setup
```

**Using 2.0.2 or earlier? Update first.** Version 2.0.3 fixes an issue where notes could disappear during vault cleanup ([Install and Update](docs/guide.en.md#install-and-update)).

`/km:setup` walks you through setting your vault (notes folder) path, connecting tools, and a short profile interview. To clone the repository without the plugin system, see the [Developer Guide](docs/guide.en.md#cloned-repository-and-project-only-install).

### Three things to try first

1. **Save one note**: `/km:knowledge-manager <link to an article you want to read>`
2. **Ask one question**: `/km:search <topic of the saved article>`
3. **Check the result**: Look for the source note path below the answer and the status line `검색: <search method>` at the bottom.

---

## One Note Goes Full Circle

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/readme/flow-overview-phone.en.webp">
    <img src="docs/assets/readme/flow-overview.en.webp" alt="One full loop of KM. Sources become notes in the vault, then Search, Synthesize, Search again, Save to project, Index &amp; tidy, Find &amp; reuse, and back to Search." width="100%">
  </picture>
</p>

KM doesn't stop after saving a file. Here is how one short club memo ("Gym under repair on Saturday. Meetup moved to Sunday.") moves through **Collect → Search → Synthesize → Search again → Save to project → Index & tidy → Find & reuse**, closing the loop as a source for your next question.

---

## Collect

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/readme/step-1-collect-phone.en.webp">
    <img src="docs/assets/readme/step-1-collect.en.webp" alt="Step 1, Collect. A link or file becomes a new note in the vault, and the local index is refreshed if it is already built." width="100%">
  </picture>
</p>

Save web links, YouTube videos, PDFs, Korean HWP/HWPX documents, and text files as Markdown notes with one `/km:knowledge-manager` command. In our walkthrough, saving the club memo creates a new note with date, tags, source, and related-note fields, linked via a wikilink to the existing "Regular Meetup Guide" note.

The released KM 2.0.4 supports saving web links and documents, and you can organize a folder of exported KakaoTalk TXT files with `/km:bulk <folder>`. Direct import from Slack or Discord and a dedicated command to convert past chats into notes are not included.

<details>
<summary><b>See the real save screen</b></summary>

<p align="center">
  <img src="docs/assets/readme/screen-save.webp" alt="The screen after a PDF was saved as one note, in Korean: what went into the note, and a table of files created or changed." width="820">
</p>

KM never moves or deletes your original file. It does not copy the original file into your vault either—it only writes the organized note and records the URL or filename in the frontmatter `source` field.

</details>

---

## Search (with Conversation Context)

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/readme/step-2-search-phone.en.webp">
    <img src="docs/assets/readme/step-2-search.en.webp" alt="Step 2, Search. Searches three places in order: past chats, the graph index, and the local index. Past chats are shown separately, and any with no reply is skipped." width="100%">
  </picture>
</p>

Out of the box, KM starts with your **local index** alone; you add **past chats** and the **search server** only when needed. KM searches in order: past chats → search server → local index. You do not need to install the search server, but unless you turn it off, KM first checks your machine's default address for a server and moves on if there is no reply. Your **local index** still runs on every search even when the search server is on, and past chats are shown separately, never merged into your notes.

To run without the server, add `"search": { "graphrag": false }` to `km-config.json` in the folder where you launch Claude Code ([how to turn it off and limits](docs/guide.en.md#kmsearch--search-your-vault)).
Version 2.0.4 only checks note paths and filenames to tell whether a server belongs to another vault, so notes with the same name can be misread. Do not connect a server that indexes a different vault.

| Method | What it searches | When to use | How to enable | Benefit |
|---|---|---|---|---|
| Tier 0 · Past chats | Conversations with Claude Code | When looking up why you decided something earlier | Optional · [memory-bank](docs/guide.en.md#past-conversations-too-optional--separate-plugin) plugin | Shown separately, never mixed into your notes |
| Tier 1 · Search server | Meaning, keywords, and link/tag relationships | When the local index often misses | Optional · `/km:tofugraph` | Improved answers in our tests on questions the local index missed (conditions in Benchmarks below) |
| **Tier 2 · Local index** | Folder indexes, body keywords, directly linked notes, recently edited notes | On every search | **Default** · build index in `/km:setup` | No server needed. Keyword lookup in the index took 0.47 ms (median · 23,839 notes · not total answer time) |
| Tier 3–4 · Fallback | Obsidian connection, exact text search | When earlier steps miss | Automatic (Obsidian connection if configured) | Checks once more even before you build an index |
| Add-on · Read and search again | New queries derived from the notes first found | When an answer spans several notes | Optional · deep/wide search + server, `KURE-Reranker-nano`, approval, > 50 notes indexed on the search server, and usable clues | Found more evidence split across multiple notes in our tests (conditions in Benchmarks below) |

Within the same chat window, you can ask follow-up questions like "Why did we move it to Sunday?" Automatic context carry-over across separate chat windows is not in 2.0.4 yet.

---

## Synthesize

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/readme/step-3-synthesize-phone.en.webp">
    <img src="docs/assets/readme/step-3-synthesize.en.webp" alt="Step 3, Synthesize. KM reads the notes it found and answers with sources. The answer is not a file yet." width="100%">
  </picture>
</p>

KM reads the matched notes directly and puts together one answer with citations. Reading both the club memo and the existing guide, it clearly distinguishes what isn't explicitly stated in the source—such as "It looks like it was moved because the gym is under repair on Saturday. However, the note does not explicitly say 'because of the repair.'"

<p align="center">
  <img src="docs/assets/readme/screen-search.webp" alt="A /km:search session in Korean. Below the answer, every Friday at 4 p.m. for 15 minutes, it lists what the source leaves unanswered, the source note paths, linked notes, and how the search was done." width="820">
</p>

This is a real session. It shows the answer, the source note paths, and what the source leaves unanswered.

<sub>Run on December 23, 2026 in a practice vault with KM 2.0.3 and Claude Opus 5.6, without the search server. Captured directly from the terminal text and colors, cropped to the relevant part. Answer formatting varies with your vault and question.</sub>

---

## Search Again

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/readme/step-4-research-phone.en.webp">
    <img src="docs/assets/readme/step-4-research.en.webp" alt="Step 4, Search again. If results are thin, KM rephrases the query and searches again." width="100%">
  </picture>
</p>

If the first search comes up short, KM rephrases the query and searches again—or pulls clues from the notes it already found to run a follow-up query. For details missing from your notes (like Sunday's time and venue), KM says they aren't there instead of guessing; once you add the missing source (for example, an exported KakaoTalk file) and ask again, it answers from the new note.

When Read and search again is enabled, KM sends the beginning of matched notes to Claude to generate follow-up search queries.

<details>
<summary><b>How to enable Read and search again</b></summary>

Deep search (`/km:search-d`) reads up to 8 notes even without a server. Read and search again runs only in deep search or wide search (`/km:search-w`), when **all** of the following hold—the search server is on, the reranker is `KURE-Reranker-nano`, follow-up query generation is approved, there are more than 50 notes indexed on the search server, and the initial notes provide usable clues ([How to set this up](docs/benchmarks.en.md#using-the-same-models-as-the-tests)). It does not run in quick search (`/km:search-q`).

</details>

---

## How Well Does It Find Notes? (Benchmarks)

We measured before making claims. All numbers below come from test configurations, and each test uses different vaults and questions.

### Our Tests 1 & 2 — Stronger on Hard Questions

<p align="center">
  <img src="docs/assets/readme/chart-deep-search.en.webp" alt="Bar chart comparing a single search with reading and searching again. Questions with all evidence in the top 5: 26.9 percent and 94.0 percent, up 67.1 points. Exact-match answers: 27.2 percent and 71.6 percent, up 44.4 points. The gap reflects both searching again and reranking" width="400" align="top">
  <img src="docs/assets/readme/chart-hard-questions.en.webp" alt="Bar chart of answer scores with the PC index only and with the search server added, on 116 graded of 120 questions from a real vault. Hard, 62 questions: 4.70 to 38.31, up 33.61. Medium, 39 questions: 35.36 to 53.85, up 18.49. Easy, 15 questions: 76.67 to 73.33, down 3.34. Hard means the PC index found no evidence at all" width="400" align="top">
</p>

With a single search, 26.9% of questions found all required evidence. Reading, searching again, and reranking raised that to 94.0%.

On questions where the local index found zero evidence, adding the search server raised answer scores from 4.70 to 38.31.

The search-again test generated 2 new queries per round whereas KM defaults to 1, so your own vault will not necessarily see the same jump. On easy questions that were already found well, scores dipped slightly from 76.67 to 73.33. That is why we recommend starting with the local index and turning on the search server only when it frequently misses.

### Our Test 3 — Similar Scores, Fewer Calls

<p align="center">
  <img src="docs/assets/readme/chart-less-work.en.webp" alt="Bar chart comparing Claude Code’s built-in tools with the KM test setup on the same 96 questions. Tool calls 1,115 and 718, 36 percent fewer. Answer score 88.71 and 88.26. Cumulative input tokens 51.64 million and 38.77 million, 25 percent fewer. Answer scores are averages over 93 questions, 88.71 and 88.26, with no statistically detectable difference." width="540">
</p>

The KM test setup made 36% fewer tool calls than Claude Code's built-in tools, and we found no statistically detectable difference in answer scores. Scores are the average of 93 questions (92 matched pairs), and tool calls and tokens are the total across 96 questions.

This test setup is not included in the released KM download, and wrong details mixed into answers were not penalized. In the same test, blocking built-in tools and using the earlier KM alone scored 4.21 points lower—so use KM alongside Claude Code's built-in tools.

### Reference — Side by Side with Published Scores

<p align="center">
  <img src="docs/assets/readme/chart-external-2wiki.en.webp" alt="Share of evidence in the top 5 on 1,000 2WikiMultiHopQA questions. Several searches: KM with search again and reranking 97.85 percent (our test), IRCoT + HippoRAG 93.9 (paper). One search: HippoRAG 2 90.4, NV-Embed-v2 76.5, KM single search 71.7 (our test), RAPTOR 66.2. Models and the number of searches differ, so read it as a reference, not a ranking. The single-search label for HippoRAG 2, NV-Embed-v2, and RAPTOR follows the default settings of the public evaluation code. 41 of the 1,000 questions overlap with the set used to choose KM settings." width="400" align="top">
  <img src="docs/assets/readme/chart-external-miracl.en.webp" alt="nDCG@10 on 213 Korean MIRACL questions. KM test setup 0.762 (our test), KURE-v3 0.749 (published by its maker, number of questions not confirmed), BGE-M3 with three methods combined 0.721, BGE-M3 0.699, mE5-large 0.665 (papers). Only KM reranks. BGE-M3 was trained on data that includes MIRACL, which may help it here. For KURE-v3, the question count and passage scope could not be confirmed as the same." width="400" align="top">
</p>

A public benchmark requiring multi-document hops. With search again and reranking, 97.85% of needed evidence landed in the top 5; with a single search, it was 71.7%, below several other systems.

On 213 Korean passage retrieval questions, KM scored 0.762. Only the KM test setup applied reranking.

This is not a leaderboard. Other rows are values published by each paper or author, using different models and search counts. The 94.0% figure above measures the share of questions finding *all* evidence, so do not compare it directly to 97.85%. The classification of HippoRAG 2, NV-Embed-v2, and RAPTOR as single-search results is based on the default settings in their public evaluation code; it is not stated in the paper text. For KURE-v3, we could not confirm whether the question count and passage scope match our test. Of the 1,000 2WikiMultiHopQA questions, 41 overlap with the set used to choose KM settings.

Full test conditions and sources are in [Benchmark details](docs/benchmarks.en.md#6-side-by-side-with-published-scores).

<details>
<summary><b>See more measurements (long conversation memory · local index speed)</b></summary>

| Test | Result |
|---|---|
| Long conversation memory public benchmark (LongMemEval-S · 500 questions) | Cut prompt input from ~115,000 tokens to ~10,000 tokens at 93.6% accuracy (96.4–97.0% with full context) |
| Local index (23,839 notes · Mac) | ~4 min 28 sec to build, 0.47 ms median keyword lookup, 443 MB file size |

<sub>Each test used different vaults, questions, and grading, so do not compare numbers across tests. KM's default models and settings differ from the test configs, so your results may vary. How to match the test models, along with all conditions and limits, is documented in [Benchmark details](docs/benchmarks.en.md).</sub>

</details>

---

## Save to Project

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/readme/step-5-project-save-phone.en.webp">
    <img src="docs/assets/readme/step-5-project-save.en.webp" alt="Step 5, Save to project. If asked, KM re-reads the notes and writes a new synthesis note in the project folder." width="100%">
  </picture>
</p>

Ask something like "Synthesize the meetup notes in my vault and save them as a single note in the project folder," and KM gathers the scattered notes into one new note—such as "Next Meetup Prep"—with wikilinks back to every source note.

A dedicated one-click command to save an on-screen answer directly is not in 2.0.4 yet.

---

## Index & Tidy

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/readme/step-6-index-organize-phone.en.webp">
    <img src="docs/assets/readme/step-6-index-organize.en.webp" alt="Step 6, Index &amp; tidy. If asked, KM builds the local and graph indexes. For folders and links, it makes a plan first and tidies by that plan when asked again." width="100%">
  </picture>
</p>

When you save a new note through KM, only an already-built local index refreshes automatically, and a line is added to the folder index note (MOC). You build the graph index separately with `/km:tofugraph build`, and for full-vault restructuring `/km:reform plan` only generates a plan first; after you review it, run `/km:reform apply <plan>` separately to apply changes (which saves a git tag at apply time).

Rolling back also removes anything you wrote after the cleanup started. Excluded folders are not a privacy lock—if you ask Claude to open a file there directly, it still can.

---

## Find & Reuse

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/readme/step-7-reuse-phone.en.webp">
    <img src="docs/assets/readme/step-7-reuse.en.webp" alt="Step 7, Find &amp; reuse. The note saved in step 5 can be a source for the next question, and the loop returns to step 2." width="100%">
  </picture>
</p>

When you open a new chat and ask your next question, the meetup prep note saved in your project folder can be found as a source note (if not yet indexed, it can still show up as a recently edited note). Material that began as a single memo becomes a new note, a project prep note, and evidence for the next task—closing the loop.

---

## Commands at a Glance

You don't need to memorize commands. Mention "vault" or "my notes" in plain language (for example, "Save this article to my vault"), and KM suggests the right `/km:` command to Claude. Commands that create or edit many notes at once—`/km:bulk` and `/km:reform`—always show a plan and wait for your confirmation first.

### Everyday commands

| Command | What it does | Example |
|---|---|---|
| `/km:search` | Searches your vault and returns an answer with sources | `/km:search What is MCP?` |
| `/km:search-q` · `-d` · `-w` | Pins search mode to quick (3), deep (8), or wide (20) notes | `/km:search-d compare prompting techniques` |
| `/km:knowledge-manager` | Turns links, PDFs, videos, and HWP files into notes | `/km:knowledge-manager <link>` |

<details>
<summary><b>Occasional & maintenance commands</b></summary>

#### Occasional

| Command | What it does | Example |
|---|---|---|
| `/km:bulk` | Imports a whole folder of files (`.md`, `.txt`, `.pdf`) into notes at once | `/km:bulk ~/docs --plan` |
| `/km:interview` | 15-minute guided chat on how to structure your vault → 1 design doc | `/km:interview` |
| `/km:reform` | Reorganizes folders, frontmatter, and links in bulk (plan first) | `/km:reform plan` |
| `/km:tiro` | Imports summaries and transcripts from Tiro AI meeting notes ([guide](docs/tiro-import.md)) | `/km:tiro setup` |

#### Maintenance

| Command | What it does | Example |
|---|---|---|
| `/km:setup` | One-time setup for vault path, tools, and profile | `/km:setup` |
| `/km:index` | Manages the serverless local body index (SQLite) and excluded folders | `/km:index status` |
| `/km:tofugraph` | Installs, checks, and repairs the optional search server (GraphRAG) | `/km:tofugraph` |
| `/km:km-update` | Shows the command to upgrade and preserves cloned-repo settings | `/km:km-update` |

</details>

---

## Frequently Asked Questions

- **Claude Code can search files on its own—why use KM?**  
  KM adds tags and links when you save, and narrows candidates via folder indexes and search indexes when you ask. We don't claim higher answer scores: scores were similar in our tests, and we have not yet benchmarked the released download on its own.
- **Do my notes leave my computer?**  
  Your notes and index files stay on your computer. However, the contents of notes that Claude reads in order to answer are sent to Claude. Unless search-server lookup is turned off, KM sends your query text to the search server when it uses one. The address comes from your settings, then the `GRAPHRAG_API_URL` environment variable, then the default address on your own computer. If the address in use belongs to another computer, your query text goes to that computer. When search-server lookup is turned off, KM's search flow does not send requests to the server.
- **Do I need Obsidian?**  
  No. Pick any plain folder during setup.
- **How long does an answer take?**  
  It depends on your vault and question. The real session above took 1 min 2 sec, most of which was Claude reading the notes and writing the answer.

---

## Before You Start (Safety & Limits)

Keep these eight points in mind to use KM safely:

- **Using 2.0.2 or earlier? Update first**: Version 2.0.3 fixes an issue where notes could disappear during vault cleanup. See [Install and Update](docs/guide.en.md#install-and-update) (if you cloned the repository, see [Updating a Cloned Repository](docs/guide.en.md#updating-a-cloned-repository)).
- **Commit before reorganizing your vault**: `/km:reform apply` and major vault restructuring only run in a git-tracked vault with a clean working tree. Asking Claude informally to move a few notes skips this check, so commit first—and avoid editing notes while a reform is running, since rolling back removes those edits too.
- **Excluded folders are not a privacy lock**: Folders excluded via `/km:index exclude` are skipped by KM search, save, indexing, and vault maps, but Claude can still open them if you ask directly. Link checks, syntax checks, and `/km:reform` also inspect excluded folders, so note titles may appear there.
- **Never commit files containing tokens**: Keep `km-config.json` (when it holds a Notion token), its backups, and `.mcp.json` in `.gitignore` and out of git. See [Managing Files with Tokens](docs/guide.en.md#managing-files-with-tokens) for step-by-step instructions.
- **Past-chat search (`memory-bank`) reads and copies all conversations on this computer**: It is an optional plugin that reads every Claude Code conversation on your computer to build a separate index copy. Keep this in mind before installing it.
- **The search server is optional**: Without `/km:tofugraph`, you can start right away with the local body index (SQLite FTS5) and fallback search. It runs without a dedicated GPU, but installing it requires Python 3.10+ and 5 GB of free disk space, and installation stops on machines with less than 8 GB of memory. While running, it uses roughly 3.4–4.8 GB of memory and hardly drops until you stop the server, so it is not recommended on machines with 8 GB RAM or less (details in [Run the GraphRAG Search Engine](docs/guide.en.md#kmtofugraph--run-the-graphrag-search-engine)).
- **Creating or editing Word, Excel, or PowerPoint files requires an extra plugin**: KM reads these documents to save them as notes. To create or edit them, install Anthropic's `document-skills` plugin by running `/plugin marketplace add anthropics/skills` and `/plugin install document-skills@anthropic-agent-skills` in Claude Code.
- **Supported environments**: macOS · Linux · Windows (WSL recommended—some Bash scripts have not yet been verified in native Windows PowerShell).

---

## Read More

- **[Detailed Guide · Developer Guide](docs/guide.en.md)** — command options, local body index, `memory-bank` integration, `kordoc`, troubleshooting, and developer setup
- **[Changelog](CHANGELOG.md)** — release history and 2.0.3 update notes
- **[Benchmark Details](docs/benchmarks.en.md)** — test conditions, tables, limits, and how to use the same models
- **[Local Body Index Guide](docs/body-fts-search.md)** — SQLite FTS5 indexing options (Korean)
- **[Tiro Meeting Records Import](docs/tiro-import.md)** — `/km:tiro` setup and scheduled import (Korean)

---

## Acknowledgements

Thank you to everyone who shared ideas, tools, and feedback.

- **Jeongseok Kang, CEO ([schift.io](https://schift.io))**: Operator of schift.io, the search service used by Agent Korea Wiki (akwiki). Through talks and conversations, he shared deep insights on separating retrieval from generation, distinguishing raw sources from processed data, leaving room in classification, embedding boundaries, and model output probabilities. (We also recommend checking out [schift.io](https://schift.io).)
- **딴짓하는 류주임 ([@chrisryugj](https://github.com/chrisryugj) · [kordoc](https://github.com/chrisryugj/kordoc), MIT)**: Author of kordoc, the open-source converter that turns Korean workplace documents (HWP, HWPX, PDF) into Markdown.
- **Gongnyang ([@gongnyang](https://github.com/gongnyang) · [awesome-ai-infographics](https://github.com/gongnyang/awesome-ai-infographics), MIT)**: Shared a collection of open-source visualization pieces for courses and docs. The five charts in this README were built by populating those pieces with KM's data.
- **Public writings and community discussions that inspired parts of this work**:
  - **AlexAI** ([opencrab.sh](https://opencrab.sh)) — perspectives on evidence adoption criteria, exploration depth, and causal rigor from public discussions
  - **Hue** (Developer) — input on separating module responsibilities and design principles
  - **Donggyu Lee** (Agent Korea) — community stewardship and hosting open discussions
  - **@bear_dba** (Threads) — reference to frontmatter, lifecycle, and the 0.50 default link score in a 10-part public series on a local LLM wiki (the 0.5 weight in KM 2.0's alias auxiliary index was designed independently rather than copied from that value)

> The above credits express thanks for a referenced service (schift.io), an open-source converter (kordoc), a visualization collection (awesome-ai-infographics), and public writings and community discussions; this is not a co-design of KM.

---

## Feedback · Contributing · License

- **Feedback**: If something didn't work or you have a suggestion, open an issue using the **[Feedback form](https://github.com/treylom/knowledge-manager/issues/new?template=kit-feedback.yml)** (GitHub account required; no email or real name). Accepted feedback is referenced by issue number in pull requests, commits, and CHANGELOG ([CONTRIBUTING.md](CONTRIBUTING.md)).
- **Contributing**: Fork → branch → commit → Pull Request.
- **License**: MIT License — use, modify, and redistribute freely. The sources and licenses of third-party texts and the visualization collection used in the diagrams are listed in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
