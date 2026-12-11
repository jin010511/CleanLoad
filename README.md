# CleanLoad

**Contamination-aware collection routing: keep clean recyclables clean, and prove it in tons.**

A city collects recyclables. One bin in a load is full of food waste and plastic bags; the
whole truck is rejected at the sorting facility and goes to landfill. CleanLoad forecasts
which stops will arrive contaminated, routes clean and risky stops to *different* facilities,
and turns every collection into an audit the district can act on.

Built for **Arbiter Hacks V1 — Theme Track: Rethinking Waste**.

![Today's plan](docs/plan-map.png)

---

## Run it

```bash
pip install -r requirements.txt
python tools/generate_data.py      # 240-stop district + 52 weeks of audits (seeded)
python tools/train.py              # trains the risk model, writes data/metrics.json
python -m cleanload.cli simulate   # 12-week A/B against today's practice
python -m cleanload.cli serve      # dashboard on http://localhost:5000
```

Tests (27, no network, ~2 s):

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
| Distance driven | 2,449.4 km | 2,325.6 km | −5.1% |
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
turned away at the gate**, with a quarter of the driver hours saved. The district is sized like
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
     │  MRF (82% rec.) │◄────────────────────────────────────│ pre-sort line (60% rec.)     │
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
  render_map.py      the map image in this README
web/                 dashboard (vanilla JS + canvas, no build step)
data/                stops, audits, model, metrics, results, sensitivity
docs/                assumptions, pilot protocol, demo script
tests/               27 tests: routing feasibility, model quality, API, accounting
```

API: `GET /api/overview`, `GET /api/plan`, `GET /api/audits`, `GET /api/stops`, `GET /healthz`.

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
- **Assumptions drive the economics.** Pre-sort recovery (60%), MRF recovery (82%), landfill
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
