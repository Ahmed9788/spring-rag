# Decisions and reasons

Version 5, on DeepSeek (or Gemini). Status: **final** = proven or no real alternative. **to test** = first choice, still needs numbers.
The local version with its measurements is in [docs/decisions_version1.md](docs/decisions_version1.md).

## Data

| # | Decision | Reason | Evidence | Status |
|---|---|---|---|---|
| 1 | Fixed version 4.2.1 | The docs change with every release; a fixed version makes results repeatable | - | final |
| 2 | Read the AsciiDoc source from GitHub, not the web pages | Clean text with real section ids; no menus or HTML to remove | 177 pages, 1163 sections, every section has a unique link | final |
| 3 | Convert YAML examples to dotted names too | The source only has nested YAML, so the text `spring.datasource.url` is not in it and keyword search would miss it | Test `test_yaml_gives_dotted_names` | final |
| 4 | Take the properties from the published jars | The property tables are not in the docs source: Spring generates them during its build | 215 generated includes are missing from the source | final |
| 5 | One property = one record | A question about one default value should find one small exact text, not a huge table | - | to test |
| 6 | A chunk never crosses a section | Every chunk has one exact link, which makes citations checkable | Test on all sections | final |
| 7 | Never cut a code example, unless it is bigger than the limit | Half an example is useless to the reader and to the LLM | - | final |
| 8 | Add the Spring Framework 7.1.1 reference docs (1578 sections) | A real user asked basic questions about @Service, @Bean and the bean lifecycle. The Spring Boot docs expect the reader to know them, so the system refused or gave a misleading answer | 4 of 4 such questions failed. Our test questions came only from the Boot docs, so they never showed this | to test |
| 9 | Keep only Java examples from the Framework docs | Each example is there twice, in Java and in Kotlin | - | final |
| 10 | 350 tokens per chunk, cut by section | Clearly better than cutting at a fixed size; 200 and 500 show no clear difference | 183 questions, 5 methods, 3 embedding models. Hybrid MRR on 142 of them, with qwen3: ours 0.751, fixed 0.704, overlap 0.707, see `results/chunking_findings.md` | final |

## Models

| # | Decision | Reason | Evidence | Status |
|---|---|---|---|---|
| 11 | DeepSeek V4.1 Flash through the OpenCode Go plan for the site; Gemini stays as an option (`LLM_PROVIDER` in `.env`) | Decision of the team. Cheaper than Gemini ($0.15 / $0.60 for 1 million tokens) and there is already a plan | 170 of 182 answers correct, graded by two other models (`results/final_findings.md`). Go is meant for coding agents, so the site stays private | final |
| 12 | `gemini-3.1-flash-lite` | The cheapest model that a new key can use: $0.25 / $1.50 for 1 million tokens (input / output) | `gemini-2.5-flash-lite` costs $0.10 / $0.40, but only projects that already used it have access. `gemini-3.1-flash-lite` can be shut down from May 7, 2027; `GEMINI_MODEL` in `.env` changes the model | final |
| 13 | Embeddings with `qwen3-embedding-8b` through the Go plan (1024 of its 4096 numbers); `nomic-embed-text-v1.5` on the computer if there is no plan | The bigger model finds the right chunk more often, and found the RestClient timeout settings that nomic missed | 142 questions, semantic MRR: nomic 0.668, text-embedding-3-small 0.768, qwen3 0.799. It costs about 0.9 s for each question | final |
| 14 | Every LLM answer is JSON with a schema | The first version searched for "NOT FOUND" in free text and showed a refusal as an answer | Tests in `tests/test_pipeline.py` | final |
| 15 | Every vector is saved at once; the evaluation saves every answer | The free plan has daily limits, so a run must continue where it stopped | Tested with a fake server that stops after 200 calls | final |

## Router and strategies

| # | Decision | Reason | Evidence | Status |
|---|---|---|---|---|
| 16 | Jev (`jev-1.16`) chooses the strategy; the LLM router is the backup | As good as the LLM router, faster for simple questions, and the TA suggested it. It must be 90% sure to refuse a question, because the first setup refused 10 real ones | 182 questions, right section found: simple 0.937 (LLM router 0.937), complex 0.942 (LLM router 0.912, not clear). See `results/router_findings.md` | final |
| 17 | The LLM writes the search texts and makes follow-up questions clear | Jev can only choose from a list | Against always hybrid on 40 complex questions: 0.942 and 0.738 (clear). No gain for simple questions | final |
| 18 | A rule before the LLM: only one existing property name -> lookup | It is certain, free and immediate | Test `test_rule_only_takes_one_existing_property` | final |
| 19 | Six strategies | Each one is for a kind of question where a normal search has a known weakness | `expand` is proven useful: 1.00 against 0.31 for always hybrid (13 questions). `multi` and `overview` showed no clear gain: one more correct answer each than a standard RAG (12 questions each) | final for `expand`, to test for the others |
| 20 | multi: the parts take turns in the list | With one mixed list, one side of a comparison can push out the other | Test `test_multi_keeps_every_part` | to test |
| 21 | overview: read the best sections of one page together | A subject such as the bean lifecycle is spread over many small sections; the 6 most similar chunks show only pieces | - | to test |
| 22 | expand: search with texts written by the LLM | Users say "my class is not found", the docs say "component scanning" | Correct answers for 13 such questions: 10, standard RAG 3 (`results/final_findings.md`) | final |
| 23 | select only for hybrid, multi, overview and expand | These collect many passages. lookup and semantic are simple, so they save one call | Version 1: skipping reranking for exact names was as good and faster | to test |
| 24 | correct: one more search, then refuse | A wrong choice of the router can be repaired; only once, to limit time and cost | Tests | to test |

## Safety and memory

| # | Decision | Reason | Evidence | Status |
|---|---|---|---|---|
| 25 | Check every sentence against the passages and remove unsupported ones | Evidence verification from the project brief | Not measured alone. The complete system gives 2 wrong answers, a standard RAG 5, of 182 (not a clear difference) | to test |
| 26 | Refuse other subjects; stop common prompt injections before any call; tell the LLM that passages are data | Guardrails from the project brief. The injection check is simple and does not stop every attack | Tests | final |
| 27 | LangGraph with one memory per conversation, last 3 turns | Required by the doctor | Test `test_memory_is_separate_per_chat` | final |
| 28 | The key is only in `.env`, and is sent in a header, never in an address | Addresses are often saved in logs | Test `test_answer_and_cost` | final |
| 29 | The page shows strategy, steps, time, calls and cost of every answer | The doctor asks for latency, quality and cost | - | final |

## Limits

- The questions and the expected strategies were written by an AI assistant (Claude), who also helped to write the
  router. The router can look better here than with real users.
- The 40 Spring Boot questions were already used once. The 25 random Framework questions were not used before.
- Only Spring Boot and the Spring Framework are included. Spring Security, Spring Data and Spring Cloud have their own documentation.
- 35 cross references had no title, a few code examples could not be converted, and 629 of 2812 properties have no description.
