# Knowledge Manager

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/readme/hero-dark.webp">
    <img src="docs/assets/readme/hero-light.webp" alt="Articles, videos, and documents pass through an arch, become linked notes, and come back as an answer to a question" width="100%">
  </picture>
</p>

**A Claude Code plugin that organizes articles, videos, and PDFs into Obsidian notes and retrieves them with sources whenever you need them.**

[![Version](https://img.shields.io/github/v/release/treylom/knowledge-manager?label=version)](https://github.com/treylom/knowledge-manager/releases/latest)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Claude Code Plugin](https://img.shields.io/badge/Claude%20Code-Plugin-purple)](https://claude.com/blog/claude-code-plugins)
[![GitHub Stars](https://img.shields.io/github/stars/treylom/knowledge-manager?style=social)](https://github.com/treylom/knowledge-manager/stargazers)

[한국어](README.md) | **English**

**New here?** [30-second overview](#understand-in-30-seconds) → [Install in 3 lines](#install-3-lines) → [Three things to try first](#three-things-to-try-first)  
**Developer?** [Developer guide](docs/guide.en.md#developer-guide) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md)

---

## Understand in 30 Seconds

When links and documents just pile up in folders, they are hard to find again when you actually need them. Knowledge Manager (KM) ties note-taking and retrieval into one flow.

| Before KM | After KM |
|---|---|
| Links, PDFs, and videos scattered across folders | Hand it a link and get a note with a summary, tags, and links to related notes |
| Stuck searching when you forget a file name | Ask a question without knowing the note title and get an answer with source note paths |
| Bulk folder cleanup risks breaking links | Review a plan first, apply it after confirmation, and roll back via a git tag if needed (anything you wrote or edited after the reform started goes away too) |

**This is a real session.** The sample vault holds a note made from a practice PDF, a guide to running a team wiki. The question is "When do we check the team wiki for broken links, and for how long?" The answer, "every Friday at 4 p.m., for 15 minutes," comes with the path of the note it came from and what the source leaves unanswered. The screen is in Korean because KM was used in Korean here. KM answers in the language you use, though the status lines printed by its scripts stay in Korean.

<p align="center">
  <img src="docs/assets/readme/screen-search.webp" alt="A /km:search session in Korean. Below the answer, every Friday at 4 p.m. for 15 minutes, it lists what the source leaves unanswered, the source note paths, linked notes, and how the search was done." width="820">
</p>

<details>
<summary><b>See the screen from when this note was saved</b></summary>

This is the result of running `/km:knowledge-manager` on the PDF. KM created a new note, added links from related notes, updated the vault's index notes, and then listed what it changed. The original PDF was left untouched.

<p align="center">
  <img src="docs/assets/readme/screen-save.webp" alt="The screen after a PDF was saved as one note, in Korean: what went into the note, and a table of files created or changed." width="820">
</p>

</details>

<sub>KM 2.0.3 · Claude Opus 5.6 · run on a sample vault without the search server on December 23, 2026. The terminal's text and colors were turned into an image as they were, and only part of it is shown. Answers vary with your vault and question.</sub>

---

## Install (3 Lines)

Run these three lines inside Claude Code, in order.

```text
/plugin marketplace add treylom/knowledge-manager
/plugin install km@knowledge-manager
/km:setup
```

`/km:setup` walks you through your vault path (the folder where Obsidian keeps your notes), tool connections, and a short profile interview.
- **Don't know your vault path?** Open Obsidian → ⚙️ (Settings, bottom left) → "Files and links" → copy the "Vault path" shown at the top. On Windows, use forward slashes (`/`) instead of backslashes (`\`): `C:/Users/...`.
- To update later, see [Install and Update](docs/guide.en.md#install-and-update). To clone the repository without the plugin system, see the [developer guide](docs/guide.en.md#cloned-repository-and-project-only-install).

### Three Things to Try First

Once setup finishes, try these three steps right away.

1. **Save one note**: `/km:knowledge-manager <link to an article you want to read>`
2. **Ask one question**: `/km:search <topic of the note you saved>`
3. **Check the result**: Look at the source note paths attached below the answer and the last line `검색: <search method>`.

---

## What It Does

<table>
  <tr>
    <td width="50%">
      <img src="docs/assets/readme/icon-note.webp" alt="" width="96"><br>
      <strong>1. Turn Material into Notes</strong><br>
      Summarizes web articles, YouTube, Threads, PDFs, and Office files, then saves them with tags and links to related notes.<br>
      <code>/km:knowledge-manager https://example.com/article</code>
    </td>
    <td width="50%">
      <img src="docs/assets/readme/icon-search.webp" alt="" width="96"><br>
      <strong>2. Search with Sources</strong><br>
      Picks quick, deep, or wide search from the shape of your question and returns an answer alongside source note paths.<br>
      <code>/km:search compare prompt engineering techniques</code>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/assets/readme/icon-folder.webp" alt="" width="96"><br>
      <strong>3. File a Whole Folder</strong><br>
      Shows a plan table for <code>.md</code>, <code>.txt</code>, and <code>.pdf</code> files sitting in a folder, then files them as notes in one go.<br>
      <code>/km:bulk ~/sources --plan</code>
    </td>
    <td width="50%">
      <img src="docs/assets/readme/icon-document.webp" alt="" width="96"><br>
      <strong>4. Korean (HWP) and PDF</strong><br>
      Converts HWP/HWPX files, PDFs, and complex tables into Markdown through <code>kordoc</code> (including OCR for scans).<br>
      <code>/km:knowledge-manager /path/to/document.hwp</code>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/assets/readme/icon-rollback.webp" alt="" width="96"><br>
      <strong>5. Vault Cleanup with Rollback</strong><br>
      Reviews folder moves, frontmatter updates, and link fixes in a plan first, and tags git before applying so you can roll back.<br>
      <code>/km:reform plan</code>
    </td>
    <td width="50%">
      <img src="docs/assets/readme/icon-conversation.webp" alt="" width="96"><br>
      <strong>6. Search Past Conversations (Optional)</strong><br>
      If you also install the separate <code>memory-bank</code> plugin, search covers both your notes and past Claude Code conversations. It reads and copies every conversation on this computer, so please read <a href="docs/guide.en.md#past-conversations-too-optional--separate-plugin">what to know before installing</a> first.<br>
      <code>/km:search What folder rule did we decide last time?</code>
    </td>
  </tr>
</table>

---

## How It Works

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/assets/readme/scene-flow-still.en.webp">
    <img src="docs/assets/readme/scene-flow.en.svg" alt="Five layers from a source to an answer. Web pages, YouTube, Threads, PDF, HWP, Office files, or a whole folder go in. KM summarizes and tags them, checks for duplicates, conflicts, and gaps, and links related notes. The new note stays in your Obsidian vault as a plain Markdown file. KM finds it again through the PC index, note links, and the optional search server, and returns an answer with its source notes" width="100%">
  </picture>
</p>

Every note stays on your computer as a Markdown file. If you remove KM, your notes stay as they are.

---

## How search works

As a vault grows, a file name or a single keyword is no longer enough to find the note you want. KM does not rely on one search. It looks in several tiers, then reads the original notes before it answers.

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/assets/readme/scene-tiers-still.en.webp">
    <img src="docs/assets/readme/scene-tiers.en.svg" alt="One question, Can I still get a refund, splits into three tiers. Tier 0, past chats with Claude Code (optional), is shown separately. Tier 1, the search server (optional), compares by meaning and also matches keywords. Tier 2, the PC index (default), looks at map notes, words, links, and recent notes. Notes from tiers 1 and 2 are gathered, the originals are read, and an answer with sources comes out" width="100%">
  </picture>
</p>

| Tier | Where it looks | What you need |
|---|---|---|
| **Tier 0 · Past conversations** | Finds past chats with Claude Code and shows them separately from your notes | Optional · [memory-bank](docs/guide.en.md#past-conversations-too-optional--separate-plugin) |
| **Tier 1 · Search server** | Compares the title, tags, and opening of each note by meaning, and also matches keywords. Relations from links and tags play a supporting role | Optional · `/km:tofugraph` |
| **Tier 2 · Index on your PC** | Looks at map notes, body text, notes directly linked to what it found, and recently edited notes | **Default** · Build the index in `/km:setup` |
| **Tiers 3 and 4 · Last resort** | Falls back to the Obsidian connection (MCP) and plain text search when the earlier tiers find nothing | Automatic (the Obsidian connection only if you set it up) |

### Default · Index on your PC (Tier 2): Four ways to find a note, with no server

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/assets/readme/scene-four-still.en.webp">
    <img src="docs/assets/readme/scene-four.en.svg" alt="Four ways the PC index finds notes: start from the topic in map notes, match words in the body text, follow links one step to linked notes, and check notes just edited, even before they are indexed" width="100%">
  </picture>
</p>

KM does not stop at a keyword match. It checks the map notes for the topic, searches the body text, then follows the links in the notes it found one step further. It also checks notes you just edited that are not in the index yet.

### Optional · Search server (Tier 1): Finds the meaning, even when the words differ

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/assets/readme/scene-meaning-still.en.webp">
    <img src="docs/assets/readme/scene-meaning.en.svg" alt="A sky where notes sit closer when their meanings are closer. The question Can I still get a refund lands next to the note Payment cancellation deadline, although they share no words. Workshop notes and Team wiki guide are far away" width="100%">
  </picture>
</p>

With the search server on, a question about a «refund» can bring up a note that says «payment cancellation». In deep search, KM merges the server's ranking with the one from your PC. In quick search, it adds the notes the server found after the results from your PC. Either way, one can fill in what the other missed.

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/assets/readme/scene-merge-still.en.webp">
    <img src="docs/assets/readme/scene-merge.en.svg" alt="An example of merging two rankings in deep search with the search server on. Five notes from the PC index and five from the search server, two of them shared, form one merged ranking of eight notes. KM reads up to 8 notes" width="100%">
  </picture>
</p>

This order is an example with only the search server on. Once "Read, then search again" below is set up, the server's top 5 notes come first.

### Read, then search again: An extra step for deep search

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/assets/readme/scene-again-still.en.webp">
    <img src="docs/assets/readme/scene-again.en.svg" alt="An example with the question, Which team is the person who suggested the workshop venue on? Search 1 reads the workshop notes and finds the clue Minji. Search 2 looks for Minji's team and answers Design team. It runs in deep or wide search once set up" width="100%">
  </picture>
</p>

When the answer is split across two notes, one search does not get you there. In that case KM reads the notes it found first, writes a new query from the clue inside, and searches again.

Deep search (`/km:search-d`) reads up to 8 notes even without a server. Turn on the search server, set the reranking model to `KURE-Reranker-nano`, and agree to let Claude write new queries, and it also reads and searches again ([how to set it up](docs/benchmarks.en.md#using-the-same-models-as-the-tests)). To write the new queries, KM sends the opening part of the notes to Claude. It also runs in wide search (`/km:search-w`) under the same conditions. This step is skipped in vaults of 50 notes or fewer.

---

## We measured it (benchmarks)

We tested KM before saying it works. Here are the big gains, side by side with the places where we could not tell a difference.

### A similar score with fewer tool calls

<p align="center">
  <img src="docs/assets/readme/chart-less-work.en.webp" alt="Bar chart comparing Claude Code built-in tools with the KM test setup. Answer score 88.71 and 88.26, tool calls 1,115 and 718, cumulative input tokens 51.64 million and 38.77 million." width="100%">
</p>

We asked 96 questions about a real vault of 23,839 notes. The answer score was close to that of Claude Code's built-in tools alone (statistically, we cannot tell them apart), with 36% fewer tool calls and 25% fewer cumulative input tokens. The answer score is the share of required facts the answer got right. Wrong statements in an answer were not deducted. Cumulative input includes the earlier conversation that is sent again each time the AI calls a tool. Counting only newly added text, the two were about the same. The KM side was a test setup: a keyword index plus a retrieval model and a ranking model, used together with the built-in tools. It is not included in the KM you download.

### A big gain on questions that span several documents

<p align="center">
  <img src="docs/assets/readme/chart-deep-search.en.webp" alt="Bar chart comparing a single search with searching again plus reranking. Questions with all evidence in the top 5: 26.9 percent and 94.0 percent. Exact-match answers: 27.2 percent and 71.6 percent." width="100%">
</p>

This is a public test (2WikiMultiHopQA) with 250 questions over 5.99 million Wikipedia passages. A single search put all the needed evidence in the top 5 for 26.9% of the questions. Reading, searching again, and reranking at each step raised that to 94.0%, using test settings.

### The harder the question, the more the server helped

<p align="center">
  <img src="docs/assets/readme/chart-hard-questions.en.webp" alt="Bar chart of answer scores with the PC index only and with the search server added. Easy 76.67 and 73.33, medium 35.36 and 53.85, hard 4.70 and 38.31." width="100%">
</p>

We split a separate set of 120 real-vault questions into easy, medium, and hard by how much evidence the PC index found. On hard questions, where the PC index had found no evidence at all, adding the search server raised the score from 4.70 to 38.31. Easy questions, which it already handled well, slipped a little from 76.67 to 73.33. So start light with the index on your PC, and turn on the search server if the notes you want often fail to show up.

### Side by side with published scores from other systems

<p align="center">
  <img src="docs/assets/readme/chart-external-2wiki.en.webp" alt="Share of evidence in the top 5 on 1,000 2WikiMultiHopQA questions. KM with search again and reranking 97.85 percent, IRCoT with HippoRAG 93.9, HippoRAG 2 90.4, NV-Embed-v2 76.5, KM one search 71.7, RAPTOR 66.2" width="100%">
</p>

On **questions that span several documents** (2WikiMultiHopQA, 1,000 questions, 6,119 passages), 97.85% of the needed evidence landed in the top 5 when KM read, searched again, and reranked at each step. With a single search and no reranking it was 71.7%, lower than several other systems. The 94.0% above is the share of questions with every piece of evidence found. The 97.85% here is the average share of evidence found per question, over far fewer passages, so do not compare the two.

<p align="center">
  <img src="docs/assets/readme/chart-external-miracl.en.webp" alt="nDCG@10 on 213 Korean MIRACL questions. KM test setup 0.762, KURE-v3 0.749, BGE-M3 with three methods combined 0.721, BGE-M3 0.699, mE5-large 0.665" width="100%">
</p>

On **finding Korean passages** (MIRACL Korean, 213 questions), KM's test setup with reranking scored 0.762 (nDCG@10, where values near 1 mean the right passages come first). The others are published scores of models without reranking. KURE-v3's score comes from its maker, and we could not confirm that its test conditions match.

<sub>Outside scores are the values published in each paper or by each maker, with models and numbers of searches that differ from KM's. Read them as a rough position, not a ranking. Sources and differences are in [benchmark details](docs/benchmarks.en.md#6-side-by-side-with-published-scores).</sub>

### Also measured

| Test | Result |
|---|---|
| Public test of long conversation memory (LongMemEval-S, 500 questions) | 93.6% accuracy while cutting the text given to the AI from about 115,000 tokens to about 10,000 (96.4% to 97.0% when given everything) |
| Index on your PC (23,839 notes, Mac) | About 4 min 28 s to build, 0.47 ms median keyword lookup, 443 MB file |

<sub>Each test used different vaults, questions, and grading, so do not compare numbers across tests. KM's default models and settings differ from the ones used in the tests, so your results may differ. How to use the same models, along with all conditions and limits, is in [benchmark details](docs/benchmarks.en.md).</sub>

---

## What makes KM different

- **Starts without a server.** Search with the index on your PC, and add the search server only when you need it.
- **One method covers what another misses.** KM merges the rankings from keywords and meaning, and adds notes found through map notes and links as candidates.
- **Reads, then searches again.** It picks up a clue in the first note and follows it to the next (when «read, then search again» is set up).
- **Shows where the answer came from.** It reads the original notes and lists the source notes and how they were found.
- **Your notes stay yours.** They remain plain Markdown files on your computer, even if you remove KM.
- **Does not hide weak results.** Limits and results we could not tell apart are on the same page.

---

## Commands at a Glance

You do not need to memorize commands. Mention your vault or notes when you ask (for example, "save this article to my vault") and KM suggests one matching `/km:` command to Claude. `/km:bulk` and `/km:reform`, which create or change many notes at once, show you a plan and ask for confirmation first.

### Daily Use

| Command | What it does | Example |
|---|---|---|
| `/km:search` | Finds notes in your vault that answer a question, with sources | `/km:search What is MCP?` |
| `/km:search-q` · `-d` · `-w` | Fixes the mode to quick (3) · deep (8) · wide (20) evidence notes | `/km:search-d compare prompt techniques` |
| `/km:knowledge-manager` | Turns a link, PDF, video, or HWP file into a note and saves it | `/km:knowledge-manager <link>` |

### Occasional Use

| Command | What it does | Example |
|---|---|---|
| `/km:bulk` | Files a whole folder of source material (`.md`, `.txt`, `.pdf`) in one go | `/km:bulk ~/sources --plan` |
| `/km:interview` | 15-minute consultation on structuring your vault → one design document | `/km:interview` |
| `/km:reform` | Bulk changes to folders, frontmatter, and links (plan first) | `/km:reform plan` |
| `/km:tiro` | Imports summaries and transcripts from Tiro, an AI meeting-notes service ([guide](docs/tiro-import.md)) | `/km:tiro setup` |

### Management

| Command | What it does | Example |
|---|---|---|
| `/km:setup` | One-time setup: vault path, tools, and your profile | `/km:setup` |
| `/km:index` | Manages the server-free local body index (SQLite) and excluded folders | `/km:index status` |
| `/km:tofugraph` | Installs, checks, and repairs the optional search server (GraphRAG) | `/km:tofugraph` |
| `/km:km-update` | Prints the update command and preserves settings on cloned setups | `/km:km-update` |

---

## Good to Know (Safety and Limits)

Before getting started, keep these seven points in mind.

- **Using 2.0.2 or earlier? Update first**: 2.0.3 fixes issues where notes could disappear during vault reforms. See [Install and Update](docs/guide.en.md#install-and-update) (if you cloned the repository, see [Updating a Cloned Repository](docs/guide.en.md#updating-a-cloned-repository)).
- **Commit before bulk cleanup**: `/km:reform apply` and large vault reorganizations only run on a git-tracked vault with no uncommitted changes. Asking in chat to move a few notes does not go through this check, so commit first. Do not edit notes while a reform is running (rolling back discards changes made after it starts).
- **Excluded folders are not secret protection**: Folders left out with `/km:index exclude` stay out of KM's search, saving, indexing, and maps, but Claude can still open them if you ask directly. Link checks, the Markdown syntax check, and `/km:reform` also inspect excluded folders, so note names there can show up.
- **Keep files with tokens out of git**: Keep `km-config.json` (when it holds your Notion token), its backups, and `.mcp.json` in `.gitignore` and out of git. See [Managing Files with Tokens](docs/guide.en.md#managing-files-with-tokens) for step-by-step commands.
- **The search server is optional**: Without the search server (`/km:tofugraph`), KM works right away using the local body index (SQLite FTS5) and fallback engines. Installing the search server requires Python 3.10+ and 5 GB of free disk space, and installation stops if the machine has less than 8 GB of memory. Because it uses significant memory while running, it is not recommended on 8 GB machines — use KM without the search server on those. A dedicated GPU is not required: without one it runs in regular memory (RAM), and on a Mac the integrated GPU shares that memory. With an NVIDIA GPU it may use graphics memory (VRAM); we have not measured how much. It uses about 3.4 GB of memory while running and up to about 4.8 GB with deep search, and it hardly goes down until you stop the server (default model, a vault of 1,000 notes, measured on a Mac). A larger vault can use more, and a different model can use much more while building the index. For details, see [Run the GraphRAG Search Engine](docs/guide.en.md#kmtofugraph--run-the-graphrag-search-engine).
- **Creating or editing Word, Excel, and PowerPoint files takes one more plugin**: KM reads these documents and saves them as notes. To create or edit the files themselves, also install the document-skills plugin published by Anthropic: enter `/plugin marketplace add anthropics/skills` and then `/plugin install document-skills@anthropic-agent-skills` in the Claude Code chat, one line at a time.
- **Supported environments**: macOS · Linux · Windows (WSL recommended — some Bash scripts have not been verified on native Windows PowerShell yet).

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
- **Gongnyang ([@gongnyang](https://github.com/gongnyang) · [awesome-ai-infographics](https://github.com/gongnyang/awesome-ai-infographics), MIT)**: For sharing a collection of visualization pieces. The pictures "Find by meaning when words differ" and "Two rankings fill each other's gaps" in this README are newly drawn, with layouts based on that collection.
- **Public writings and community discussions that inspired parts of this work**:
  - **AlexAI** ([opencrab.sh](https://opencrab.sh)) — perspectives on evidence adoption criteria, exploration depth, and causal rigor from public discussions
  - **Hue** (Developer) — input on separating module responsibilities and design principles
  - **Donggyu Lee** (Agent Korea) — community stewardship and hosting open discussions
  - **@bear_dba** (Threads) — reference to frontmatter, lifecycle, and the 0.50 default link score in a 10-part public series on a local LLM wiki (the 0.5 weight in KM 2.0's alias auxiliary index was designed independently rather than copied from that value)

> The above credits express thanks for a referenced service (schift.io), an open-source converter (kordoc), a visualization collection (awesome-ai-infographics), and public writings and community discussions; this is not a co-design of KM.

---

## Feedback · Contributing · License

- **Feedback**: If something did not work or you have a suggestion, open an issue with the **[Feedback form](https://github.com/treylom/knowledge-manager/issues/new?template=kit-feedback.yml)** (a GitHub account is needed; no email or real name). Accepted feedback is linked by issue number in pull requests, commits, and CHANGELOG ([CONTRIBUTING.md](CONTRIBUTING.md)).
- **Contributing**: Fork → branch → commit → pull request.
- **License**: MIT License — use, modify, and redistribute freely. The sources and licenses of three texts written by others are in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
