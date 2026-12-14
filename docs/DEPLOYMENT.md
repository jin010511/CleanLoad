# Putting it into a district: data contract, footprint, money, stop rules

Everything here is what a district IT officer and a waste-department manager would ask before a
pilot. It is deliberately concrete: the two CSVs in this document are the only input CleanLoad
needs, and `tools/import_city.py` validates them before anything is promised.

## 1. What the district has to have

| Data | Where it already lives | Minimum for a pilot |
|---|---|---|
| Stop master list (id, name, type, bin capacity, coordinates or route order) | asset register / route sheet | all stops in the pilot zone |
| Collection log (stop, date, kg) | truck on-board scale or weighbridge ticket | 12 months, or 40+ weeks |
| Rejection records (load, reason, contamination %) | MRF / pre-sort station slips | 12 months — this is the target and the baseline |
| Audit result (contamination %, top contaminant) | **new**: driver's 3-tap checklist | one per stop every 2–5 weeks |
| Cost (fuel, driver hours, gate fees) | finance | monthly totals |
| Overflow / illegal-dumping complaints | district call centre | weekly counts |

The audit is the only new data. Everything else is already collected for reporting.

## 2. Data contract

Two files, UTF-8 CSV, header row required. Extra columns are ignored, so a district can hand over
its export unchanged as long as these exist. `python -m tools.import_city --check <dir>` prints
`OK`/`FAIL` with the line number of the first problem.

### `stops.csv`

| Column | Type | Rule |
|---|---|---|
| `stop_id` | text | unique; matches `audits.csv` |
| `name` | text | free text, used in the UI and exports |
| `type` | text | `apartment`, `commercial`, `school`, `market`, `clinic` (unknown types warn) |
| `zone` | integer | collection zone / route group |
| `x`, `y` | number | metres in a local plane, or any consistent CRS |
| `capacity_kg` | number | > 0 |
| `base_rate_kg_day` | number | ≥ 0, average generation |

### `audits.csv`

| Column | Type | Rule |
|---|---|---|
| `stop_id` | text | must exist in `stops.csv` (unknown ids are skipped with a warning) |
| `week` | integer | ≥ 1, week number of the record period |
| `contamination` | number | 0–1 share of the sampled bin's weight |
| `fill_ratio` | number | 0–1.4, bin fill at the visit |
| `top_contaminant` | text | optional, e.g. `음식물`, `비닐류` — used in the audit queue |

Not covered by the contract, on purpose: personal data, vehicle telematics, camera images.

### What the check does, and what it will not do

`python -m tools.import_city --check <dir>` fails on: missing file, missing column, a duplicate
`stop_id`, a non-numeric value (it names the column and the line), `capacity_kg ≤ 0`, a
contamination value outside 0–1, a week below 1, an empty audit log.
It warns, without failing, on: unknown stop types, audit rows for unknown stops (skipped), stops
with no audit at all (they start from the model prior — that is the cold-start path), fewer than
40 distinct weeks (the time split needs the last 14 held out), and stops with fewer than three
audits.

## 3. Training and running it on that district

```bash
python -m tools.import_city --check /data/guro-district          # validate, no promises yet
python -m tools.import_city --train /data/guro-district          # writes model.json, metrics.json
python -c "from cleanload import sim; print(sim.compare_ensemble(10, base_dir='/data/guro-district'))"
python -m cleanload.cli serve                                    # dashboard
```

Held-out AUC on the district's own last 14 weeks is the first gate (≥ 0.75). If the district's
contamination is uniform, the model has nothing to separate and the honest answer is "this is not
the tool for you" — the check will show it as a flat precision@top-10% figure.

## 4. Integration with what dispatch already uses

| Direction | Format | How |
|---|---|---|
| Plan out | `GET /api/export/plan.csv` or the dashboard button | one row per stop: `day, route_id, facility, stop_order, stop_id, name, type, fill_kg, risk` — imports into any route sheet or dispatch importer |
| Audit queue out | `GET /api/export/audit-queue.csv` | `rank, stop_id, name, type, risk, weeks_since_audit, last_contamination, top_reason` — paste into a field-work app |
| Plan in | JSON `GET /api/plan` | same content for a system that prefers JSON |
| Health | `GET /healthz` | `{"ok": true}` for monitoring |

The files carry a UTF-8 BOM so Excel opens Korean names correctly, which is what actually happens
in a district office.

**Daily rhythm.** 05:30 plan generated from last night's audit upload → 06:00 dispatcher reviews
two routes → 06:30 trucks leave with the sheet → audit results uploaded during the round → weekly
retrain (under a second).

## 5. Footprint and data handling

- Python 3.11+, `numpy`, `flask`, `pytest`. No GPU, no database, no message queue, no cloud
  account, no external API call at runtime.
- Runs on one office PC or a 1 vCPU container; the 12-week simulation takes about a second.
- Two CSVs in, two CSVs out, plus `model.json` (13 weights) and `metrics.json`. The model is a
  file: it can be versioned, inspected and rolled back by the district itself.
- Data stays inside the district's network. There is **no** personal data in the contract — no
  addresses of individuals, no vehicle tracking, no images. Photo-based audit capture is on the
  roadmap, and it would need an on-device blur policy for faces and plates before it ships.

## 6. What it costs

| Item | Cost |
|---|---|
| Software | none to run; single-file model, no licence fees |
| Hardware | none (a PC that already exists) |
| Setup | ~1 analyst-week to map the export onto the contract and train the first model |
| Integration | ~1 day with the dispatch vendor for the CSV import |
| Drivers | 2 minutes per stop for the 3-tap audit, inside the existing stop time |
| Recurring | weekly retrain (seconds), threshold review each quarter |
| Saving (simulated district, 12 weeks) | **₩5.72M** — ₩6,447 per collected tonne, ₩238 per resident per quarter |

What it changes on the street: which stops travel together, and which load tips at the pre-sort
line instead of the MRF. No new bins, no new trucks, no new staff.

## 7. Stop rules

The pilot has four gates and each one can end it (`docs/PILOT.md`). The week-8 gate matters most:

> rejected tonnage down ≥ 30% versus the control zone **and** recycling rate not lower.

`docs/ROBUSTNESS.md` shows why: in an all-apartment district the first half passes and the second
fails, and the right answer there is to stop rather than to keep separating. The most likely
failure mode is a district where contamination is spread evenly, so there is nothing to separate.

## 8. Failure modes

| Failure | What it looks like | Mitigation |
|---|---|---|
| Audit log is sparse | few stops with ≥3 audits; risk scores flatten | run the audit queue first for 4 weeks; the queue is useful on its own |
| Dispatch cannot import CSV | vendor lock | the plan is also JSON; the sheet is printable |
| Drivers skip the audit | audit coverage drops | 3 taps inside the stop time, and the queue shows which stops are overdue |
| Pre-sort line overloaded | pre-sort tonnage above its daily capacity | the risk threshold caps it; sweep on the district's own log |
| Contamination is uniform | precision@top-10% near the base rate | stop rule: do not separate loads; report it as a finding |
