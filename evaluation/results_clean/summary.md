# Evaluation summary

5 resumes across 1 job description(s); 10 human-ordered pairs.

| Version | Spearman (mean) | Pairwise agreement | Top-1 hit |
|---|---|---|---|
| ATS only | 0.90 | 90% | 100% |
| Semantic only | -0.30 | 40% | 0% |
| Current mix (80% ATS / 20% semantic) | 0.90 | 90% | 100% |

## ATS weight sweep (semantic weight = 1 - ATS weight)

| ATS weight | Spearman | Pairwise agreement |
|---|---|---|
| 0.0 | -0.30 | 40% |
| 0.1 | -0.30 | 40% |
| 0.2 | -0.30 | 40% |
| 0.3 | -0.10 | 50% |
| 0.4 | 0.30 | 60% |
| 0.5 | 0.30 | 60% |
| 0.6 | 0.90 | 90% |
| 0.7 | 0.90 | 90% |
| 0.8 | 0.90 | 90% |
| 0.9 | 0.90 | 90% |
| 1.0 | 0.90 | 90% |

Best pairwise agreement in the sweep: ATS weight 0.6 (90%).

Pairwise agreement of the current mix: 90% (approx. 95% interval 70% to 100%).

## README sentence (check it against the table before using)

> On 5 hand-ranked resumes across 1 job description(s), the combined score matched my ordering on 90% of pairs (ATS only: 90%, semantic only: 40%).

## How to read this

- Pairwise agreement: 50% is a coin flip, 100% is a perfect match with your ordering.
- With few pairs the interval is wide. Differences smaller than the interval are not meaningful.
- The weight sweep is tuned on the same data it is measured on, so treat the best weight as a hint, not as a proven setting.