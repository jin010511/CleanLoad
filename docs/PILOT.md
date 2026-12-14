# 12-week pilot protocol

The point of a pilot is not to prove the simulation right. It is to replace the simulation's
assumptions with measured values, and to find out whether *this* district's contamination
behaves the way the model thinks it does.

## Design

- **One district, split in two.** The pilot zone (CleanLoad plans) and a control zone (today's
  fixed round). Split so both have a similar mix of apartments, commercial streets and markets,
  and similar baseline rejection rates over the previous year.
- **Same fleet, same drivers, same facilities.** CleanLoad changes *which stops travel
  together* and *where the load is tipped* — nothing else.
- **Blind to the street for four weeks.** Weeks 1–4 the plan is produced but not followed
  (shadow mode). This catches planning errors without operational risk.

## Data to collect

| Data | Where it comes from | Frequency |
|---|---|---|
| Stops, bin size, type, coordinates | asset register | once |
| Collection log (stop, date, kg) | truck on-board scale or weighbridge | per trip |
| Rejection slips (load, reason, contamination %) | MRF / pre-sort station | per rejected load |
| Audit result (contamination %, top contaminant) | driver checklist or photo | per visit |
| Cost (fuel, driver hours, gate fees) | finance | monthly |
| Overflow / illegal dumping complaints | district call centre | weekly |

Everything except the audit result already exists in most Korean districts; the audit is a
3-tap checklist added to the driver's existing terminal.

## Gates

| Week | Gate | Continue if |
|---|---|---|
| 0 | Data import and backtest | held-out AUC ≥ 0.75 on the district's own log |
| 4 | Shadow mode | plan is feasible (capacity, shift) on ≥ 95% of days; no missed stop |
| 8 | Split loads | rejected tonnage down ≥ 30% vs control; overflow complaints not up |
| 12 | Decision | cost per collected tonne equal or lower; recycling rate higher |

If a gate fails, stop. The most likely failure is a district where contamination is uniform
rather than concentrated — the model then has nothing to separate, and the honest answer is
that CleanLoad is not the tool for that district.

## What to measure against the simulation

| Simulation (10-run mean) | Pilot equivalent |
|---|---|
| 116.9 t rejected → 36.1 t (42 → 14 loads) | rejection slips, tonnage |
| 71.3% → 74.3% recycling rate | recycled tonnage ÷ collected tonnage |
| −25.2% driver hours | dispatch log |
| −13.2% cost | fuel + hours + gate fees |
| −11.2% CO₂ | km × factor + landfilled tonnage |

A pilot that delivers half of the simulation's effect is still a good pilot: the simulation is
a planning tool, not a promise.

## Cost to run

No hardware. One analyst-week to import the log, one integration day with the dispatch
software, and the driver checklist. The only recurring cost is the pre-sort gate fee for the
tonnage that used to be rejected anyway.
