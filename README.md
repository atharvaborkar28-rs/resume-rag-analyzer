# Resume RAG Analyzer

[![tests](https://github.com/atharvaborkar28-rs/resume-rag-analyzer/actions/workflows/tests.yml/badge.svg)](https://github.com/atharvaborkar28-rs/resume-rag-analyzer/actions/workflows/tests.yml)

AI-assisted resume screening. Upload 1–5 resumes, paste a job description, and get an explainable ranking, a skill-gap breakdown, improvement suggestions, a chat assistant that answers from each resume, and a downloadable PDF report.

Built with **Streamlit, LangChain, FAISS, Hugging Face embeddings (all-MiniLM-L6-v2) and the Gemini API**.

![Results page](docs/screenshots/results.png)

## Features

- Login with salted password hashing (scrypt)
- Upload up to 5 PDF resumes, with checks for size, duplicates and scanned files
- Job description analysis (required skills, experience, education, keywords)
- Candidate ranking with an ATS score, a semantic score and an overall score
- Per-candidate skill gap, matched and missing keywords, and resume improvement suggestions
- RAG chat assistant: answers come only from the selected candidate's resume
- PDF report per candidate and CSV export of the ranking

| Dashboard | Skills | Chat |
|---|---|---|
| ![Dashboard](docs/screenshots/dashboard.png) | ![Skills](docs/screenshots/skills.png) | ![Chat](docs/screenshots/chat.png) |

## Evaluation

I measured how often the app orders a pair of resumes the same way a person would. For each job description I ranked 5 synthetic resumes by hand and counted the share of pairs the app puts in the same order. 50% is a coin flip.

**How the labels were made.** The resumes are fictional. They cover typical cases: a strong match, a junior with relevant projects, an experienced person from another field, a resume that words the same skills differently, and a resume that only lists keywords. I ranked them with a written rubric: (1) real, demonstrated experience in the role's skills comes first, with numbers above vague claims; (2) then a junior whose projects or internship match the requirements; (3) then an experienced person from another field; (4) a bare keyword list with no supporting evidence comes last. The labels were refined during development, and for the last set they were drafted with AI assistance and reviewed by me, so they are not an independent blind ranking.

| Set | Resumes | Pairs | Combined (80/20) | ATS only | Semantic only |
|---|---|---|---|---|---|
| Development: Data Analyst, Business Analyst, ML Engineer | 15 | 30 | 90% | 92% | 63% |
| Fresh test: Data Engineer (no tuning on it) | 5 | 10 | 80% | 85% | 40% |

- The Gemini-based ATS score does most of the work. The embedding-based semantic score is weak on its own, so it has a 20% weight and acts mainly as a tie-breaker.
- The weights and the prompt were tuned on the development set only. A prompt rule meant to discount skills listed without evidence made no difference and was removed.
- The ATS score comes from an LLM, so it varies a little between runs and model versions. The model is the `gemini-flash-lite-latest` alias, which Google can move to a newer version over time. After I moved from the retired google-generativeai package to google-genai, the same data scored 93% -> 90% (development) and 90% -> 80% (fresh test), one pair each, with the embedding-based numbers unchanged. Read every figure as plus or minus one pair.
- The samples are small. Ten pairs support "indicative", not "conclusive": the plausible range for 9 of 10 is roughly 70% to 100%.
- **Known failure:** a resume that only lists the right keywords can outrank an experienced candidate from a different field. It happened in 3 of the 4 roles tested (Data Analyst, Business Analyst, Data Engineer). The skill-gap table shows resume evidence per requirement, so a reviewer can spot such a resume.

Raw scores are in `evaluation/results_dev` and `evaluation/results_clean`. To reproduce, run `python evaluation/run_eval.py` (development set) or `python evaluation/run_eval.py --data evaluation/clean`, then `python evaluation/per_job.py`. ATS scores come from Gemini, so a re-run can differ by a few points.

## How it works

```
PDF resumes ──► text extraction ──► chunking ──► embeddings ──► FAISS index (one per resume)
                                        │
Job description ────────────────────────┼──► Gemini analysis (ATS score, skill gap, advice)
                                        └──► semantic matching (MiniLM)
                                                   │
                              overall = 0.8 × ATS + 0.2 × semantic ──► ranking ──► results, chat, PDF
```

### Scoring

**Overall score = 80% ATS + 20% semantic.** The weights are set in `config.py` and were chosen after testing (see Evaluation).

- **ATS score (0–100):** Gemini compares each resume with the job description and scores it with a fixed rubric: 50 points for required skills demonstrated, 25 for relevance of experience and projects, 15 for education fit and 10 for preferred skills. Temperature is 0 and results are cached, so the same resume and job description give the same score. Requirements with alternatives (such as "Power BI or Tableau") count as met if one is shown.
- **Semantic score (0–100):** the job description and each resume are split into chunks and embedded. For every job description chunk, the best-matching resume chunk is found by cosine similarity, and these are averaged. The result is rescaled from a calibrated range (about 0.20 to 0.75 raw similarity) to 0–100. Chunking avoids the 256-token limit of MiniLM, which would otherwise ignore most of a long document.
- **Explainability:** every result shows the ATS and semantic scores separately, plus strengths, matched and missing keywords, and a requirement-by-requirement table with evidence from the resume.

### RAG assistant

Each resume has its own FAISS index, so answers can never mix candidates. The assistant retrieves the most relevant chunks and Gemini answers only from them. If the answer isn't in the resume, it says so. Follow-up questions use the earlier conversation, and each candidate has a separate chat history.

## Setup

1. Create and activate a virtual environment.
2. Install the requirements:
   ```bash
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and fill in:

   | Variable | Purpose |
   |---|---|
   | `GOOGLE_API_KEY` | Your Gemini API key |
   | `ADMIN_PASSWORD` | Password for the `admin` account, used when the database is first created |
   | `SHOW_DEMO_LOGIN` | `true` shows the demo hint on the login page, `false` hides it |

4. Run the app:
   ```bash
   streamlit run app.py
   ```
   The first screening is slower because the embedding model loads once.

## Project structure

```
app.py                  navigation, theme, sidebar, logout
config.py               models, chunking, score weights
pages/
  login.py              sign in
  dashboard.py          upload and process resumes
  job_analysis.py       analyze the job description
  results.py            ranking, details, chat, report
utils/
  ats.py                Gemini analysis, scoring rubric, caching
  embeddings.py         MiniLM embeddings, FAISS, semantic score
  rag.py                retrieval and answers
  candidate_ranking.py  name extraction and ranking
  pdf_extraction.py     PDF text extraction
  chunking.py           text chunking
  pdf_report.py         PDF report
  auth.py, db.py        users and SQLite storage
  ui.py                 shared UI helpers
tests/                  unit tests
```

## Tests

```bash
pip install pytest
pytest
```

## Limitations

- **Decision support only.** Scores come from an AI model and an embedding model. They should help a person review candidates and never replace a human decision. Resumes can contain unfair signals, and names are not used for scoring.
- **ATS scores come from an LLM.** Temperature 0 and caching make them repeatable, but close scores (a few points apart) should not be read as a real difference.
- **Keyword-stuffed resumes can rank too high.** A resume that only lists the right skills can outrank an experienced candidate from a different field (see Evaluation).
- **The semantic score is coarse.** It separates relevant from unrelated resumes well, but only weakly separates strong candidates from each other. Its range was calibrated on a handful of sample resumes, not a labelled dataset.
- **Scanned PDFs are not supported.** There is no OCR, so image-only resumes are rejected.
- **Names in non-Latin scripts do not appear in the PDF report.**
- **Privacy.** Resume and job description text is sent to the Gemini API to produce the analysis. Do not upload real candidates' data unless that is acceptable for your use.

## Roadmap

- [x] Login, upload, job analysis, ranking, skill gap, improvements
- [x] RAG chat with per-candidate retrieval
- [x] PDF report and CSV export
- [x] Screening history saved per user
- [x] Evaluation on hand-ranked resumes (see Evaluation)
- [ ] OCR for scanned resumes
- [ ] Experience-aware scoring: flag candidates below the stated minimum experience (needs its own labelled test)
- [ ] A check that discounts skills listed without supporting work