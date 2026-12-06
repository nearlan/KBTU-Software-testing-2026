### Variant A: class baseline: 5 workers, 50 ms everywhere, mix 70/30/0

Theoretical capacity `5 / 50.0 ms` = **100.0 req/s**. Measured window per level: 90 s after 15 s warm-up.

| Users | Offered load (req/s) | Throughput (req/s) | n requests | p50 (ms) | p95 (ms) | p99 (ms) | mean (ms) | Error rate | Little: X·(W+Z) | Locust CPU mean / max | Target CPU mean |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 20 | 19.0 | 18.9 | 1728 | 52 | 53 | 54 | 52 | 0.00% (0) | 19.9 | 3% / 15% | 1% |
| 50 | 47.6 | 47.4 | 4319 | 52 | 62 | 76 | 53 | 0.00% (0) | 49.9 | 7% / 21% | 2% |
| 100 | 95.2 | 91.7 | 8388 | 76 | 130 | 160 | 81 | 0.00% (0) | 99.1 | 14% / 33% | 4% |
| 150 | 142.9 | 98.7 | 9017 | 520 | 580 | 630 | 517 | 0.00% (0) | 149.7 | 16% / 34% | 5% |
| 200 | 190.5 | 98.7 | 9018 | 1000 | 1100 | 1100 | 1018 | 0.00% (0) | 199.2 | 15% / 47% | 5% |

Per endpoint (each value copied from that endpoint's own row):

| Users | Endpoint | n | p50 (ms) | p95 (ms) | p99 (ms) | mean (ms) | failures |
|---|---|---|---|---|---|---|---|
| 20 | GET /items | 1194 | 52 | 53 | 54 | 52 | 0 |
| 20 | GET /items/[id] | 534 | 52 | 53 | 54 | 52 | 0 |
| 50 | GET /items | 3091 | 52 | 62 | 76 | 53 | 0 |
| 50 | GET /items/[id] | 1228 | 52 | 63 | 77 | 54 | 0 |
| 100 | GET /items | 5841 | 76 | 130 | 160 | 81 | 0 |
| 100 | GET /items/[id] | 2547 | 76 | 130 | 160 | 81 | 0 |
| 150 | GET /items | 6372 | 520 | 590 | 630 | 517 | 0 |
| 150 | GET /items/[id] | 2645 | 520 | 580 | 630 | 517 | 0 |
| 200 | GET /items | 6300 | 1000 | 1100 | 1100 | 1020 | 0 |
| 200 | GET /items/[id] | 2718 | 1000 | 1100 | 1100 | 1016 | 0 |

Notes: offered load = `users / (Z + S_mean)`, the request rate the users would generate if nothing queued. Little column = `throughput × (mean W + Z)`; it should come back close to the user count. Locust rounds response times above 100 ms to 2 significant digits when it builds percentiles (e.g. 1234 ms is stored as 1200), so percentiles are approximate. CPU % is of one logical core (100 % = one core busy).
