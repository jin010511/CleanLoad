# CleanLoad

**Contamination-aware collection routing: keep clean recyclables clean, and prove it in tons.**

A city collects recyclables. One bin in a load is full of food waste and plastic bags; the
whole truck is rejected at the sorting facility and goes to landfill. CleanLoad forecasts
which stops will arrive contaminated, routes clean and risky stops to *different* facilities,
and turns every collection into an audit the district can act on.

Built for **Arbiter Hacks V1 — Theme Track: Rethinking Waste**.

![Today's plan](docs/plan-map.png)

**The 60-second version.** A rejected load is landfilled whole, so one bad bin wastes a truck of
good recyclables. CleanLoad scores every stop from the district's own audit history, tips
contaminated stops at a pre-sort line instead of the MRF, and ranks the stops an auditor should
visit next. In a 12-week simulation of a 240-stop district, run ten times: **rejected loads 42 →
14, rejected tonnage −69%, recyclables actually recycled +19.7 t (+3.1%), driver hours −25%,
cost −13%** — the same trucks on the same roads. It is a simulation of a synthetic district, not
a field trial; every number is reproducible with `python -m cleanload.cli simulate`.
**Does it hold in other districts?** It pays in proportion to how concentrated contamination is:
−88% in a commercial downtown, not in an all-apartment new town — measured, with the gate that
would stop it (`docs/ROBUSTNESS.md`).

---

## Run it

```bash
pip install -r requirements.txt
python tools/generate_data.py      # 240-stop district + 52 weeks of audits (seeded)
python tools/train.py              # trains the risk model, writes data/metrics.json
python -m cleanload.cli simulate   # 12-week A/B against today's practice
python -m cleanload.cli serve      # dashboard on http://localhost:5000
```

Tests (39, no network, ~4 s; the demo video was recorded with 27):

```bash
python -m pytest -q
```

Everything runs on CPU in a few seconds on a laptop. No GPU, no cloud account, no external API.

**No install?** `docs/index.html` is a single-file build of the dashboard with the simulation
payload embedded — open it in any browser. If GitHub Pages is enabled on this repository
(Settings → Pages → branch `main`, folder `/docs`), it is served at
`https://jin010511.github.io/CleanLoad/`.

Repository: <https://github.com/jin010511/CleanLoad>

---

## The waste problem we targeted

**Recycling loads are rejected because of contamination, and a rejected load is landfilled
even though most of it was recyclable.** In a mixed weekly round, a handful of chronic
offenders — a market with food waste in the paper bin, a commercial strip that treats the
recycling bin as a general-waste bin — raise a truck's average contamination above the
facility's acceptance limit, so the whole load is turned away. The city pays twice: once to
collect it and again to landfill it, and the recyclable tonnage is lost. CleanLoad attacks
that specific failure: it predicts contamination per stop *before* the truck leaves, keeps
risky stops out of clean loads, sends them to a pre-sort line, and gives the district a ranked
audit queue so the same stops stop being a problem.

## How we measure whether it worked

Three load-level and tonnage-level numbers, all produced by the simulation in this repository
and all measurable in a real pilot without new hardware:

1. **Loads rejected at the facility** — count and tonnage per month (today: ~42 of 320 loads,
   117 t over 12 weeks in the simulated district; CleanLoad: ~14 loads, 36 t).
2. **Recycling rate** — recycled tonnage ÷ collected tonnage (71.3% → 74.3%, +3.0 points).
3. **Cost per collected tonne** — fuel, driver hours and landfill gate fees (₩48.2k → ₩42.3k/t).

In a field pilot the same three numbers come from the facility's own weighbridge tickets and
rejection slips, which cities already keep. Success = fewer rejected loads at equal or lower
cost per tonne, with no increase in overflow complaints. The 12-week protocol is in
[`docs/PILOT.md`](docs/PILOT.md).

---

## Results — 12 weeks, 240 stops, same trucks

Mean of **ten independent runs** (seeds 1–10); each run is a full 12-week simulation of the same
district. The spread across runs is in the last section of the table and in
[`docs/ASSUMPTIONS.md`](docs/ASSUMPTIONS.md#sensitivity).

| Metric | Fixed weekly round | CleanLoad | Change |
|---|---:|---:|---:|
| Stops visited | 2,880 | 1,697 | −41.1% |
| Distance driven | 2,449.4 km | 2,325.6 km | −5.0% |
| Driver hours | 321.1 h | 240.3 h | −25.2% |
| Collected | 896.3 t | 886.7 t | — |
| **Recycled** | **639.1 t** | **658.8 t** | **+3.1% (+19.7 t)** |
| **Rejected at facility** | **116.9 t (~42 loads)** | **36.1 t (~14 loads)** | **−69.0%** |
| Sent to pre-sort | 0 t | 227.6 t | — |
| Recycling rate | 71.3% | 74.3% | +3.0 pp |
| Cost (12 weeks) | ₩43.19M | ₩37.47M | −13.2% |
| CO₂ (12 weeks) | 135.9 t | 120.6 t | −11.2% |
| *Recycled gain, run to run* | — | +0.7% to +6.6% | 10 of 10 positive |
| *Rejected tonnage, run to run* | — | −56% to −81% | 10 of 10 better |

Why the recycling-rate gain is modest and real: CleanLoad sends 228 t to a pre-sort line that
recovers 65% instead of 0% (a rejected clean load) — but pre-sort recovers less than a clean
MRF load (82%), so the gains come from avoided rejections, not from moving everything to
pre-sort. Pushing the risk threshold too high throws that away; a sweep is in
[`docs/ASSUMPTIONS.md`](docs/ASSUMPTIONS.md#sensitivity).

Per district per quarter that is **~20 t more recyclables actually recycled and ~80 t less
turned away at the gate**, with a quarter of the driver hours saved.
In money, for this district (~24,000 residents): **₩5.72M less per 12 weeks** — about
₩6,400 per collected tonne, or ₩1,000 per resident per year — with no new bins, trucks or staff.
The software cost is an analyst-week to import the log and a day of dispatch integration
(`docs/DEPLOYMENT.md` §6). The district is sized like
a Korean pilot district (~24,000 residents); replicating it is a claim for a pilot, not a
result of this repository.

## How it works

```
                    ┌──────────────────────────── audit log (52 weeks) ───────────────────────────┐
                    │  stop · week · contamination % · fill % · rejected                         │
                    └───────────────────────────────────┬────────────────────────────────────────┘
                                                        │
                                        ┌───────────────▼────────────────┐
                                        │  risk model (L2 logistic)      │ 13 features, one JSON file,
                                        │  AUC 0.84 on held-out weeks    │ every score explainable
                                        └───────────────┬────────────────┘
                                                        │ p(contaminated next pickup)
              ┌─────────────────────────────────────────┴──────────────────────────────────┐
              │                                                                             │
   p < 0.80  │  clean load                                                      risky load │ p ≥ 0.80
              ▼                                                                             ▼
     ┌─────────────────┐   2-opt routes, capacity 3 t        ┌──────────────────────────────┐
     │  MRF (82% rec.) │◄────────────────────────────────────│ pre-sort line (65% rec.)     │
     └─────────────────┘                                     └──────────────────────────────┘
```

1. **Predict.** L2-regularised logistic regression over features a collection team already
   has: mean/last/σ of past contamination, weeks since the last audit, last fill ratio,
   rejection history, stop type, bin size, generation rate. Trained on weeks 1–38, tested on
   weeks 39–52 (strictly future weeks), **AUC 0.84**, precision@10% 0.98. The model drifts with
   the district (audits change behaviour), so it is retrained on a rolling window.
2. **Separate.** Stops above 0.80 predicted risk are lifted out of clean routes and batched to
   a pre-sort station; everything else stays a clean load. Two separate CVRPs, one road model,
   capacity and shift time shared with the baseline so the comparison is like for like.
3. **Prove.** Every kilogram in the headline table comes from the simulation: tonnage per load,
   contamination per load, facility recovery rates, kilometres, driver hours, landfill cost and
   CO₂. Change a parameter and the numbers move.

### Why a small model, not a gradient-boosted one

A city has to defend a route decision to a district council and to a contractor. The model is
13 weights in `data/model.json`; every score ships with its top contributions
(`/api/audits`), so an officer can see *why* a market is at 96% and argue with it. It also
retrains in under a second, which matters when the audit log changes weekly.

---

## Repository map

```
cleanload/
  features.py   shared feature builder (training and runtime, no leakage)
  model.py      logistic regression, AUC/precision/Brier metrics, explanations
  routing.py    capacity clustering, nearest-neighbour + 2-opt, clean/dirty split
  sim.py        the 12-week A/B simulator (baseline vs CleanLoad)
  service.py    cached API payloads, sample morning plan, audit queue
  api.py        Flask dashboard + JSON API
  cli.py        simulate / audit / serve
tools/
  generate_data.py   seeded synthetic district (parameters in the file)
  train.py           time-split training, writes metrics.json
  district_robustness.py  the same method on two other district shapes
  render_map.py      the map image in this README
web/                 dashboard (vanilla JS + canvas, no build step)
data/                stops, audits, model, metrics, results, sensitivity
docs/                assumptions, robustness, deployment/data contract, pilot protocol, demo script
tests/               39 tests: routing feasibility, model quality, API, accounting, CSV exports
```

API: `GET /api/overview`, `GET /api/plan`, `GET /api/audits`, `GET /api/stops`, `GET /healthz`,
plus the two exports a dispatch system actually consumes:
`GET /api/export/plan.csv` (one row per stop: truck, tip facility, fill, risk) and
`GET /api/export/audit-queue.csv` (ranked stops with the reasons behind each score).
Both are downloadable from the dashboard and carry a UTF-8 BOM so Excel opens them correctly.

---

## Does it generalize? Two other district shapes

One district can flatter a method. `tools/district_robustness.py` rebuilds the same generator at
two other shapes — a new-town district that is almost all apartment blocks, and an old downtown
of commercial streets and a traditional market — retrains a fresh model on each district's own
audit log, and reruns the same 12-week comparison (5 seeds each). Full tables, the threshold
sweep and the no-split ablation are in [`docs/ROBUSTNESS.md`](docs/ROBUSTNESS.md).

| District | Baseline recycling rate | With CleanLoad | Rejected loads | Rejected tonnage | Recyclables |
|---|---:|---:|---:|---:|---:|
| Mixed (headline, 10 runs) | 71.3% | 74.3% | 42 → 14 | −69.0% | **+3.1%** |
| New town, apartment-heavy (5 runs) | 76.0% | 74.3% | 27 → 22 | −25.8% | **−3.6%** |
| Old downtown, commercial + market (5 runs) | 53.3% | 72.4% | 100 → 13 | −87.6% | **+34.6%** |

The gain tracks how *concentrated* contamination is, not how much waste a district makes. In an
all-apartment district the bins are already clean (76% recycled), so the 19% of tonnage sent to
the pre-sort line (65% recovery) costs more recyclables than the rejections it avoids — and
CleanLoad's own week-8 gate would stop the pilot there. That is the honest boundary of the
method, and it is why the operating point is swept on the district's own log rather than
hard-coded.

## Why this matters in Korea

- Municipal solid waste (생활계폐기물) was **22.41 Mt in 2023**, and its recycling rate has been
  *falling*: **62.0% (2018) → 59.0% (2023)**, of which only 47.0 points are material recycling and
  12.0 points are energy recovery. The 2030 NDC target is 83%. — 국회예산정책처, 「순환경제
  활성화를 위한 자원순환 정책 평가」 (2025-07-29), from 환경부·한국환경공단, 「2023 전국 폐기물
  발생 및 처리 현황」 (2024-12-30).
- Korean facilities already police this **at the load**, not at the bin: Incheon's 남부권 광역
  생활자원회수센터 bans a vehicle carrying **5% or more mixed waste**, escalating from a warning
  to a 10-day ban to vehicle deregistration (인천일보, 2019-07-15). US MRFs commonly use 10% by
  weight (Rhode Island Resource Recovery, mixed-recycling acceptance criteria).
- CleanLoad's simulation assumes a **15% contamination limit**, i.e. *more tolerant* than the
  Korean rule above. A stricter real limit makes separation worth more, not less.
- What the same relative gain would mean at national scale, if it held: **3.1% of 22.41 Mt ≈ 0.69
  Mt a year** of recyclables that currently go to landfill with the load. That is an upper bound
  built on the national total and our simulated relative gain — the pilot is what turns it into a
  measurement.

---

## Deploying it in a real district

What a city already has: a collection log, weighbridge tickets, rejection slips, bin capacity
per stop, and drivers. CleanLoad needs exactly those as CSV — no sensors, no cameras, no new
vehicles.

1. **Week 0 — import.** One year of collection and rejection records, stop master list.
   `tools/train.py` trains the first model; the audit queue is usable on day one.
2. **Weeks 1–4 — shadow mode.** CleanLoad plans every morning; dispatchers run their normal
   round and compare. No change on the street, so no operational risk.
3. **Weeks 5–12 — split loads.** Clean and risky routes go to different facilities. Measure
   rejected tonnage, recycling rate and cost per tonne against the pilot's control zone.
4. **Week 13 — decide.** Keep, adjust the risk threshold, or stop. The threshold is one number
   in `sim.TICKET`, and the sweep in the docs shows what each setting costs.

Integration points: the routing plan exports as a stop sequence per truck (CSV/JSON), which
fits existing dispatch software; the audit queue exports to the district's field-work app.

---

## Honest limitations

- **The district is synthetic.** Stop-level collection and rejection data is not public, so the
  generator creates a 240-stop district with a documented Korean stop mix, generation rates and
  contamination behaviour. The *method* is real; the *numbers* are a simulation, not a field
  trial. `tools/generate_data.py` and `docs/ASSUMPTIONS.md` expose every parameter so the
  result can be challenged.
- **Assumptions drive the economics.** Pre-sort recovery (65%), MRF recovery (82%), landfill
  gate fee (₩130k/t) and CO₂ factors are documented with sources where public. They are the
  first thing a pilot should replace with measured values.
- **Contamination behaviour is modelled, not perceived.** In production the audit input would
  be a driver's 3-tap checklist or a photo, and the model would retrain on it weekly.
- **One district, one fleet.** Multi-depot and time-window constraints are not implemented yet.

## Roadmap

- Photo-based audit capture (driver photographs the bin, on-device classifier pre-fills the score).
- Contamination-aware *education*: the audit queue already ranks stops; next, route the
  outreach visit and measure the drop in the next audit.
- Multi-depot routing and time windows for commercial stops.
- LangChain/LlamaIndex-free by design: the decision path must stay auditable. A small LLM can
  draft the resident notice from the audit result, never the route.

---

## License

MIT — see [LICENSE](LICENSE). Copyright (c) 2026 JIN GYU KIM.

Data in `data/` is generated by `tools/generate_data.py` (seed 20261220) and carries the same
license.
