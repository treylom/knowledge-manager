# Benchmark details

[한국어](benchmarks.ko.md) | **English**

This page lists the conditions and limits of the benchmarks in the README. Each test used different vaults, questions, and grading, so do not compare numbers across tests.

> **Read this first**: The tests did not use the settings you get when you first install KM. They used models and settings chosen for testing. Where a search server was used, the embedding model was `BAAI/bge-m3` and the reranking model was `nlpai-lab/KURE-Reranker-nano`. These two models apply to tests 2 and 3 and to KM's own scores in section 6. Test 4 used the same embedding model, and test 1 used a different setup. See [below](#using-the-same-models-as-the-tests) for how to use the same models.

## 1. Real vault, 96 questions: built-in tools and the KM test setup

| Item | Built-in tools | KM test setup | Difference |
|---|---|---|---|
| Answer score (out of 100) | 88.71 | 88.26 | Cannot be told apart (average difference on the same questions 0.45, 95% confidence interval −2.72 to +3.62) |
| Tool calls (total for 96 questions) | 1,115 | 718 | 36% fewer |
| Cumulative input tokens (total for 96 questions) | 51.64 million | 38.77 million | 25% fewer |
| Of which newly added text | 3.58 million | 3.73 million | 4% more |

- Measured on December 23, 2026, on a vault of 23,839 notes. Claude Sonnet 5.5 wrote the answers. Scores are averages over the 93 questions that received a fact score (92 for the same-question comparison). For 11 of the 96 questions the vault held no evidence note. Leaving them out, the two sides still could not be told apart.
- The answer score is the share of required facts that the answer got right. Wrong statements in an answer were not deducted. The grading models flagged a major error in 8 answers with the built-in tools and in 12 on the KM side (5 of them on the same questions). No person has reviewed these flags yet, so do not read the score as a sign of fewer mistakes.
- Cumulative input includes the earlier conversation that is sent again each time the AI calls a tool. KM made fewer tool calls, so less text was repeated, while the newly added text was about the same.
- With the built-in tools, Claude was free to search files and text as many times as it liked. It was not limited to a single search.
- The KM side was a test setup: a Korean keyword index plus a retrieval model (`KURE-Sparse-nano`) and a ranking model (`KURE-Reranker-nano`), both running on a separate model server, used together with the built-in tools. It is not included in the KM you download. We have not measured the released KM with only the PC index in this way.
- In the same test, the previous KM with the built-in tools blocked scored 84.38. On the 92 questions graded for both, that is 4.21 points below the built-in tools (95% confidence interval 0.68 to 8.29, or 0.00 to 9.24 when adjusted for three comparisons). It also used more cumulative input, 69.69 million tokens. The previous KM together with the built-in tools scored 87.28 and could not be told apart from the built-in tools.
- We do not compare time, because the two sides were not timed under the same conditions.

## 2. Public test across several documents: 2WikiMultiHopQA

| Item | Single search | Read, then search again + rerank |
|---|---|---|
| Questions with all needed evidence in the top 5 | 26.9% | 94.0% |
| Answers that match exactly (EM) | 27.2% | 71.6% |

- A public test that looks for answers in 5.99 million Wikipedia passages. We used 250 questions set aside from the ones used to choose the settings (evidence rates are over the 249 questions with confirmed evidence).
- «Read, then search again» reads the first results, writes new queries, searches again, and reranks at each step. The single search was not reranked, so the gap reflects both searching again and reranking. Claude Haiku 5.5 wrote the new queries and Claude Sonnet 5.5 wrote the answers.
- The test wrote 2 new queries at a time. KM 2.0.3 writes 1 by default and 2 at most, so do not expect the same gain in your own vault.

## 3. Real vault, 120 questions: the search server helped on hard questions

| Difficulty | Questions | PC index only | With search server | Better · same · worse |
|---|---|---|---|---|
| Easy (both pieces of evidence were found) | 15 | 76.67 | 73.33 | 1 · 12 · 2 |
| Medium (one piece was found) | 39 | 35.36 | 53.85 | 16 · 20 · 3 |
| Hard (none was found) | 66 (62 graded) | 4.70 | 38.31 | 32 · 29 · 1 |

- The vault copy, the questions, and the way of answering all differ from the 96-question test. On a copy with 26,655 notes, the AI was given only the top 15 search results (12,000 characters at most in total), once, and asked to answer.
- Difficulty is based on how many of the 2 needed pieces of evidence were in the top 15 notes from the PC index. The «hard» group holds only questions where the PC index found none, so it starts from a low score. Its scores and better/same/worse counts cover the 62 of 66 questions graded on both sides (116 across the three rows).
- The test merged the two rankings 3 to 2, which differs from how KM merges them now.
- In a separate run of the same 120 questions using only the search server, 57 of 240 pieces of evidence never made it into the candidates. If a note often fails to show up, add the words you search for to its `aliases` and rebuild the index.

## 4. Long conversation memory: LongMemEval-S, 500 questions

| Item | Full conversation given | Single search | Read, then search again |
|---|---|---|---|
| Accuracy | 96.4% to 97.0% (depending on the prompt) | 93.0% | 93.6% |
| Text given to the AI (approx.) | 115,000 tokens | 10,000 tokens | 10,000 tokens |

- Giving the full conversation scored higher. What search gains you is far less text for the AI while staying above 93%.
- The 0.6-point gap between a single search and searching again is statistically within the range of chance (p=0.375).
- Claude Sonnet 5.5 wrote the answers and gpt-4o-2024-08-06 graded them. We do not place these next to scores published by other tools, because conditions such as the grading model differ.

## 5. Size and speed of the index on your PC

Indexing a vault of 23,839 notes on a Mac took about 4 minutes 28 seconds and produced a 443 MB file. A keyword lookup took a median of 0.47 ms (2.02 ms at the slowest). That is only the time to find candidates in the index. It does not include the other steps of `/km:search` or the time Claude takes to read notes and write the answer.

## 6. Side by side with published scores

These are scores other systems published on the same public tests. They use the same named tests and the same way of calculating scores, but the models and the number of searches differ. For KURE-v3, we also could not confirm that the number of questions and the range of passages match. Read them as a reference, not a ranking.

### 2WikiMultiHopQA, 1,000 questions (6,119 passages)

| Method | Evidence in the top 5 (R@5) | Exact match (EM) | Answer model | Source |
|---|---|---|---|---|
| **KM, search again with reranking (test setup)** | **97.85%** | 70.4% | Claude Sonnet 5.5 | Our measurement |
| IRCoT + HippoRAG | 93.9% | 47.7% | GPT-3.5-turbo-1106 | [HippoRAG paper](https://arxiv.org/html/2405.14831v3) |
| HippoRAG 2 | 90.4% | 65.0% | Llama-3.3-70B | [HippoRAG 2 paper](https://arxiv.org/html/2502.14802v2) |
| NV-Embed-v2 (7B) | 76.5% | 57.5% | Llama-3.3-70B | [HippoRAG 2 paper](https://arxiv.org/html/2502.14802v2) |
| KM, single search (test setup, no reranking) | 71.7% | 35.1% | Claude Sonnet 5.5 | Our measurement |
| RAPTOR | 66.2% | 47.3% | Llama-3.3-70B | [HippoRAG 2 paper](https://arxiv.org/html/2502.14802v2) |
| Microsoft GraphRAG | Not published | 51.4% | Llama-3.3-70B | [HippoRAG 2 paper](https://arxiv.org/html/2502.14802v2) |
| LightRAG | Not published | 9.4% | Llama-3.3-70B | [HippoRAG 2 paper](https://arxiv.org/html/2502.14802v2) |

- The 94.0% in section 2 and the 97.85% here differ in both scale and what they measure. Section 2 is the share of questions with every piece of evidence found, on 250 questions over 5.99 million Wikipedia passages. This one is the average share of evidence found per question, on 1,000 questions over 6,119 passages.
- KM searched up to two more times with new queries and reranked at each step, and IRCoT also searches several times. By the default of the official evaluation code, the values from the HippoRAG 2 paper come from a single search (the paper itself does not say so).
- EM also reflects how good the answer model is, so do not use it to compare search methods. When KM's answers were generated and graded again under the same conditions, the score was 72.2%.
- 41 of the 1,000 questions overlap with those used to choose KM's settings. Without them, EM was still 72.2%.

### MIRACL Korean, 213 questions (1,486,752 passages)

| Method | nDCG@10 | Reranking | Source |
|---|---|---|---|
| **KM test setup (BGE-M3 → KURE-Reranker-nano)** | **0.7616** | Yes | Our measurement |
| KURE-v3 | 0.7489 | No | [Published by its maker](https://huggingface.co/nlpai-lab/KURE-v3), number of questions and use of all passages not confirmed |
| BGE-M3 (three methods combined) | 0.721 | No | [BGE-M3 paper](https://arxiv.org/html/2402.03216v5) |
| BGE-M3 alone (measured again by us) | 0.7008 | No | Our measurement |
| BGE-M3 | 0.699 | No | [BGE-M3 paper](https://arxiv.org/html/2402.03216v5) |
| mE5-large | 0.665 | No | [Multilingual E5 paper](https://arxiv.org/html/2402.05672v1) |

- This is not a new model made by KM. It takes the top 100 passages found by the public model BGE-M3 and reorders them with the public model KURE-Reranker-nano.
- BGE-M3 was trained on data that includes MIRACL, which may help it here. It does not mean other Korean data would give the same score.
- The KURE-v3 score comes from its maker. We could not confirm that its number of questions and range of passages match our test.
- We did not run the PC index on this test. A setup that mixed in keyword search (BM25) with equal weight scored lower, at 0.6184.

## What we left out

- **Relations extracted by AI**: Adding candidates from AI-extracted relations did not give a score we could call better. So KM builds relations only from the wikilinks, tags, and front matter already in your notes.
- **Filtering by date first**: Scores went up in some question sets and down in others, and search only got slower.

## Using the same models as the tests

You can choose the search server's models in `km-config.json`.

```json
{
  "graphrag": {
    "embedModel": "BAAI/bge-m3",
    "rerankerModel": "nlpai-lab/KURE-Reranker-nano"
  }
}
```

First install and set up the search server with `/km:tofugraph`. Then:

1. If `km-config.json` already has a `graphrag` entry, add only the `embedModel` and `rerankerModel` lines inside it and save. A second entry with the same name makes KM ignore the consent you saved earlier.
2. Rebuild the index with `/km:tofugraph build` (required when the embedding model changes). The model files are downloaded once.
3. Start the server with `/km:tofugraph serve`.

«Read, then search again» in the README runs only when the reranking model is `KURE-Reranker-nano` and you agreed to it in the `/km:tofugraph` setup. It is skipped when 50 notes or fewer are indexed on the search server.

**Check your memory first.** Building an index of 1,000 notes with `bge-m3` used more than 11 GB (2.1 GB with the default model). If memory is tight, use the default model or just the index on your PC. See the [user guide](guide.en.md#kmtofugraph--run-the-graphrag-search-engine) for details.

## Limits

- The real-vault tests come from one person's vault, so other vaults may give different results. The questions and notes are private and are not published.
- In the 120-question test, about 8% to 10% of the verdicts changed even when the AI was given the same text.
- The 120-question test had the AI read the top 15 notes (12,000 characters at most in total). KM 2.0.3 usually reads 3 original notes, and up to 8 in deep search.
