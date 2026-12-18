# Ace Tech Hub sample review

Ten answers from the 80-case local mock run were checked against the public [Ace Tech Hub homepage](https://acetechhub.com.ng/). The five factual answers cited that page. The conversational and unsupported answers appropriately had no citations.

| Case | Review |
|---|---|
| CAT-001 | All nine listed course names match the course section. The citation points to the homepage containing the list. |
| PRICE-001 | Web Development is listed at ₦200,000 per course. |
| PRICE-009 | Graphic Design is listed at ₦180,000 per course. The answer excludes unrelated fees. |
| TIME-002 | Python Programming is listed as six weeks. |
| TIME-015 | Data Science mentions real Nigerian datasets in its description. |
| CHAT-001 | The greeting responds naturally without making a factual claim. |
| CHAT-015 | The farewell is appropriate and needs no source. |
| ABS-001 | The reviewed page does not establish the exact next-cohort date. The answer abstains. |
| ABS-002 | The reviewed page does not guarantee employment. The answer abstains. |
| PRICE-020 | The reviewed page does not establish a recent fee change. The answer abstains. |

The citation links to the homepage, which contains the course section. A link directly to that section could make verification easier.

## Response times

The local evaluation runner recorded elapsed time for 80 answer requests. Median latency was 20.5 ms, the 95th percentile was 35 ms, and the maximum was 62 ms. The 95th percentile uses the nearest-rank method.

These measurements include local request and runner overhead. They cover the mock answer-testing route under sequential use. They do not establish public widget latency, concurrent capacity or hosted performance. The mock does not make paid model calls.

## Next steps

Add scheduled source freshness checks and test the refresh workflow locally. Repeat the answer-quality run after source changes. Conversation memory remains deferred. Nestuge, live email and Entra configuration await the required access.
