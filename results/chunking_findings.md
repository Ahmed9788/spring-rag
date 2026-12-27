# Findings: chunking and embedding models

27 December 2026. 183 questions: 41 to choose the settings (dev) and 142 to confirm them.
No LLM was used, only search.

**MRR**: 1.0 means that the right chunk is always first.
**Coverage**: how much of the right section is found, when every method may return the same amount of text (2100 tokens).

## 1. Cutting by section is better than cutting at a fixed size

Hybrid search on the 142 questions, MRR / coverage:

| Method | nomic (local) | text-embedding-3-small | qwen3-embedding-8b |
|---|---|---|---|
| **section 350 (ours)** | **0.698 / 0.820** | **0.733 / 0.853** | **0.751 / 0.894** |
| section 200 | 0.704 / 0.806 | 0.732 / 0.852 | 0.761 / 0.881 |
| section 500 | 0.713 / 0.837 | 0.736 / 0.872 | 0.753 / 0.909 |
| fixed 350 | 0.622 / 0.714 | 0.676 / 0.786 | 0.704 / 0.816 |
| fixed 350, overlap 50 | 0.653 / 0.746 | 0.673 / 0.784 | 0.707 / 0.838 |

- Against fixed size, our method is clearly better with all three models, for MRR and for coverage.
- Against overlap, it is clearly better in 10 of 12 measures. The other two (hybrid MRR with nomic and qwen3) are too close to call.
- The sizes 200, 350 and 500 show no clear difference. **Decision: keep section 350.**

## 2. A bigger embedding model finds the right chunk more often

Our chunking, the same 142 questions, MRR / coverage:

| Model | Semantic | Hybrid | Time for one question |
|---|---|---|---|
| nomic (local) | 0.668 / 0.814 | 0.698 / 0.820 | 0.01 s |
| text-embedding-3-small | 0.768 / 0.917 | 0.733 / 0.853 | 0.6 s |
| **qwen3-embedding-8b** | **0.799 / 0.919** | **0.751 / 0.894** | 0.9 s |

- Both server models are clearly better than the local one.
- qwen3 is clearly better than text-embedding-3-small only for hybrid coverage. It was also the best on the dev questions.
- **Decision: the site uses qwen3-embedding-8b** through the OpenCode Go plan. Without the plan, it uses the local model.
- We keep 1024 of its 4096 numbers. The scores are almost the same, and the file has 27 MB, not 108 MB.

## 3. A problem that this solved

"How do I set a timeout on RestClient?" got a weak answer. The right settings (`spring.http.clients.*-timeout`) were not
in the best 50 results of keyword or semantic search. With qwen3 (1024 numbers) they are 1st in semantic and 11th in hybrid
search. The answer now names both settings, in 6.7 seconds and not 12.5, without a second search.

## 4. Open question

With the server models, semantic search alone scored higher than hybrid, but the difference is clear only for the coverage of
text-embedding-3-small. We must check this before we decide when the
router should choose hybrid. See `embedding_models_differences.csv`.

## Limits

- An AI assistant (Claude) wrote almost all the questions. The team has not checked them independently.
- Our chunks have the section title on top and the fixed ones do not. A part of the advantage can come from the title.
- On the dev questions with nomic, fixed size had a slightly better coverage (0.746 against 0.719).
- The tables use all 4096 numbers of qwen3. The app uses 1024.
- The same text gets slightly different numbers from nomic when it is computed together with other texts (similarity about 0.98).

## Files

`chunking*_summary.csv` (scores), `chunking*_questions.csv` (every question), `chunking*_differences.csv` (is a difference
real?), `embedding_models*.csv`. Repeat it with `evaluation/eval_chunking.py [model]` and then `evaluation/eval_models.py`.
