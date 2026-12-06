# Prediction (written before any measurement)

I wrote this file before the first load test, at about 15:34 on 2026-12-06. The first real level started at 15:39.

The only tool is Little's Law, `L = λ × W` (concurrency = throughput × response time). In a closed system with think time it becomes `N = X × (W + Z)`.

Symbols:
- `S`: service time of one request (the `time.sleep` inside the semaphore)
- `c`: number of workers (semaphore size)
- `Z`: think time. Locust `between(0.5, 1.5)` averages 1.0 s
- `X`: throughput (req/s), `N`: number of virtual users, `W`: response time

## Variant A: baseline (the class `target.py`, unchanged numbers)

`WORKERS = 5`, `WORK_SECONDS = 0.05` for every endpoint. Mix 70 % `GET /items`, 30 % `GET /items/[id]`.

| Quantity | Formula | Prediction |
|---|---|---|
| Server capacity | `c / S = 5 / 0.05` | 100 req/s |
| Per user (low load) | `1 / (Z + S) = 1 / 1.05` | 0.95 req/s |
| Users at the knee | `100 / 0.95` | ≈ 105 users |

What I expect at each step. Above the knee I use the closed-system bound `W = N / X_max − Z`:

| Users | Expected req/s | Expected median | Reasoning |
|---|---|---|---|
| 20 | ≈ 19 | ≈ 50 ms | far below the knee, no queueing |
| 50 | ≈ 48 | ≈ 50 ms | utilisation ≈ 48 %, little queueing |
| 100 | ≈ 93-95 | ≈ 60-100 ms | utilisation ≈ 95 %, random think times make bursts queue |
| 150 | ≈ 100 (flat) | ≈ 500 ms | `150/100 − 1.0 = 0.5 s` |
| 200 | ≈ 100 (flat) | ≈ 1000 ms | `200/100 − 1.0 = 1.0 s` |

Above the knee, response time should grow linearly with the number of users. The handout says "without limit", but Locust is a closed system: each user waits for its answer before sending the next request, so the queue can never hold more than N requests.

`threading.Semaphore` does not hand out slots strictly in FIFO order: a thread that has just arrived can take a free slot before a woken one. So above the knee I expect p95 at about 1.5-2× the median, with p99 further out.

I expect the measured capacity to land slightly below 100 req/s, around 90-97. Where it gets lost: HTTP parsing overhead outside the semaphore, GIL and thread wake-up latency, `time.sleep` overshooting on Windows, and Locust competing for CPU on the same laptop.

## Variant B: my modified target (for SIS 4)

I added a deliberately slow endpoint, `GET /search` (200 ms). All endpoints share the same 5 workers.

| Endpoint | Service time `S` | Share of the mix |
|---|---|---|
| `GET /items` | 50 ms | 60 % |
| `GET /items/[id]` | 30 ms | 30 % |
| `GET /search` | 200 ms | 10 % |

Mean service time: `0.6·0.05 + 0.3·0.03 + 0.1·0.20 = 0.059 s`.

| Quantity | Formula | Prediction |
|---|---|---|
| Server capacity | `5 / 0.059` | ≈ 85 req/s |
| Per user (low load) | `1 / (1.0 + 0.059)` | ≈ 0.94 req/s |
| Users at the knee | `85 / 0.94` | ≈ 90 users |

| Users | Expected req/s | Expected aggregate median | Reasoning |
|---|---|---|---|
| 20 | ≈ 19 | ≈ 50 ms | no queueing, median falls on a `/items` request |
| 50 | ≈ 47 | ≈ 50 ms | utilisation ≈ 55 % |
| 80 | ≈ 75 | ≈ 60-80 ms | utilisation ≈ 89 %, queueing starts |
| 100 | ≈ 85 (flat) | ≈ 200 ms | `100/85 − 1 = 0.18 s` mean |
| 150 | ≈ 85 (flat) | ≈ 750 ms | `150/85 − 1 = 0.76 s` |
| 200 | ≈ 85 (flat) | ≈ 1350 ms | `200/85 − 1 = 1.35 s` |

Because the pool is shared, a `/search` request holds a worker 4-7× longer than a fast one. Above the knee the fast endpoints should slow down too, by the same queue wait: I expect `W(/items) ≈ queue wait + 50 ms` and `W(/search) ≈ queue wait + 200 ms`.

10 % of requests are `/search` at ≥ 200 ms, so the aggregate p95 can never drop below about 200 ms, even at low load. The slow endpoint sets the aggregate p95.

## Requirement and my bet on it

> With 80 concurrent users on the 60/30/10 list/view/search mix: p95 under 300 ms, p99 under 500 ms,
> error rate under 1 %, sustained for 90 s, on one laptop (Ryzen 7 4800H 8C/16T, 32 GB RAM, Windows 11), target and Locust on localhost,
> with in-memory data (no database, the handler returns a fixed JSON body).

My bet: 80 users is just below the knee (≈ 89 % utilisation). The requirement passes, narrowly on p95: I expect p95 ≈ 250-300 ms, p99 ≈ 350-450 ms and 0 % errors. At 100 users it fails.
