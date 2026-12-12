"""Compare the app's ranking with your own hand ranking.

Run from the project root:
    python evaluation/run_eval.py                                   # uses evaluation/data
    python evaluation/run_eval.py --data evaluation/sample --delay 4

Data layout (see evaluation/README.md):
    <data>/jobs/<job>.txt        job descriptions
    <data>/resumes/<file>        resumes (.pdf or .txt)
    <data>/labels.csv            job,resume,human_rank   (1 = best, ties allowed)
"""
import argparse
import csv
import hashlib
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from evaluation.metrics import bootstrap_ci, pair_outcomes, spearman, top1_hit  # noqa: E402

EVAL_DIR = Path(__file__).resolve().parent
CACHE_PATH = EVAL_DIR / "scores_cache.json"
RESULTS_DIR = EVAL_DIR / "results"

try:
    # Changing utils/ats.py (prompt, rubric) automatically invalidates cached ATS scores
    ATS_VERSION = hashlib.sha256((ROOT / "utils" / "ats.py").read_bytes()).hexdigest()[:12]
except OSError:
    ATS_VERSION = "unknown"


def load_text(path):
    path = Path(path)
    if path.suffix.lower() == ".pdf":
        from utils.pdf_extraction import extract_text
        with open(path, "rb") as f:
            text = extract_text(f)
    else:
        text = path.read_text(encoding="utf-8")
    if not text.strip():
        raise ValueError(f"{path.name} is empty")
    return text

def load_cache():
    if CACHE_PATH.exists():
        try:
            return json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        except ValueError:
            return {}
    return {}


def get_ats(text, jd, cache, delay):
    from utils.ats import complete_candidate_analysis

    key = hashlib.sha256(f"{ATS_VERSION}\x00{text}\x00{jd}".encode("utf-8")).hexdigest()
    if key in cache:
        return cache[key]

    analysis = complete_candidate_analysis(text, jd)
    if analysis.get("error"):
        print(f"   ! Gemini failed: {analysis['error']}")
        return None

    cache[key] = float(analysis["ats"]["score"])
    CACHE_PATH.write_text(json.dumps(cache), encoding="utf-8")
    if delay:
        time.sleep(delay)
    return cache[key]


def collect(data_dir, delay):
    from utils.embeddings import calculate_semantic_similarity

    with open(data_dir / "labels.csv", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        sys.exit("labels.csv is empty.")

    cache, jds, records = load_cache(), {}, []

    for n, row in enumerate(rows, 1):
        job = Path(row["job"].strip()).stem
        resume = row["resume"].strip()
        label = f"[{n}/{len(rows)}] {job} / {resume}"
        try:
            human_rank = float(row["human_rank"])
            if job not in jds:
                jds[job] = load_text(data_dir / "jobs" / f"{job}.txt")
            text = load_text(data_dir / "resumes" / resume)
        except (OSError, ValueError, KeyError) as e:
            print(f"{label}: skipped ({e})")
            continue

        print(label)
        ats = get_ats(text, jds[job], cache, delay)
        if ats is None:
            continue
        semantic = float(calculate_semantic_similarity(text, jds[job]))
        records.append({"job": job, "resume": resume, "human_rank": human_rank,
                        "ats": ats, "semantic": semantic})
    return records


def evaluate(by_job, w_ats, w_sem):
    spearmans, outcomes, hits = [], [], []
    for recs in by_job.values():
        human = [r["human_rank"] for r in recs]
        scores = [w_ats * r["ats"] + w_sem * r["semantic"] for r in recs]
        spearmans.append(spearman([-h for h in human], scores))
        outcomes += pair_outcomes(human, scores)
        hits.append(top1_hit(human, scores))
    valid = [s for s in spearmans if not np.isnan(s)]
    return {
        "spearman": float(np.mean(valid)) if valid else float("nan"),
        "pairwise": float(np.mean(outcomes)) if outcomes else float("nan"),
        "top1": float(np.mean(hits)),
        "pairs": len(outcomes),
        "outcomes": outcomes,
    }


def fmt(x, pct=False):
    if x != x:           # NaN
        return "n/a"
    return f"{x * 100:.0f}%" if pct else f"{x:.2f}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", default=str(EVAL_DIR / "data"))
    parser.add_argument("--delay", type=float, default=0.0,
                        help="seconds to wait after each Gemini call (rate limits)")
    args = parser.parse_args()
    data_dir = Path(args.data)

    from config import ATS_WEIGHT, SEMANTIC_WEIGHT

    records = collect(data_dir, args.delay)

    by_job = defaultdict(list)
    for r in records:
        by_job[r["job"]].append(r)
    by_job = {j: rs for j, rs in by_job.items() if len(rs) >= 2}
    if not by_job:
        sys.exit("Need at least 2 scored resumes for one job. Check labels.csv and the files.")

    n_resumes = sum(len(v) for v in by_job.values())

    variants = [
        ("ATS only", 1.0, 0.0),
        ("Semantic only", 0.0, 1.0),
        (f"Current mix ({ATS_WEIGHT:.0%} ATS / {SEMANTIC_WEIGHT:.0%} semantic)", ATS_WEIGHT, SEMANTIC_WEIGHT),
    ]
    results = [(name, evaluate(by_job, wa, ws)) for name, wa, ws in variants]
    sweep = []
    for w in np.round(np.arange(0, 1.01, 0.1), 1):
        sweep.append((float(w), evaluate(by_job, float(w), float(1 - w))))

    mix = results[2][1]
    lo, hi = bootstrap_ci(mix["outcomes"])

    lines = [
        "# Evaluation summary", "",
        f"{n_resumes} resumes across {len(by_job)} job description(s); "
        f"{mix['pairs']} human-ordered pairs.", "",
        "| Version | Spearman (mean) | Pairwise agreement | Top-1 hit |",
        "|---|---|---|---|",
    ]
    for name, m in results:
        lines.append(f"| {name} | {fmt(m['spearman'])} | {fmt(m['pairwise'], True)} | {fmt(m['top1'], True)} |")

    lines += ["", "## ATS weight sweep (semantic weight = 1 - ATS weight)", "",
              "| ATS weight | Spearman | Pairwise agreement |", "|---|---|---|"]
    for w, m in sweep:
        lines.append(f"| {w:.1f} | {fmt(m['spearman'])} | {fmt(m['pairwise'], True)} |")

    valid_sweep = [(w, m) for w, m in sweep if m["pairwise"] == m["pairwise"]]
    best_w, best_m = max(valid_sweep, key=lambda x: x[1]["pairwise"])
    lines += ["", f"Best pairwise agreement in the sweep: ATS weight {best_w:.1f} "
              f"({fmt(best_m['pairwise'], True)}).", "",
              f"Pairwise agreement of the current mix: {fmt(mix['pairwise'], True)} "
              f"(approx. 95% interval {fmt(lo, True)} to {fmt(hi, True)}).", "",
              "## README sentence (check it against the table before using)", "",
              f"> On {n_resumes} hand-ranked resumes across {len(by_job)} job description(s), the combined score "
              f"matched my ordering on {fmt(mix['pairwise'], True)} of pairs "
              f"(ATS only: {fmt(results[0][1]['pairwise'], True)}, semantic only: {fmt(results[1][1]['pairwise'], True)}).", "",
              "## How to read this", "",
              "- Pairwise agreement: 50% is a coin flip, 100% is a perfect match with your ordering.",
              "- With few pairs the interval is wide. Differences smaller than the interval are not meaningful.",
              "- The weight sweep is tuned on the same data it is measured on, so treat the best weight as a hint, "
              "not as a proven setting."]
    summary = "\n".join(lines)

    RESULTS_DIR.mkdir(exist_ok=True)
    (RESULTS_DIR / "summary.md").write_text(summary, encoding="utf-8")
    with open(RESULTS_DIR / "per_resume.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["job", "resume", "human_rank", "ats", "semantic"])
        w.writeheader()
        w.writerows(records)

    print("\n" + summary)
    print(f"\nSaved: {RESULTS_DIR / 'summary.md'} and {RESULTS_DIR / 'per_resume.csv'}")


if __name__ == "__main__":
    main()