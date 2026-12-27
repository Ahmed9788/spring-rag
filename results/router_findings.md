# Findings: which router, and do we need one?

27 December 2026. We compared seven ways to choose the search. Each one ran with the real search and the real selection
step of the app. We measured if the right section of the documentation reaches the step that writes the answer.

- **142 simple questions** ask for one fact.
- **40 complex questions** are comparisons (12), broad subjects (12), problems in the user's own words (13) and 3 others.

## 1. Results

| Router | Expected strategy (69 questions) | Right section, simple | Right section, complex | Real questions refused | Time to choose, simple / complex |
|---|---|---|---|---|---|
| No router, always hybrid | - | 0.915 | 0.738 | 0 | 0 s |
| No router, always semantic | - | 0.923 | 0.742 | 0 | 0 s |
| No router, semantic + selection | - | 0.951 | 0.738 | 0 | 0 s |
| Simple rules (if/else) | 52 | 0.915 | 0.708 | 0 | 0 s |
| LLM router (DeepSeek with our prompt) | 64 | 0.937 | 0.912 | 2 | 1.0 / 1.3 s |
| Jev, first setup | 68 | 0.880 | 0.942 | 10 | 0.6 / 1.5 s |
| **Jev, final setup (the site)** | **68** | **0.937** | **0.942** | **0** | 0.6 / 1.5 s |

The times are the time of the models only.

## 2. An issue that we found and fixed: Jev refused real questions

With our first setup, Jev called 10 of the 142 simple questions off topic, for example "What does the Logstash log format do
with MDC values?". It did not know where the questions come from. We made two changes:

1. We tell Jev that the questions come from a help page for Spring developers.
2. A question is refused only if Jev is at least 90% sure. Otherwise the next best strategy is used.

We chose this setup on other questions (41 real and 10 off topic). Now it refuses no real question of the test, and still
all 14 off-topic ones.

## 3. What it means

1. **A router is worth it for complex questions.** The site finds clearly more than always hybrid (+0.204, 95% interval +0.071
   to +0.350) and than simple rules (+0.233, +0.108 to +0.375).
2. **For simple questions a router does not find more.** The right section reaches the answer equally often without one.
3. **Almost all the gain comes from `expand`.** For problems in the user's own words, always hybrid finds 0.31 and the site
   1.00. For comparisons (0.88 and 0.81) and broad subjects (1.00 and 1.00) we see no gain in finding the section.
4. **Jev and the LLM router find the right section equally often.** Jev chooses the expected strategy more often (+0.058,
   +0.014 to +0.116), but the difference in what is found is not clear.

**Decision: the site uses Jev.** It is as good as the LLM router, faster for simple questions and a bit cheaper. The price is a
more complex system: Jev can only choose. So the LLM still writes the search texts for `multi`, `overview` and `expand`, and
makes a follow-up question such as "how do I change it?" clear before Jev sees it. If Jev does not reply, the LLM router
takes over.

## 4. Hybrid or only semantic?

This was the open question of `chunking_findings.md`. With the selection step after both, the difference is not clear for the
right section. On complex questions, hybrid puts the right passage clearly nearer to the top (MRR +0.058).
**Decision: keep hybrid.**

## Limits

- An AI assistant (Claude) wrote the complex questions, the expected strategies and the expected sections, and knew how the
  router works. The team must check them.
- 12 or 13 questions of each complex kind are few. The results for one kind are only a direction.
- We wrote the text of change 1 after we had seen the wrong refusals in the test. This can help Jev a little.
- Follow-up questions were only tried by hand (4 of them), not measured.

## Files

`router_summary.csv` (scores), `router_questions.csv` (every question), `router_choices.csv` (chosen strategies),
`router_differences.csv` (is a difference real?), `router_report.txt`. Repeat it with `evaluation/eval_router.py`.
