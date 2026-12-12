"""Per-job breakdown and the biggest disagreements. Run after run_eval.py:
    python evaluation/per_job.py
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from config import ATS_WEIGHT, SEMANTIC_WEIGHT  # noqa: E402
from evaluation.metrics import pair_outcomes  # noqa: E402

CSV_PATH = Path(__file__).resolve().parent / "results" / "per_resume.csv"


def mean(values):
    return sum(values) / len(values) if values else float("nan")


def pct(x):
    return "n/a" if x != x else f"{x * 100:.0f}%"


def score(r, w_ats, w_sem):
    return w_ats * r["ats"] + w_sem * r["sem"]


def main():
    if not CSV_PATH.exists():
        sys.exit("Run evaluation/run_eval.py first.")

    by_job = {}
    with open(CSV_PATH, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            by_job.setdefault(r["job"], []).append({
                "resume": r["resume"], "human": float(r["human_rank"]),
                "ats": float(r["ats"]), "sem": float(r["semantic"]),
            })

    variants = [("Mix", ATS_WEIGHT, SEMANTIC_WEIGHT), ("ATS only", 1.0, 0.0), ("Semantic", 0.0, 1.0)]
    pooled = {name: [] for name, _, _ in variants}

    print("\nPer-job pairwise agreement with your ranking (50% = coin flip)\n")
    print(f"{'Job':<22}{'Resumes':>8}{'Pairs':>7}" + "".join(f"{n:>10}" for n, _, _ in variants))
    for job, recs in by_job.items():
        human = [r["human"] for r in recs]
        per = {}
        for name, wa, ws in variants:
            per[name] = pair_outcomes(human, [score(r, wa, ws) for r in recs])
            pooled[name] += per[name]
        print(f"{job:<22}{len(recs):>8}{len(per['Mix']):>7}" + "".join(f"{pct(mean(per[n])):>10}" for n, _, _ in variants))
    n_resumes = sum(len(v) for v in by_job.values())
    print(f"{'ALL JOBS':<22}{n_resumes:>8}{len(pooled['Mix']):>7}" + "".join(f"{pct(mean(pooled[n])):>10}" for n, _, _ in variants))

    misses = []
    for job, recs in by_job.items():
        for a in recs:
            for b in recs:
                if a["human"] < b["human"]:                     # you rank a above b
                    sa, sb = score(a, ATS_WEIGHT, SEMANTIC_WEIGHT), score(b, ATS_WEIGHT, SEMANTIC_WEIGHT)
                    if sa < sb:                                 # the app ranks b above a
                        misses.append((sb - sa, job, a, b))
    misses.sort(key=lambda m: m[0], reverse=True)

    print("\nWhere the app disagrees with you (current mix), biggest gaps first\n")
    if not misses:
        print("None. The app agreed with every pair you ordered.")
    for gap, job, a, b in misses[:10]:
        print(f"{job}: you ranked {a['resume']} (#{a['human']:g}) above {b['resume']} (#{b['human']:g}); "
              f"the app put {b['resume']} ahead by {gap:.1f} points")
    print("\nThese pairs are where to look first: read both resumes and ask why the app was fooled.")


if __name__ == "__main__":
    main()
