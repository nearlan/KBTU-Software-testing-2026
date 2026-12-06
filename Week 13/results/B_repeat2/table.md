### Variant B_repeat2: modified: 5 workers, list 50 ms / view 30 ms / search 200 ms, mix 60/30/10

Theoretical capacity `5 / 59.0 ms` = **84.7 req/s**. Measured window per level: 90 s after 15 s warm-up.

| Users | Offered load (req/s) | Throughput (req/s) | n requests | p50 (ms) | p95 (ms) | p99 (ms) | mean (ms) | Error rate | Little: X·(W+Z) | Locust CPU mean / max | Target CPU mean |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 80 | 75.5 | 72.2 | 6596 | 74 | 240 | 320 | 101 | 0.00% (0) | 79.5 | 12% / 29% | 4% |

Per endpoint (each value copied from that endpoint's own row):

| Users | Endpoint | n | p50 (ms) | p95 (ms) | p99 (ms) | mean (ms) | failures |
|---|---|---|---|---|---|---|---|
| 80 | GET /items | 3971 | 73 | 200 | 270 | 92 | 0 |
| 80 | GET /items/[id] | 1940 | 51 | 170 | 260 | 71 | 0 |
| 80 | GET /search | 685 | 220 | 350 | 390 | 242 | 0 |

Notes: offered load = `users / (Z + S_mean)`, the request rate the users would generate if nothing queued. Little column = `throughput × (mean W + Z)`; it should come back close to the user count. Locust rounds response times above 100 ms to 2 significant digits when it builds percentiles (e.g. 1234 ms is stored as 1200), so percentiles are approximate. CPU % is of one logical core (100 % = one core busy).
