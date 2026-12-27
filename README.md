# Adaptive RAG for Spring

Ask a question about Spring Boot 4.2.1 or Spring Framework 7.1.1 and get an answer with links to the
documentation. A router reads every question first and chooses how to search for it. When the
documentation has no answer, the system says so.

University project (ECE 5703) by Ahmed Tamer, Hazem ElKanawati and Ahmed Shawky.

```
guard -> route -> retrieve -> select -> generate -> verify -> answer
                     ^                                |
                     +------- correct (once) <--------+
```

## The strategies

| Strategy | For | Example | How it searches |
|---|---|---|---|
| lookup | one exact name | `server.port default value` | the property itself, then keyword search (BM25) |
| semantic | a simple question in everyday words | How do I upload a file? | embeddings |
| hybrid | a name and a need | How do I set a timeout on RestClient? | keyword + embeddings, then the LLM selects |
| multi | a comparison or several parts | @Bean vs @Service | one search for each part |
| overview | a broad subject | how does the bean lifecycle work | the best sections of the best page |
| expand | a problem without the Spring name | my class is not found when I inject it | search texts written by the LLM |

Greetings and questions about other subjects do not search at all. If a strategy finds no supported
answer, the system searches once more with other words, and only then refuses.

## Results

225 questions, answered with DeepSeek V4.1 Flash and graded by two other AI models (`results/final_findings.md`):

| | Standard RAG | This system |
|---|---|---|
| Correct answers, all 182 questions with an answer | 157 (86%) | **170 (93%)** |
| Correct answers, 40 complex questions | 26 (65%) | **35 (88%)** |
| Refused, 43 questions without an answer | 43 | 43 |
| Median time | 2.3 s | 6.5 s |
| Cost for 1000 questions | $0.23 | $0.72 |

Every choice has its own test: chunking and embeddings (`results/chunking_findings.md`), router (`results/router_findings.md`).
People have not checked the grades yet.

**Limit:** the test questions were written by an AI assistant (Claude), which also helped to develop the
code. No person has checked them independently.

## Install it on your computer

You need Windows, macOS or Linux, about 1 GB of free space and internet. No GPU.
The documentation and its embeddings are already in this repository, so you do not have to build them.

**1. Install** [Python](https://www.python.org/downloads/) 3.12, 3.13 or 3.14 (on Windows tick *Add python.exe to PATH*)
and [Git](https://git-scm.com/downloads).

**2. Get a Gemini key.** It is free: [aistudio.google.com/apikey](https://aistudio.google.com/apikey).
Everybody should use their own key.

**3. Download the project.**

```
git clone https://github.com/Ahmed9788/spring-rag.git
cd spring-rag
```

**4. Install and start it.**

*Windows:* double-click `setup.bat`. Notepad opens: write your key after `GEMINI_API_KEY=`, save and close it.
When you see DONE, double-click `start_app.bat`.

*macOS and Linux:*

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # now write your key in the file .env
python src/gemini.py          # tests the key
python src/pipeline.py        # gets the embedding model (130 MB) and tests it
streamlit run app.py
```

The page opens at http://localhost:8501. Try `what is the difference between @Bean and @Service`.

## Put it online

### Streamlit Community Cloud (free)

1. Fork this repository or push it to your own GitHub account.
2. On [share.streamlit.io](https://share.streamlit.io) choose **Create app**, this repository, branch `main` and the file `app.py`.
3. Open **Advanced settings**. Choose Python **3.12** or **3.13**. In **Secrets** write this line, with your key:

   ```
   GEMINI_API_KEY = "your key"
   ```
4. Choose **Deploy**. The first start is slower, because it downloads the embedding model.

A public page uses **your** key for every visitor. On the free Gemini plan the page stops when the daily limit is
finished; on a paid plan you pay. Make the app private, or set a spending limit in Google first.

### Another server (Render, Railway, a virtual machine ...)

- Install: `pip install -r requirements.txt`
- Start: `streamlit run app.py --server.address 0.0.0.0 --server.port $PORT`
- Environment variable: `GEMINI_API_KEY`
- Memory: 1 GB or more

## If something does not work

| Message | What to do |
|---|---|
| Python was not found | Install Python again with *Add python.exe to PATH*, then open a new window |
| There is no Gemini key / Gemini refused the key | Check the file `.env`: one line, `GEMINI_API_KEY=` and the key, without spaces |
| The free Gemini limit for today is finished | Wait until tomorrow or turn on billing in Google AI Studio |
| The embedding model did not start | Check the internet and try again. If Windows says "DLL load failed", install the [Visual C++ Redistributable](https://aka.ms/vs/17/release/vc_redist.x64.exe) |
| Port 8501 is already in use | Close the other window of the app |

## Change it

All the commands need the environment: `.venv\Scripts\activate` on Windows, `source .venv/bin/activate` on macOS and Linux.

| What | How |
|---|---|
| Run the tests (no key needed) | `python -m pytest` |
| Use another Gemini model | `GEMINI_MODEL=` in `.env` |
| Change the strategies or the router | `src/router.py` (when) and `src/retrieval.py` (how) |
| Use a newer Spring version | change the versions in `src/config.py`, delete `data/sections.jsonl` and `data/properties.jsonl`, run `python src/build_data.py` and then `python src/pipeline.py`. Only new text gets new embeddings |
| Measure everything again | `run_evaluation.bat`, or the files in `evaluation/`: `eval_chunking.py`, `eval_models.py`, `eval_embeddings.py`, `eval_router.py`, `eval_final.py`. This uses many Gemini calls; if the free limit ends, run it again the next day and it continues |
| Save the conversations in `chat_log.jsonl` | `SAVE_CHATS=1` in `.env` |

The key is only in `.env` (or in Secrets), and Git ignores it. Never write it in the code. Questions are sent to Google;
on the free plan Google may use them to improve its products.

## What is inside

| Path | What it is |
|---|---|
| `src/router.py` | the router: one rule, then Jev (with the OpenCode Go plan) or one LLM call |
| `src/retrieval.py` | the search methods and the six strategies |
| `src/pipeline.py` | the complete system, built with LangGraph |
| `app.py`, `src/route_view.py` | the chat, and the diagram next to it: the way of every question, and what went in and out of each box |
| `src/gemini.py` | all the calls to Gemini, with waiting and cost |
| `src/load_docs.py`, `load_framework.py`, `get_properties.py`, `chunking.py` | download the documentation and cut it into chunks |
| `src/embedder.py` | embeddings: a small free model on the processor, or a bigger one with the OpenCode Go plan |
| `app.py` | the Streamlit page |
| `evaluation/`, `results/` | the measurements; `run_evaluation.bat` repeats them |
| `questions/` | the test questions |
| `DECISIONS.md` | every decision with its reason |
| `tests/` | run with `python -m pytest` |

The data in `data/` comes from the Spring documentation (Apache License 2.0, see `data/NOTICE.md`).
The answers come from the [Spring Boot](https://docs.spring.io/spring-boot/index.html) and
[Spring Framework](https://docs.spring.io/spring-framework/reference/index.html) documentation.
This project is not connected to the Spring team.
