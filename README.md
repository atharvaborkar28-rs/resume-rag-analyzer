# Resume RAG Analyzer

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

## How it works

```
PDF resumes ──► text extraction ──► chunking ──► embeddings ──► FAISS index (one per resume)
                                        │
Job description ────────────────────────┼──► Gemini analysis (ATS score, skill gap, advice)
                                        └──► semantic matching (MiniLM)
                                                   │
                              overall = 0.6 × ATS + 0.4 × semantic ──► ranking ──► results, chat, PDF
```

### Scoring

**Overall score = 60% ATS + 40% semantic.** The weights are set in `config.py`.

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
- **The semantic score is coarse.** It separates relevant from unrelated resumes well, but only weakly separates strong candidates from each other. Its range was calibrated on a handful of sample resumes, not a labelled dataset.
- **Scanned PDFs are not supported.** There is no OCR, so image-only resumes are rejected.
- **Names in non-Latin scripts do not appear in the PDF report.**
- **Privacy.** Resume and job description text is sent to the Gemini API to produce the analysis. Do not upload real candidates' data unless that is acceptable for your use.

## Roadmap

- [x] Login, upload, job analysis, ranking, skill gap, improvements
- [x] RAG chat with per-candidate retrieval
- [x] PDF report and CSV export
- [ ] Screening history saved per user
- [ ] Evaluation against hand-labelled resumes to tune the score weights
- [ ] OCR for scanned resumes