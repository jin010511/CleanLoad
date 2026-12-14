# Assumptions and parameters

Every number in the README is produced by code that reads the values below. If a pilot
measures something different, change it here and re-run — the result moves.

## 1. District

| Parameter | Value | Why |
|---|---|---|
| Area | 2,400 m × 2,000 m | similar footprint to a Korean pilot district (Sejong 5-1 is 2.74 km²) |
| Stops | 240 | 120 apartment complexes, 60 commercial, 20 schools, 20 markets, 20 clinics |
| Population equivalent | ~24,000 residents | 0.38 kg recyclables/person/day → 9.1 t/day |
| Bin capacity | apartment 900 kg, market 500, school 400, commercial 240, clinic 120 | Korean front-loading containers |
| Generation | 8–55 kg/day per stop, ×0.95–1.14 seasonal, ±15% daily noise | packaging waste peaks in December and January |
| Zones | 3 | fixed weekly round serves one zone per weekday |

## 2. Contamination

| Parameter | Value | Why |
|---|---|---|
| Base contamination | apartment 7.5%, commercial 13.5%, school 6%, market 16%, clinic 5% | commercial and market bins are where separation actually fails |
| Chronic offenders | 12% of stops at 2.0–3.2× base | a small share of stops drives most rejected loads |
| Behaviour drift | AR(1), φ = 0.90, σ = 0.26/week | tenants change, managers change, habits move |
| District campaign | weeks 30–38, ×0.82 | a separation campaign, so the model must adapt, not memorise |
| Audit noise | σ = 5.5 pp | one audit is a sample, not the truth |
| Overflow penalty | +3 pp above 95% fill | overflowing bins invite illegal dumping |
| MRF limit | 15% contamination | typical acceptance limit before a load is refused |
| Audit cadence | one audit per stop every 5 weeks (jittered) | what a district can actually afford |

## 3. Operations and economics

| Parameter | Value | Source / note |
|---|---|---|
| Truck capacity | 3,000 kg | 5 t class rear-loader, compactor derate |
| Road factor | 1.18 × straight line | street grid vs. crow-flies |
| Average speed | 25 km/h | includes lights and narrow alleys |
| Service time | 4 min/stop, 6 min per facility turn | driver, bins, photo audit |
| CleanLoad trigger | 85% of bin capacity | collects on demand instead of on a fixed weekday |
| Pre-sort batching | every 4 days or 3 t | keeps pre-sort trips full |
| MRF recovery | 82% of accepted tonnage | clean single-stream line |
| Pre-sort recovery | 65% of contaminated tonnage | manual + optical pre-sort of film, paper and rigid plastic; the 35% residue is landfilled |
| Rejected load | 0% recovered | the whole load is landfilled |
| Diesel truck | 1,100 ₩/km + 22,000 ₩/driver-hour | operating cost, not capital |
| Landfill gate fee | 130,000 ₩/t | Korean metropolitan disposal cost range |
| CO₂ | 0.90 kg/km driven, 520 kg/t landfilled | diesel + avoided methane from organics |

## 4. Model

| Item | Value |
|---|---|
| Features | 13 (history mean/last/σ, log audits, weeks since audit, last fill, rejection rate, 5 type dummies, capacity, log rate) |
| Target | contamination ≥ 15% at the next pickup |
| Split | train weeks 1–38, test weeks 39–52 (strictly future) |
| Regularisation | L2, λ = 0.05 |
| Held-out AUC | **0.836** |
| Precision @ top 10% | 0.984 |
| Brier / log-loss | 0.155 / 0.474 |

### Is the score calibrated, or just ranked?

A score an officer is asked to act on has to mean something, not only sort stops. On the held-out
weeks (39–52), by predicted-risk band (`data/metrics.json` → `calibration`):

| Predicted band | Stops | Mean predicted | Actually contaminated |
|---|---:|---:|---:|
| 0.00–0.20 | 309 | 0.124 | 14.6% |
| 0.20–0.50 | 167 | 0.320 | 38.9% |
| 0.50–0.80 | 95 | 0.643 | 69.5% |
| 0.80–0.95 | 35 | 0.877 | 100% |
| 0.95–1.00 | 18 | 0.973 | 94.4% |

The bands are ordered and the low bands are close to their forecast; the model is mildly
conservative between 0.2 and 0.8. The dashboard prints the top and bottom band so a dispatcher can
see what a score has meant so far.

## 5. Sensitivity

Risk threshold = the predicted contamination above which a stop leaves the clean load.
Twelve-week simulation, change in CleanLoad vs. fixed weekly:

| Risk threshold | Km | Hours | Recycled | Rejected | Cost | CO₂ |
|---|---:|---:|---:|---:|---:|---:|
| 0.70 | −1.7% | −24.2% | +2.3% | −77.5% | −11.9% | −9.9% |
| **0.80 (default)** | **−5.5%** | **−25.3%** | **+3.0%** | **−68.1%** | **−13.1%** | **−11.0%** |
| 0.90 | −9.6% | −26.7% | −0.3% | −35.6% | −7.1% | −2.9% |

(Means over six seeds, 12 weeks each; the default is reported over ten seeds in the README.)

The default is the point where pre-sort tonnage is small enough that its lower recovery does
not eat the gain from avoided rejections. A city should sweep this number on its own audit
log before committing — that is one line in `cleanload/sim.py`.

## 6. What is synthetic and what is not

Synthetic: stop coordinates, stop names, generation rates, contamination propensities, audit
observations, drift, and the daily noise.

Real: the model, the routing algorithm, the capacity/shift accounting, the cost and CO₂
arithmetic, and the comparison protocol. Given a real district's log, `tools/train.py` and
`cleanload/sim.py` run unchanged.
