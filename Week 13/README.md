# Week 13 Task

A small load test against a target I control, and the report on it. Part 1 (the prediction) is in [PREDICTION.md](PREDICTION.md). Part 2 (the run) and the SIS 4 report follow below.

The modified target (variant B) reaches its knee at about 90 users and 83 req/s. The requirement for 80 users passes in 3 out of 3 runs, with p95 at 220-240 ms against a 300 ms limit. At 100 users it fails (p95 390 ms). The limit is the shared pool of 5 workers: the target itself used about 5 % of a CPU core. `/search` makes up 10 % of the requests but takes 34 % of the worker time.

## 1. How to reproduce

```bash
python -m venv .venv
.venv\Scripts\activate            # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt

python run_levels.py A B          # every load level of both variants, ~21 min
python make_table.py              # rebuilds results/<variant>/table.md from the CSVs
python make_charts.py             # draws Screenshots/chart-*.png from the same CSVs
python run_levels.py B --levels 80 --out B_repeat2   # repeat one level into its own folder
```

`run_levels.py` treats every level the same way. It starts a fresh `target.py`, runs Locust headless, waits 15 s after all users have spawned, resets the statistics, and then measures for 90 s. When the level ends it stops both processes, so nothing is left running. Port 8000 has to be free before you start.

The interactive version is the same as in class (use `python` instead of `python3` on Windows):

```bash
python target.py                                        # terminal 1 (variant B by default)
locust -f locustfile.py --host http://127.0.0.1:8000    # terminal 2, open http://localhost:8089
# variant A: set WORK_VIEW=0.05 for the target and MIX=7,3,0 for Locust
```

### Files

| File | What it is |
|---|---|
| [target.py](target.py) | the target, every number is set through environment variables |
| [locustfile.py](locustfile.py) | workload: mix, think time, warm-up reset |
| [run_levels.py](run_levels.py) | runs all levels headless, writes raw CSV and CPU samples |
| [make_table.py](make_table.py) | builds the tables below from the CSVs, it copies values and never averages them |
| [make_charts.py](make_charts.py) | draws charts from the same CSVs |
| [PREDICTION.md](PREDICTION.md) | the prediction, written before the first run |
| `results/<variant>/u<N>_stats.csv` | Locust final stats per level, the source of every number here |
| `results/<variant>/u<N>_stats_history.csv` | per-second history |
| `results/<variant>/u<N>_cpu.json` | CPU of the target, Locust and the whole machine, sampled every 1 s |
| `results/<variant>/u<N>_locust.log` | Locust console output |
| [results/env.txt](results/env.txt) | machine description |

### Test conditions

| | |
|---|---|
| Machine | AMD Ryzen 7 4800H (8 cores / 16 threads), 31.4 GiB RAM, Windows 11 (10.0.26300) |
| Software | Python 3.13.12, Locust 2.48.0, `http.server.ThreadingHTTPServer` |
| Topology | target and Locust on the same laptop, over 127.0.0.1, a single Locust process |
| Data | in-memory, the handler returns a fixed ~40-byte JSON body, no database |
| Load profile | closed model: N users, think time uniform 0.5-1.5 s (mean 1.0 s) |
| Duration | per level: spawn, then 15 s warm-up (discarded), then 90 s measured |
| Date | 2026-12-06. Main runs 15:39-16:01, repeat runs 16:01-16:07 (+05:00) |
| Background | other desktop apps were open, whole-machine CPU averaged 9-20 % during the runs |

## 2. The target and what I changed

The class `target.py` is a `ThreadingHTTPServer` in which a `Semaphore(5)` lets only 5 requests "work" at a time, and the work is a `time.sleep(0.05)`.

My changes:

1. A new, deliberately slow endpoint `GET /search`, and a separate service time for each endpoint: `/items` 50 ms, `/items/<id>` 30 ms, `/search` 200 ms.
2. All endpoints still share the same 5 workers, so a slow request takes a worker away from the fast ones.
3. Every parameter comes from an environment variable (`WORKERS`, `WORK_LIST`, `WORK_VIEW`, `WORK_SEARCH`, `PORT`), so the class version runs from the same file.
4. An unknown path gets a 404 straight away, without taking a worker.

| Variant | Workers | `/items` | `/items/<id>` | `/search` | Mix list / view / search |
|---|---|---|---|---|---|
| A: class baseline | 5 | 50 ms | 50 ms | (not used) | 70 / 30 / 0 |
| B: my target | 5 | 50 ms | 30 ms | 200 ms | 60 / 30 / 10 |

## 3. Workload model

Variant B mixes 60 % `GET /items` (the list), 30 % `GET /items/42` (one item) and 10 % `GET /search?q=widget`. Think time is uniform between 0.5 and 1.5 s, mean 1.0 s. I kept the class value so the two variants can be compared.

I assumed the mix, because I have no analytics. It follows the usual browsing pattern: people open the list most often, a single item less often, and search least often. Search is also the most expensive operation.

The model is closed: each virtual user waits for the answer, thinks, and only then sends the next request. This shapes how the results look above the knee (see §7).

## 4. Performance requirement

> With 80 concurrent users on the 60/30/10 list/view/search mix: p95 under 300 ms, p99 under 500 ms,
> error rate under 1 %, sustained for 90 s, on one laptop (Ryzen 7 4800H, 32 GB, Windows 11), target and Locust on localhost,
> with in-memory data (no database, fixed ~40-byte JSON response).

I fixed the thresholds before the runs. They are also in PREDICTION.md.

## 5. Prediction (written before the run)

The full reasoning is in [PREDICTION.md](PREDICTION.md), written at about 15:34. Every run came after it: a short smoke test with an 8 s window at 15:36 (thrown away), then the first real level at 15:39:04.

| | Variant A | Variant B |
|---|---|---|
| Server capacity `c / S` | 5 / 0.050 = 100 req/s | 5 / 0.059 = 84.7 req/s |
| Per user `1 / (Z + S)` | 1 / 1.05 = 0.95 req/s | 1 / 1.059 = 0.94 req/s |
| Users at the knee | ≈ 105 | ≈ 90 |
| Requirement at 80 users | n/a | passes, narrowly on p95 (p95 ≈ 250-300, p99 ≈ 350-450) |

For B the mean service time is `0.6·50 + 0.3·30 + 0.1·200 = 59 ms`.

## 6. Results

`make_table.py` copies every number from the `Aggregated` row of the level's `u<N>_stats.csv`, or from an endpoint's own row. No percentile is averaged across runs, levels or endpoints. n is the number of requests in the 90 s window. Tail percentiles from small samples (for example `/search` at 20 users, n = 166) are rough.

Three columns are easy to confuse:
- Offered load is `users / (Z + S_mean)`, the rate the users would send if nothing queued.
- Throughput is what the server actually completed (Locust `Requests/s`).
- Little is `throughput × (mean W + Z)`. It should come back to the user count, and it does, within 1 % at every level, which shows the measurements are consistent. The mean appears only here, because Little's Law is about means.

### Variant A: class baseline (theoretical capacity 100 req/s)

| Users | Offered load (req/s) | Throughput (req/s) | n | p50 (ms) | p95 (ms) | p99 (ms) | mean (ms) | Error rate | Little | Locust CPU mean / max |
|---|---|---|---|---|---|---|---|---|---|---|
| 20 | 19.0 | 18.9 | 1728 | 52 | 53 | 54 | 52 | 0 % | 19.9 | 3 % / 15 % |
| 50 | 47.6 | 47.4 | 4319 | 52 | 62 | 76 | 53 | 0 % | 49.9 | 7 % / 21 % |
| 100 | 95.2 | 91.7 | 8388 | 76 | 130 | 160 | 81 | 0 % | 99.1 | 14 % / 33 % |
| 150 | 142.9 | 98.7 | 9017 | 520 | 580 | 630 | 517 | 0 % | 149.7 | 16 % / 34 % |
| 200 | 190.5 | 98.7 | 9018 | 1000 | 1100 | 1100 | 1018 | 0 % | 199.2 | 15 % / 47 % |

At 200 users the slowest request took 2085 ms and p99.9 was 2000 ms, so a few requests waited about twice the median (see §7.3).

### Variant B: my target (theoretical capacity 84.7 req/s)

| Users | Offered load (req/s) | Throughput (req/s) | n | p50 (ms) | p95 (ms) | p99 (ms) | mean (ms) | Error rate | Little | Locust CPU mean / max |
|---|---|---|---|---|---|---|---|---|---|---|
| 20 | 18.9 | 18.7 | 1711 | 52 | 200 | 200 | 61 | 0 % | 19.9 | 4 % / 20 % |
| 50 | 47.2 | 46.5 | 4252 | 52 | 200 | 220 | 64 | 0 % | 49.5 | 6 % / 38 % |
| 80 | 75.5 | 72.2 | 6604 | 76 | 240 | 320 | 101 | 0 % | 79.5 | 10 % / 35 % |
| 100 | 94.4 | 82.6 | 7554 | 190 | 390 | 470 | 204 | 0 % | 99.4 | 14 % / 44 % |
| 150 | 141.6 | 83.8 | 7652 | 790 | 1000 | 1100 | 790 | 0 % | 150.0 | 14 % / 40 % |
| 200 | 188.9 | 83.3 | 7610 | 1400 | 1600 | 1700 | 1399 | 0 % | 199.9 | 14 % / 35 % |

Repeat runs at the requirement level, 80 users. These are three separate runs, listed side by side and not averaged:

| Run | Throughput (req/s) | n | p50 (ms) | p95 (ms) | p99 (ms) | mean (ms) | Error rate |
|---|---|---|---|---|---|---|---|
| 1 (`results/B`) | 72.2 | 6604 | 76 | 240 | 320 | 101 | 0 % |
| 2 (`results/B_repeat2`) | 72.2 | 6596 | 74 | 240 | 320 | 101 | 0 % |
| 3 (`results/B_repeat3`) | 73.1 | 6685 | 61 | 220 | 280 | 86 | 0 % |

Variant B per endpoint, each row taken from that endpoint's own line in the CSV:

| Users | Endpoint | n | p50 | p95 | p99 | mean |
|---|---|---|---|---|---|---|
| 20 | GET /items | 1030 | 52 | 53 | 54 | 52 |
| 20 | GET /items/[id] | 515 | 32 | 33 | 34 | 32 |
| 20 | GET /search | 166 | 201 | 201 | 201 | 202 |
| 80 | GET /items | 3895 | 74 | 190 | 250 | 92 |
| 80 | GET /items/[id] | 2009 | 51 | 170 | 220 | 70 |
| 80 | GET /search | 700 | 220 | 350 | 390 | 241 |
| 100 | GET /items | 4572 | 190 | 350 | 450 | 196 |
| 100 | GET /items/[id] | 2216 | 160 | 320 | 430 | 172 |
| 100 | GET /search | 766 | 330 | 500 | 590 | 341 |
| 200 | GET /items | 4479 | 1400 | 1600 | 1700 | 1390 |
| 200 | GET /items/[id] | 2347 | 1400 | 1600 | 1700 | 1369 |
| 200 | GET /search | 784 | 1500 | 1700 | 1800 | 1538 |

All levels, with CPU columns: [results/A/table.md](results/A/table.md), [results/B/table.md](results/B/table.md).

Locust rounds response times above 100 ms to two significant digits before it computes percentiles (1018 becomes 1000, 1234 becomes 1200). That is why B shows an aggregate p95 of "200" although no `/search` request took less than 201 ms. Differences below about 10 ms in the 100-999 ms range, and below about 100 ms above 1 s, fall inside this rounding.

### 6.1 Charts

`make_charts.py` draws these from the same CSVs as the tables above.

![Throughput vs users](Screenshots/chart-throughput.png)

![Percentiles vs users](Screenshots/chart-latency-percentiles.png)

![Variant B per endpoint](Screenshots/chart-B-endpoints.png)

### 6.2 Locust web UI (interactive run, Part 2)

I ran the Part 2 steps a second time through the web UI (http://localhost:8089), one step per minute. A script drove the UI: START for the first step, then EDIT and UPDATE for each next one. This session is only an illustration. The tables above come from the headless runs, so the UI values differ a little.

In the Charts tab, look for the moment the RPS line stops following the staircase of users while the response time line starts to climb.

Variant A, 16:17-16:23. Reading off the chart, RPS goes ≈ 19 → 47 → 92 → 99 → 99 while users go 20 → 50 → 100 → 150 → 200. The last two steps add users and no throughput.

![Variant A, Charts tab](Screenshots/A-charts.png)

Variant B, 16:23-16:30. From the 100-user step on, RPS levels off at about 83-87 while response time keeps stepping up.

![Variant B, Charts tab](Screenshots/B-charts.png)

The Statistics screenshots, one per step, come from a second UI session (16:31-16:44). At each step the script waited for the spawn plus 15 s, pressed RESET so the table covers this step only, waited 45 s and took the screenshot. Each table therefore covers about 45 s at steady load, and its response times are rounded the same way as in the CSVs. I took the Charts screenshots from the first session, which had no RESET presses, because every RESET shows up in the Charts tab as a false dip to zero.

At the requirement level the two sources agree roughly. The UI shows B at 80 users with p95 = 240 ms and p99 = 330 ms (n = 3457, about 45 s), and the headless runs gave 220-240 and 280-320 ms (n ≈ 6600, 90 s). The sample sizes differ, so I do not combine them.

Some cells show long decimals (e.g. `201.4086…`). That is how the Locust UI prints them. I cropped the screenshots but did not edit them.

#### Variant A: Statistics per step

Step 1, 20 users:

![Variant A, 20 users](Screenshots/A-step1-u20-statistics.png)

Step 2, 50 users:

![Variant A, 50 users](Screenshots/A-step2-u50-statistics.png)

Step 3, 100 users:

![Variant A, 100 users](Screenshots/A-step3-u100-statistics.png)

Step 4, 150 users:

![Variant A, 150 users](Screenshots/A-step4-u150-statistics.png)

Step 5, 200 users:

![Variant A, 200 users](Screenshots/A-step5-u200-statistics.png)

#### Variant B: Statistics per step

Step 1, 20 users:

![Variant B, 20 users](Screenshots/B-step1-u20-statistics.png)

Step 2, 50 users:

![Variant B, 50 users](Screenshots/B-step2-u50-statistics.png)

Step 3, 80 users (the requirement level):

![Variant B, 80 users](Screenshots/B-step3-u80-statistics.png)

Step 4, 100 users:

![Variant B, 100 users](Screenshots/B-step4-u100-statistics.png)

Step 5, 150 users:

![Variant B, 150 users](Screenshots/B-step5-u150-statistics.png)

Step 6, 200 users:

![Variant B, 200 users](Screenshots/B-step6-u200-statistics.png)

## 7. Reading the results

### 7.1 Where the knee is

Variant A: about 104 users. Up to 50 users throughput follows the offered load (47.4 against 47.6 req/s) and p50 stays at 52 ms. At 100 users the curve is already bending: throughput is 91.7 against an offered 95.2, and p50 has risen from 52 to 76 ms. From 150 to 200 users throughput stays flat at 98.7 req/s while p50 goes from 520 to 1000 ms. The two asymptotes meet at `X_max / per-user rate = 98.7 / (18.9 / 20) ≈ 104 users`. With only one measured level on each side, "between 100 and 150, about 104 by the asymptotes" is as precise as this data allows.

Variant B: about 90 users. At 80 users throughput is 72.2 against an offered 75.5, and p50 is already 76 ms (61-76 across the 3 runs). At 100 users throughput is 82.6 against an offered 94.4. At 150 and 200 users it stays flat at 83.8 and 83.3 req/s while p50 goes from 790 to 1400 ms. The asymptotes meet at `83.8 / (18.75 / 20) ≈ 89 users`, or about 90 in round numbers.

### 7.2 Prediction against measurement

| | Predicted | Measured | Gap |
|---|---|---|---|
| A capacity | 100 req/s | 98.7 req/s (plateau) | −1.3 % |
| A per user | 0.95 req/s | 0.945 (18.9 / 20) | ≈ 0 |
| A knee | ≈ 105 users | ≈ 104 users | ≈ 0 |
| A p50 at 100 / 150 / 200 users | 60-100 / ~500 / ~1000 ms | 76 / 520 / 1000 ms | within the prediction |
| A p95 above the knee | 1.5-2× p50 | 1.1× p50 (580/520, 1100/1000) | wrong (see 7.3) |
| B capacity | 84.7 req/s | 83.3-83.8 req/s (plateau) | −1.1 to −1.7 % |
| B knee | ≈ 90 users | ≈ 90 users | ≈ 0 |
| B p50 at 100 / 150 / 200 users | ~200 / ~750 / ~1350 ms | 190 / 790 / 1400 ms | +5 % at 150, +4 % at 200 (I used 84.7 instead of the measured 83.x) |
| B aggregate p95 never below ~200 ms | yes | 200 at 20 users | right |
| B fast endpoints slow down with `/search` | yes | `/items` p50 52 → 190 ms at 100 users | right |
| B requirement at 80 users | pass, narrowly: p95 250-300, p99 350-450 | pass: p95 220-240, p99 280-320 | p95 and p99 came out better than predicted |

With the measured capacity in the closed-system bound `W = N / X − Z`, the B medians above the knee match: `150 / 83.8 − 1 = 0.79 s` (measured 790 ms) and `200 / 83.3 − 1 = 1.40 s` (measured 1400 ms). The whole gap in the medians comes from the gap in capacity, so the model itself held.

### 7.3 Where the prediction was wrong, and why

I expected p95 to drift away from the median above the knee, to 1.5-2× of it, and the class handout says the same. That did not happen: in A at 200 users p50 = 1000 and p95 = p99 = 1100 ms. The closed model explains it. Above the knee the server always runs exactly 5 requests, and the number waiting stays roughly constant at about `N − X·Z − 5` (≈ 95 at 200 users). Every request joins a queue of about the same length and waits about the same time. The spread did grow in absolute terms (p99 − p50 went from 2 ms at 20 users to 110 ms at 150 users), but it stayed small relative to the median. The "p95/p99 separating dramatically" picture belongs to an open model, where requests keep arriving however slow the server is and the queue has no ceiling.

The unfairness I predicted did show up, though only at p99.9: at 200 users max = 2085 ms and p99.9 = 2000 ms, about 2× the median. The likely cause is CPython's `threading.Semaphore`. A newly arrived thread can grab a free slot before the woken waiter, and the waiter then goes back to the end of the queue for a second full round. The data fits this explanation, but I did not prove it.

On the requirement I expected p95 of 250-300 ms at 80 users and got 220-240. Utilisation at 80 users was 72.2 / 83.5 ≈ 86 %, a little below the 89 % I assumed, and near the knee queueing reacts strongly to a few percent of utilisation. The same sensitivity shows between runs: run 3 has p50 61 ms, runs 1-2 have 74-76 ms. The requirement passes in all three, but the median at 80 users moves from run to run.

### 7.4 Why the measured capacity is a little below the theoretical one

Throughput levels off at 98.7 req/s instead of 100, so one request really holds a worker for `5 / 98.7 = 50.66 ms` instead of 50.00 ms, about 0.7 ms extra. In B the plateau is 1.1-1.7 % below the theoretical value. I see four sources for the extra time:

1. HTTP work while the worker is held. `target.py` writes the response (status line, headers, body, socket writes) inside `with gate:`, so that time counts as service time. Parsing the request happens outside the gate: it costs no capacity, but it adds to the 52 ms seen at low load.
2. Slot hand-off and thread scheduling. When a worker releases the semaphore, the woken thread still has to get the GIL and be scheduled, and during that gap the slot is free but unused. At about 100 requests/s the gap is paid about 100 times per second.
3. `time.sleep` overshoot. The fastest `/items` response was 51.2-51.6 ms against a 50 ms sleep, depending on the level. A sleep never returns early and sometimes returns a little late.
4. The load generator on the same machine. I measured it, and it is not the main cause here. Locust averaged at most 16 % of one core at any level (peak sample 47 %), whole-machine CPU was 9-20 %, and Locust never printed its "CPU usage above 90 %" warning, so at about 100 req/s it had plenty of headroom. The target itself used about 5 % of a core, which leaves the 5 workers as the bottleneck. Co-location would matter at higher request rates, and it adds noise, as did the other desktop apps that were running.

The Little column comes back within 1 % of the user count at every level. Think time and response time behave as modelled and the measurements are consistent, so the missing capacity comes from service time.

At 100 users (A) the offered load is 95.2 req/s and the throughput only 91.7. The server did not refuse any work: in a closed model, a slower server makes every user send less often, `X = N / (Z + W) = 100 / (1 + 0.081) ≈ 92.5`. It also means a closed-model test hides overload. Real users who arrive regardless of response time would build a queue that keeps growing.

## 8. Requirement verdict

| Criterion | Limit | Run 1 | Run 2 | Run 3 | Verdict |
|---|---|---|---|---|---|
| p95, 80 users, 60/30/10 | < 300 ms | 240 | 240 | 220 | pass |
| p99 | < 500 ms | 320 | 320 | 280 | pass |
| Error rate | < 1 % | 0 % | 0 % | 0 % | pass |
| Sustained | 90 s | 90 s | 90 s | 90 s | pass |

The requirement passes at 80 users and fails at 100 users, where p95 is 390 ms (p99, at 470 ms, is still under its limit). The margin is small: the knee is at about 90 users, about 12 % more users than the requirement covers.

Per endpoint the picture is worse. At 80 users `/search` alone has p95 = 350 ms, and the aggregate passes only because 90 % of requests are fast. A per-operation requirement would already fail `/search` at 80 users.

## 9. Conclusion

The knee of my target is at about 90 concurrent users and 83 req/s (class baseline: about 104 users and 98.7 req/s). Adding 10 % of 200 ms requests cut capacity by about 15 % and slowed every endpoint by about the same amount, because all requests wait in one queue for the same 5 workers. At 100 users the queue wait is about 140 ms for `/items` (190 − 50), about 130 ms for `/items/[id]` (160 − 30) and about 130 ms for `/search` (330 − 200). `/search` is 10 % of the requests but `0.1 × 200 / 59 ≈ 34 %` of the worker time.

If this were a real system, I would look at these next, in this order:

1. Why `/search` takes 200 ms. I would profile it for a bad query plan, a missing index or a missing cache. This would help most: at 50 ms, `/search` would bring the mean service time down to 44 ms and capacity up to `5 / 0.044 ≈ 113 req/s`.
2. A separate pool for `/search` (a bulkhead), so list and view stop queueing behind it. Then I would re-test against a per-endpoint requirement, since the aggregate p95 hides that `/search` is already over 300 ms at 80 users.
3. What the 5 workers stand for in a real system: DB connections, a thread pool, a downstream rate limit. Here the target used about 5 % of a core, so adding workers would be cheap, but a real system is limited by whatever its workers wait on.
4. A sharper measurement: levels at 85, 90, 95 and 110 users to pin the knee, 3 or more repeats at every level (not only at 80), Locust on a separate machine, and an open-model test (constant arrival rate) to see the queue growth that real traffic would cause above the knee.

### Limitations

- Only the 80-user level of B ran more than once, so I know the run-to-run variance only there: p50 varied 61-76 ms.
- The laptop was not isolated: desktop apps were running, and I did not control power or thermal state.
- The target is a toy: `sleep` instead of real work, no database, a 40-byte response.
- Locust's percentiles are approximate because of the rounding described in §6.
