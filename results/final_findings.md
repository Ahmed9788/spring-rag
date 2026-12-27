# Findings: are the answers right?

27 December 2026. Our system and a standard RAG answered the same 225 questions. A standard RAG takes the 6 most similar
chunks and asks the same LLM (DeepSeek V4.1 Flash) with the same instructions. It has no router, selection, check or second
search.

An AI model from another company (GLM 5.3 Flash) graded every answer: correct, partly or wrong. It saw the expected answer and
the documentation, but not which system wrote the answer. A second model (Qwen 3.8 Flash) graded everything again. They agree
on 342 of 353 answers (97%).

## 1. Results

182 questions with an answer in the documentation:

| | Correct | Partly | Wrong | Refused | Correct, second grader |
|---|---|---|---|---|---|
| Standard RAG | 157 (86%) | 9 | 5 | 11 | 155 |
| **Our system** | **170 (93%)** | 10 | 2 | 0 | 172 |

Correct answers for each kind of question:

| | Questions | Standard RAG | Our system |
|---|---|---|---|
| Simple (one fact) | 142 | 131 (92%) | 135 (95%) |
| **Complex** | 40 | 26 (65%) | **35 (88%)** |
| - comparisons (`multi`) | 12 | 10 | 11 |
| - broad subjects (`overview`) | 12 | 10 | 11 |
| - problems in the user's own words (`expand`) | 13 | 3 | 10 |

43 questions without an answer in the documentation (other tools, invented names, other subjects): both systems refused all 43.

| | Model calls | Time (median of 12 questions) | Slowest of 12 | Cost for 1000 questions (list price) |
|---|---|---|---|---|
| Standard RAG | 1.0 | 2.3 s | 6.2 s | $0.23 |
| Our system | 4.0 | 6.5 s | 11.6 s | $0.72 |

## 2. What it means

1. **Our system is clearly better in total**: +7.1 points (95% interval +2.2 to +12.1).
2. **The gain is in the complex questions**: +22.5 points (+7.5 to +37.5). For simple questions the difference is not clear
   (+2.8, -1.4 to +7.0).
3. **Most of the gain comes from `expand`** (10 against 3). `multi` and `overview` are only one question better each, so we
   cannot say that they help.
4. **The price:** about 3 times the time and the cost.

## 3. Issue found and fixed

For "What is the maximum number of beans in one ApplicationContext?" the LLM repeated the same search words without an end, and
the user saw an error. Now the system continues without these words and refuses correctly. There is a test for it.

## 4. Known problems

- "how to declare a service" gets an answer about `@Bean` and not `@Service`. The standard RAG makes the same mistake.
- "How can my running program know its own version number?" gets a wrong answer in both systems.
- 10 answers are only partly right. Most of them miss one main fact.
- For 4 questions the standard RAG was correct and our answer only partly: aspect oriented programming, `@Transactional`, the
  embedded LDAP server and the Spring Batch job at startup.

## Limits

- **People have not checked the grades yet.** `grades_to_check.csv` has 30 of them for the team: 10 where the two graders do
  not agree, and 20 by chance.
- An AI assistant (Claude) wrote almost all the questions and expected answers. It also helped to write the system.
- We used the simple questions before, to compare embedding models and routers. This can help our system a little.
- 12 or 13 questions of each complex kind are few.

## Files

`final_summary.csv` (scores), `final_answers.csv` (every answer with its grade and reason), `final_differences.csv` (is a
difference real?), `grades_to_check.csv` (for the team). Repeat it with `evaluation/eval_final.py`.
