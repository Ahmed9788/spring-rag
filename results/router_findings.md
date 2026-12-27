# Findings: which router, and do we need one?

27 December 2026. We compared six ways to choose the search. Each one ran with the real search and the real selection
step of the app. We measured if the right section of the documentation reaches the step that writes the answer.

- **142 simple questions** ask for one fact.
- **40 complex questions** are comparisons (12), broad subjects (12), problems in the user's own words (13) and 3 others.

## 1. Results

| Router | Expected strategy (69 questions) | Right section, simple | Right section, complex | Routing time, complex |
|---|---|---|---|---|
| No router, always hybrid | - | 0.923 | 0.738 | 0 s |
| No router, always semantic | - | 0.937 | 0.742 | 0 s |
| No router, semantic + selection | - | 0.951 | 0.750 | 0 s |
| Simple rules (if/else) | 52 of 69 | 0.923 | 0.708 | 0 s |
| Jev (`jev-1.16`) | **68 of 69** | 0.880 | **0.942** | 1.5 s |
| **Our LLM router** | 64 of 69 | 0.937 | 0.900 | 1.3 s |

## 2. What it means

1. **A router is worth it for complex questions.** Ours finds clearly more than always hybrid (+0.163, 95% interval +0.050 to
   +0.287) and than simple rules (+0.192, +0.050 to +0.342).
2. **For simple questions a router does not find more.** The right section reaches the answer equally often without one.
3. **Almost all the gain comes from `expand`.** For problems in the user's own words, always hybrid finds 0.31 and our router
   0.85. For comparisons (0.88 and 0.83) and broad subjects (1.00 and 1.00) we see no gain in finding the section.
4. **Jev chooses the strategy better, but refuses too much.** It called 10 of the 142 simple questions off topic, for example
   "What does the Logstash log format do with MDC values?". Ours refused 2. So Jev finds clearly less on simple questions
   (0.056 less). On complex questions the difference between Jev and ours is not clear.
5. **Jev is not much faster for us.** One choice takes about 0.5 s, but it cannot write search texts. `multi`, `overview` and
   `expand` then need one more LLM call.

**Decision: keep our LLM router.** For complex questions it finds clearly more than rules, for simple ones it puts the
right passage clearly nearer to the top (MRR +0.061). It refuses fewer good questions
than Jev, and it rewrites follow-up questions such as "how do I change it?", which Jev cannot do.

## 3. Hybrid or only semantic?

This was the open question of `chunking_findings.md`. With the selection step after both, the difference is not clear for the
right section. On complex questions, hybrid puts the right passage clearly nearer to the top (MRR +0.071).
**Decision: keep hybrid.**

## 4. Known problems

- Our router refuses "Which build tool should I choose for a new project?" and "In which year did Spring start, and why?",
  although the documentation answers both.
- It chose another strategy than expected for 5 of 69 questions, all of them simple ones where we expected `semantic`.

## Limits

- An AI assistant (Claude) wrote the complex questions, the expected strategies and the expected sections, and knew how the
  router works. The team must check them.
- 12 or 13 questions of each complex kind are few. The results for one kind are only a direction.
- We did not grade the answers, and we did not test the second search or follow-up questions here.
- Refusing 10 questions could perhaps be repaired by using the confidence that Jev returns. We did not test this.

## Files

`router_summary.csv` (scores), `router_questions.csv` (every question), `router_choices.csv` (chosen strategies),
`router_differences.csv` (is a difference real?). Repeat it with `evaluation/eval_router.py`. It costs about $0.32.
