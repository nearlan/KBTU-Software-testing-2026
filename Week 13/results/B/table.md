### Variant B: modified: 5 workers, list 50 ms / view 30 ms / search 200 ms, mix 60/30/10

Theoretical capacity `5 / 59.0 ms` = **84.7 req/s**. Measured window per level: 90 s after 15 s warm-up.

| Users | Offered load (req/s) | Throughput (req/s) | n requests | p50 (ms) | p95 (ms) | p99 (ms) | mean (ms) | Error rate | Little: X·(W+Z) | Locust CPU mean / max | Target CPU mean |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 20 | 18.9 | 18.7 | 1711 | 52 | 200 | 200 | 61 | 0.00% (0) | 19.9 | 4% / 20% | 1% |
| 50 | 47.2 | 46.5 | 4252 | 52 | 200 | 220 | 64 | 0.00% (0) | 49.5 | 6% / 38% | 2% |
| 80 | 75.5 | 72.2 | 6604 | 76 | 240 | 320 | 101 | 0.00% (0) | 79.5 | 10% / 35% | 3% |
| 100 | 94.4 | 82.6 | 7554 | 190 | 390 | 470 | 204 | 0.00% (0) | 99.4 | 14% / 44% | 5% |
| 150 | 141.6 | 83.8 | 7652 | 790 | 1000 | 1100 | 790 | 0.00% (0) | 150.0 | 14% / 40% | 5% |
| 200 | 188.9 | 83.3 | 7610 | 1400 | 1600 | 1700 | 1399 | 0.00% (0) | 199.9 | 14% / 35% | 5% |

Per endpoint (each value copied from that endpoint's own row):

| Users | Endpoint | n | p50 (ms) | p95 (ms) | p99 (ms) | mean (ms) | failures |
|---|---|---|---|---|---|---|---|
| 20 | GET /items | 1030 | 52 | 53 | 54 | 52 | 0 |
| 20 | GET /items/[id] | 515 | 32 | 33 | 34 | 32 | 0 |
| 20 | GET /search | 166 | 201 | 201 | 201 | 202 | 0 |
| 50 | GET /items | 2568 | 52 | 76 | 100 | 56 | 0 |
| 50 | GET /items/[id] | 1272 | 32 | 55 | 82 | 36 | 0 |
| 50 | GET /search | 412 | 201 | 230 | 250 | 206 | 0 |
| 80 | GET /items | 3895 | 74 | 190 | 250 | 92 | 0 |
| 80 | GET /items/[id] | 2009 | 51 | 170 | 220 | 70 | 0 |
| 80 | GET /search | 700 | 220 | 350 | 390 | 241 | 0 |
| 100 | GET /items | 4572 | 190 | 350 | 450 | 196 | 0 |
| 100 | GET /items/[id] | 2216 | 160 | 320 | 430 | 172 | 0 |
| 100 | GET /search | 766 | 330 | 500 | 590 | 341 | 0 |
| 150 | GET /items | 4665 | 780 | 960 | 1100 | 782 | 0 |
| 150 | GET /items/[id] | 2231 | 760 | 940 | 1000 | 760 | 0 |
| 150 | GET /search | 756 | 930 | 1100 | 1200 | 928 | 0 |
| 200 | GET /items | 4479 | 1400 | 1600 | 1700 | 1390 | 0 |
| 200 | GET /items/[id] | 2347 | 1400 | 1600 | 1700 | 1369 | 0 |
| 200 | GET /search | 784 | 1500 | 1700 | 1800 | 1538 | 0 |

Notes: offered load = `users / (Z + S_mean)`, the request rate the users would generate if nothing queued. Little column = `throughput × (mean W + Z)`; it should come back close to the user count. Locust rounds response times above 100 ms to 2 significant digits when it builds percentiles (e.g. 1234 ms is stored as 1200), so percentiles are approximate. CPU % is of one logical core (100 % = one core busy).
