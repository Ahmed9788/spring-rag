# Decisions and reasons

Status: **final** = proven or no real alternative. **to test** = first choice, still needs numbers.

| # | Decision | Reason | Evidence | Status |
|---|---|---|---|---|
| 1 | Domain: Spring Boot docs | Has both exact names (`spring.datasource.url`) and descriptive text, so choosing the search method can matter | Team choice over an AVR datasheet | final |
| 2 | Fixed version 4.2.1 | The docs change with every release; a fixed version makes results repeatable | - | final |
| 3 | Read the AsciiDoc source from GitHub, not the web pages | Clean text with real section ids; no menus or HTML to remove | 177 pages, 1163 sections, every section has a unique link | final |
| 4 | Convert YAML examples to dotted names too | The source only has nested YAML, so the text `spring.datasource.url` is not in it and keyword search would miss it | Test `test_yaml_gives_dotted_names` | final |
| 5 | Take the properties from the published jars | The property tables are not in the docs source: Spring generates them during its build | 215 generated includes are missing from the source | final |
| 6 | One property = one record | A question about one default value should find one small exact text, not a huge table | - | to test |
| 7 | A chunk never crosses a section | Every chunk has one exact link, which makes citations checkable | Test on all sections | final |
| 8 | Never cut a code example, unless it is bigger than the limit | Half an example is useless to the reader and to the LLM | - | final |
| 9 | 350 tokens per chunk | Best average of the three search methods on the dev questions | MRR on dev: 200 = 0.645, 350 = 0.661, 500 = 0.651. The differences are small, so size is not critical | to test |
| 10 | Local decision model: SelfJev 4B through Ollama, Q4 version | Free, runs on Windows, fits next to the LLM | Our small check: 6 of 7 routing and 5 of 5 evidence decisions as expected; authors report 95.7% vs 97.2% for Jev | to test |
| 11 | Keep the original Jev as an option | It is what the doctor recommended; SelfJev is a separate project that copies its API | - | to test |
| 12 | Limit SelfJev to 4096 tokens | Its default reserves 32768 tokens of GPU memory. A question with 5 chunks of 350 tokens is about 2000 | SelfJev + LLM + embedder use 7414 of 8188 MB, all 100% on the GPU | final |
| 13 | Answer LLM: qwen3:4b-instruct, embeddings: nomic-embed-text | Small enough to stay loaded next to SelfJev on 8 GB | Fits; about 78 tokens per second | to test |
| 14 | Call Ollama at 127.0.0.1, not "localhost" | On Windows "localhost" added about 2 seconds to every call | SelfJev routing went from 7.2 s to 0.39 s per question | final |
| 15 | 150 questions: 40 exact, 50 descriptive, 30 mixed, 20 unanswerable, 10 off-topic | Covers each search method, abstention and guardrails | Written by an AI assistant (Claude), which then checked all of them again against the source text and changed 9 (2 unclear questions, 1 vague answer, 6 with a missing correct source). A sample of 30 is ready for the team to check, not done yet: `questions/team_check.csv` in the [first commit](https://github.com/Ahmed9788/adaptive-rag/tree/afaefa3) | to test |
| 16 | One third of the questions (dev) to choose settings, two thirds (test) for final numbers | Choosing settings on the same questions we report would make the results look better than they are | - | final |
| 17 | Rerank with SelfJev, but skip it when the router says "exact name" | Reranking helps described needs a lot and hurts bare names; skipping it saves about 1.9 s | Test MRR: semantic 0.771, always rerank 0.849, adaptive 0.865. Adaptive against semantic: +0.094 (+0.034 to +0.158) | final |
| 18 | SelfJev as the router, although simple rules are as good here (test MRR 0.871) | It follows the doctor's suggestion of Jev and gives a probability for every choice. The rules stay as the baseline in the report | Same result on dev (0.843 both); on test the rules are 0.006 higher | to test |
| 19 | Refuse when SelfJev's evidence score is under 0.5 | 0.5 is the natural middle of a yes/no probability and was not tuned | Test: answers 69 of 73 good questions and refuses 17 of 19 bad ones. A similarity limit: 66 of 73 and 13 of 19 | final |
| 20 | If the evidence is weak without reranking, rerank once and check again | A second chance before refusing | Not measured alone yet | to test |
| 21 | Check every sentence of the answer against the passages and remove unsupported ones (limit 0.5) | Evidence verification from the project brief | 280 real sentences: keeps 98% with their own passages and wrongly keeps 3% with the passages of another question | final |
| 22 | LangGraph with one memory per conversation, last 3 turns | Required by the doctor; follow-up questions are rewritten to full questions before the search | 10 of 10 follow-up conversations answered correctly | final |
| 23 | Rewrite a question with the chat history only if it looks like a follow-up (it, that, and ...) | Rewriting every question can mix the previous subject into a clear new question | Suspected in the first real try, where "How can I make my application start faster?" was refused after a question about server.port | to test |
| 24 | Turn a name alone (`@DataJpaTest`) into "What is ... and what does it do?" before SelfJev judges the evidence | It was asked whether passages answer something that is not a question, and refused 3 names whose section was found | Version 2 answers all 40 exact questions (37 before) | final |
| 25 | Before refusing, search once more with technical words written by the LLM, only when the evidence is weak | Everyday words and technical words often do not match | Correct answers: only when weak 108 of 120, always 109. That is no real difference, and always is slower (6.4 s against 4.9 s). On dev both have 34 of 41. But always gave 1 wrong answer against 3 | final |
| 26 | Fast path first (standard RAG + sentence check); the deep path (route, rerank, evidence check, second search) only when the fast path has no supported answer | Version 2 was as good as a standard RAG but 5 times slower, because it did all the work for every question | Calculated from saved answers of the 120 old questions: standard 106 correct, version 2 108, fast then deep 109. Measured: 25 of 30 new questions, the same as a standard RAG, median 1.3 s against 0.9 s | final |
| 27 | On a GPU memory error: free the models, wait, try again (up to 4 times). The question embedding runs on the CPU | The three models use 7.4 of 8 GB, and a run stopped with "CUDA out of memory" | Test `test_gpu_error_is_tried_again` ; the last run finished without an error | final |
| 28 | Add the Spring Framework 7.1.1 reference docs (1578 sections) | A real user asked basic questions about @Service, @Bean and the bean lifecycle. The Spring Boot docs expect the reader to know them, so the system refused or gave a misleading answer | 4 of 4 such questions failed. Our test questions came only from the Boot docs, so they never showed this | to test |
| 29 | Keep only Java examples from the Framework docs | Each example is there twice, in Java and in Kotlin | - | final |
| 30 | One sentence with "NOT FOUND" is a refusal, and more phrases such as "do not explain" count as no answer | Such a sentence was shown to the user as an answer | Test `test_one_sentence_with_not_found_is_a_refusal` | final |
| 31 | 33 new Framework questions: 8 basic, 25 from sections drawn at random (seed 2027; 30 drawn, 5 left out as too vague) | To measure the larger collection | Written by an AI assistant, except the first 4 (from the user) | to test |

## Known risk

In the pilot (80 questions) even a perfect router was only 0.017 MRR better than BM25 alone.
Before building the router we must measure, on Spring Boot questions, how much a perfect
router could gain. If the gain is small, we report that honestly and focus on abstention
and on saving time.

Final search result, 79 test questions, after the question corrections:

| Method | R@1 | R@5 | MRR |
|---|---|---|---|
| keyword | 0.633 | 0.759 | 0.685 |
| semantic | 0.684 | 0.924 | 0.771 |
| hybrid | 0.696 | 0.886 | 0.770 |
| SelfJev chooses between the three | 0.696 | 0.911 | 0.783 |
| always rerank | 0.785 | 0.924 | 0.849 |
| **adaptive: rerank only when needed** | **0.823** | **0.924** | **0.865** |

What we may say: adaptive is better than semantic or hybrid search alone (the interval does not
include zero). What we may NOT say: that adaptive is more accurate than always reranking (+0.016,
-0.019 to +0.051). There the proven gain is time: 41% of the test questions skip the reranking.

Honest note: the idea to skip reranking for exact names came after seeing the results of the first
run, test questions included. The dev questions show the same pattern (exact: 0.929 without
reranking, 0.814 with it), but new questions would be a stronger proof.

The question types and the router instructions were written by the same author, so the routers
may look a little better here than on questions from real users.

## Answers, version 1

All 160 answers were read and graded by an AI assistant (Claude) against the correct answers
(`grades/v1_grades.csv` in the [first commit](https://github.com/Ahmed9788/adaptive-rag/tree/afaefa3)). The team should check some of the grades.

| | correct | partly | wrong | refused |
|---|---|---|---|---|
| 120 questions with an answer in the docs | 101 (84%) | 7 | 3 | 9 |
| 10 follow-up questions | 10 | 0 | 0 | 0 |

It refused all 30 questions that have no answer. Median time 4.8 s.

## Answers, version 2 (code 2da1d69bbd52)

| 120 questions with an answer | correct | partly | wrong | refused |
|---|---|---|---|---|
| version 1 | 101 (84%) | 7 | 3 | 9 |
| **version 2** | **108 (90%)** | 7 | 3 | 2 |

Follow-ups 10 of 10. It still refuses all 30 questions without an answer. Median time 4.9 s.
Grades by an AI assistant (Claude): `grades/v2_retry_grades.csv` in the [first commit](https://github.com/Ahmed9788/adaptive-rag/tree/afaefa3).

Version 2 was built after reading the errors of version 1, test questions included. So 90% is a
little too good. The fairer number comes from 40 new questions
(`questions/new_questions.csv`): 30 with an answer and 10 without. They were written after the code was fixed, by an AI
assistant (Claude), not by the team. To avoid choosing easy subjects, the sections were drawn at random (seed 2026) from
those never used before; 4 of the 30 drawn sections were left out (too vague or only pointing elsewhere). From now on the code in src/ must not change before that test;
`results/final_report.txt` prints the version, which must be 2da1d69bbd52.

Known errors that stay: q063 (H2 console), q079 (@MockitoBean) and q112 (wildcard locations). The
search brings a similar but wrong section, and SelfJev accepts it as enough evidence.

## Version 2 against a standard RAG: an important result

Standard RAG = the 5 most similar chunks and the same LLM with the same instructions.

| 120 old questions | correct | partly | wrong | refused | median time |
|---|---|---|---|---|---|
| standard RAG | 106 (88%) | 6 | 2 | 6 | 0.9 s |
| version 2 | 108 (90%) | 7 | 3 | 2 | about 5 s |

Both refuse all 30 questions without an answer. So version 2 is NOT better in practice. Why: reranking
improved the first place, but the LLM reads 5 chunks, and the right section is among the first 5
equally often (0.924 for semantic search and for adaptive).

Version 3 (code 0c33f242050e) therefore uses the fast path first. It was designed on the old questions
only. A run of version 2 stopped after 27 of the 40 new questions; those answers were not saved and
nobody saw them, so the new questions are still a fair test for version 3.

## Final result (version 3, code 0c33f242050e)

| | correct | partly | wrong | refused | median time |
|---|---|---|---|---|---|
| 30 new questions, standard RAG | 25 | 1 | 1 | 3 | 0.9 s |
| 30 new questions, adaptive | 25 | 2 | 1 | 2 | 1.3 s |
| 120 old questions, standard RAG | 106 | 6 | 2 | 6 | 1.4 s |
| 120 old questions, adaptive | 108 | 7 | 3 | 2 | 2.3 s |

Both refuse all 40 questions without an answer. Answer to the question of the project: adaptive
retrieval made the search better, but not the final answers. We stopped changing the system here:
more tuning on the new questions would make them useless as a test.

## Known limits of the data

- 35 cross references had no title and became empty words; 3 Java examples and 2 YAML
  blocks could not be converted.
- The actuator pages miss their generated request/response samples.
- 629 of the 2812 properties have no description in the jars (mostly settings of outside libraries such as Hikari).
