# Evaluation summary

15 resumes across 3 job description(s); 30 human-ordered pairs.

| Version | Spearman (mean) | Pairwise agreement | Top-1 hit |
|---|---|---|---|
| ATS only | 0.92 | 92% | 100% |
| Semantic only | 0.30 | 63% | 0% |
| Current mix (80% ATS / 20% semantic) | 0.90 | 90% | 100% |

## ATS weight sweep (semantic weight = 1 - ATS weight)

| ATS weight | Spearman | Pairwise agreement |
|---|---|---|
| 0.0 | 0.30 | 63% |
| 0.1 | 0.30 | 63% |
| 0.2 | 0.53 | 73% |
| 0.3 | 0.67 | 77% |
| 0.4 | 0.87 | 87% |
| 0.5 | 0.90 | 90% |
| 0.6 | 0.90 | 90% |
| 0.7 | 0.90 | 90% |
| 0.8 | 0.90 | 90% |
| 0.9 | 0.90 | 90% |
| 1.0 | 0.92 | 92% |

Best pairwise agreement in the sweep: ATS weight 1.0 (92%).

Pairwise agreement of the current mix: 90% (approx. 95% interval 80% to 100%).

## README sentence (check it against the table before using)

> On 15 hand-ranked resumes across 3 job description(s), the combined score matched my ordering on 90% of pairs (ATS only: 92%, semantic only: 63%).

## How to read this

- Pairwise agreement: 50% is a coin flip, 100% is a perfect match with your ordering.
- With few pairs the interval is wide. Differences smaller than the interval are not meaningful.
- The weight sweep is tuned on the same data it is measured on, so treat the best weight as a hint, not as a proven setting.