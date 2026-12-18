# Ace Tech Hub answer quality review

On 18 December 2026, the local mock assistant passed 80 of 80 automated answer-quality checks after changes to retrieval, answer handling and evaluation expectations.

| Category | Passed |
|---|---:|
| Conversation | 15 |
| Course catalog | 15 |
| Course duration and format | 15 |
| Course price | 20 |
| Missing information | 15 |

## Changes

- Broadened catalog retrieval to include entries that do not repeat the word "courses".
- Improved handling of quoted prices, installment questions and course descriptions.
- Required evidence for requested details such as scholarships and discounts.
- Corrected PRICE-009 to check the requested Graphic Design fee instead of the entire catalog. PRICE-019 and PRICE-020 now expect abstention for unsupported discount and price-change claims.
- Updated the runner to check citation-bearing answers consistently when no required terms are listed.
- Updated TIME-006 from four to five months after checking the [public Ace Tech Hub homepage](https://acetechhub.com.ng/), which displayed five months for Graphic Design.

The final results are in 'evals/results/ace_tech_hub_answer_quality_verified_20261218.jsonl'. Earlier runs remain available for comparison. The improvement includes changes to expectations, so the counts do not measure model improvement alone. Automated term checks do not establish overall accuracy. Other evaluation categories were outside this answer-quality run.
