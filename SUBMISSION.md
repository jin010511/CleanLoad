# Devpost submission — the text that is live on the page

Track: **Theme Track — Rethinking Waste** (one submission per team, one track only; team size 1–4; students only, ages 13+; Republic of Korea is not on the excluded list).
Deadline: **Dec 20, 2026 9:00 pm PST = 2026-12-21 14:00 KST**. Late submissions are not judged.
Required: public code repository + 2–3 minute demo video + written description (+ theme paragraph).

Live page: <https://devpost.com/software/cleanload>
Repository: <https://github.com/jin010511/CleanLoad>
Live dashboard: <https://jin010511.github.io/CleanLoad/>
Video: <https://youtu.be/7osckrPm7ZU>

**Last saved on Devpost: 2026-12-15 01:02 KST.** The section order below is the order on the page.

| Devpost field | Value |
|---|---|
| Name | CleanLoad |
| Elevator pitch | A contaminated bin can send a whole truck of recyclables to landfill. CleanLoad predicts it, separates clean and risky loads, and cuts rejected loads by 69% while saving a quarter of driver hours. |
| Built with | python, numpy, flask |
| Try it out | 1. `https://jin010511.github.io/CleanLoad/` 2. `https://github.com/jin010511/CleanLoad` |
| Video demo link | `https://youtu.be/7osckrPm7ZU` |
| Thumbnail | `gallery/00-thumb-3x2.png` (3:2) |
| Gallery | `gallery/02-plan.png`, `03-impact.png`, `04-audit.png`, `05-phone.png` |

---

## Story (paste-ready, no double quotes so Devpost stores it literally)

## Theme Track — Rethinking Waste

**The waste problem we targeted:** recycling loads are rejected because of contamination, and a
rejected load is landfilled even though most of it was recyclable. In a mixed weekly round, a
handful of chronic offenders — a market with food waste in the paper bin, a commercial strip that
treats the recycling bin as a general-waste bin — raise a truck's average contamination above the
facility's acceptance limit, so the whole load is turned away and the city pays twice.

**How we measure whether it worked:** (1) loads and tonnage rejected at the facility, from the
facility's own rejection slips — simulated 42 loads / 116.9 t down to 14 loads / 36.1 t over 12
weeks, averaged over ten independent runs; (2) recycling rate, recycled tonnage / collected
tonnage — 71.3% to 74.3%; (3) cost per collected tonne including landfill gate fees — ₩48.2k to
₩42.3k. In a field pilot the same three numbers come from weighbridge tickets and rejection slips
the district already keeps (12-week protocol in `docs/PILOT.md`).

## Inspiration

Recycling fails at the load, not at the bin. A truck arrives at the sorting facility with three
tonnes of paper, plastic and glass, and one market's bin full of food waste pushes the load over
the acceptance limit. The whole load is landfilled. Cities know which stops do this — the
rejection slips say so — but their routing software still treats every stop the same.

## What it does

CleanLoad predicts contamination per stop from the audit history a city already has, keeps risky
stops out of clean loads, routes them to a pre-sort line, and ranks the stops an auditor should
visit next. Every risk score is shown as named contributions, so an officer can see why a market
is at 96% and argue with it.

A district gets three things it can use on a Monday morning:

- **The morning plan** — which stops are due, which truck takes them, which load tips at the MRF
  and which at the pre-sort line, with each load's predicted contamination on it.
- **The audit queue** — the same model ranking stops for the next visit, with the two reasons
  behind each score.
- **Two exports** — the route sheet for dispatch and the audit queue for the field-work app
  (`/api/export/plan.csv`, `/api/export/audit-queue.csv`), with a UTF-8 BOM so Excel opens the
  Korean stop names correctly, which is what a district office actually does.

## How we built it

Python and NumPy throughout, no build step on the front end:

- **Risk model:** L2-regularised logistic regression, 13 features (history mean/last/σ of
  contamination, weeks since audit, last fill, rejection history, stop type, bin size, generation
  rate). Trained on weeks 1–38, tested on weeks 39–52 of a 52-week audit log; held-out AUC 0.836,
  precision@10% 0.984. Shipped as one JSON file with explanations.
- **Routing:** capacity-constrained clustering (farthest-point seeding + load rebalancing),
  nearest-neighbour construction and 2-opt, separate clean and contaminated routes with different
  facilities, shift and capacity accounting shared with the baseline.
- **Simulation:** 12-week discrete event simulation, 240 stops, 2.4 × 2.0 km, daily generation with
  seasonality and noise, per-load contamination and facility decisions, weighbridge-style tonnage,
  cost and CO₂.
- **Dashboard:** Flask + JSON API + vanilla JS canvas map, with CSV exports for dispatch.
- **Tests:** 39 pytest tests — every stop served exactly once, capacity never exceeded,
  determinism, model quality on held-out weeks, API contract, export columns, a city-log import
  contract, the numbers in the README against the data that produced them, and an accounting
  identity that ties every kilogram back to the simulation. CI runs them on Python 3.11 and 3.12.

**Is a score calibrated, or just ranked?** A dispatcher has to act on the number, so we measured it
on the held-out weeks: of the stops scored 0.80–0.95, 35 of 35 did arrive contaminated (100%); in
the 0.50–0.80 band, 70% of 95; below 0.20, 15% of 309. The dashboard prints the top and bottom band
next to the queue, so anyone can see what a score has meant so far.

## Does it hold outside our district?

One district can flatter a method, so the same generator was pointed at two other district shapes
(`tools/district_robustness.py`), each retraining its own model on its own audit log:

- **Old downtown** (commercial streets and a traditional market): rejected loads 100 → 13,
  recyclables **+34.6%**, cost −36.9%.
- **The headline mixed district:** rejected loads 42 → 14, recyclables **+3.1%**, cost −13.2%.
- **New town** (almost all apartment blocks): rejected loads down 26%, but recyclables **−3.6%**
  and CO₂ +5%. Those bins are already clean — a 76% recycling rate — so sending 19% of tonnage to a
  pre-sort line at 65% recovery, against 82% at the MRF, costs more recyclables than the rejections
  it avoids.

That third row is the method's honest boundary, and CleanLoad's own **week-8 gate** stops a pilot
there: rejected tonnage down ≥ 30% *and* recycling not lower. The lesson is in the product, not only
in the write-up — the operating point is a threshold swept on the district's own log.

## What it saves

For the simulated district (~24,000 residents, 12 weeks): **₩5.72M less** — about ₩6,447 per
collected tonne, ₩238 per resident per quarter — with no new bins, trucks or staff. The deployment
cost is an analyst-week to import the log and a day of dispatch integration
(`docs/DEPLOYMENT.md`).

## Why this matters in Korea

- Municipal solid waste was **22.41 Mt in 2023** and its recycling rate has been falling — **62.0%
  in 2018 to 59.0% in 2023**, of which 47.0 points are material recycling and 12.0 points energy
  recovery. The 2030 NDC target is 83%. (국회예산정책처, 「순환경제 활성화를 위한 자원순환 정책
  평가」, 2025-07-29, from 환경부·한국환경공단, 「2023 전국 폐기물 발생 및 처리 현황」.)
- Korean facilities already police this **at the load**: Incheon's 남부권 광역 생활자원회수센터
  bans a vehicle carrying **5% or more mixed waste**, escalating from a warning to a 10-day ban to
  vehicle deregistration (인천일보, 2019-07-15). US MRFs commonly reject above 10% by weight.
- This simulation assumes a **15% contamination limit** — more tolerant than the Korean rule above,
  so a real limit makes separation worth more, not less.
- If the same relative gain held nationally: 3.1% of 22.41 Mt is about **0.69 Mt a year** of
  recyclables that currently leave with the load. An upper bound on the national total; the pilot is
  what turns it into a measurement.

## Challenges we ran into

- **Fairness of the comparison.** The first version of CleanLoad looked *worse*: it drove more
  kilometres and recycled less, because splitting clean and contaminated stops fragmented routes
  into many small trips to two distant facilities. Fixing that meant geographic clustering, batching
  pre-sort trips, and a threshold sweep — the honest operating point is a specific risk cutoff
  (0.80), not sending everything to pre-sort.
- **Leakage in the model.** A random train/test split gave an AUC of 0.94 that meant nothing,
  because the same stop appears on both sides. Moving to a strictly future time split and adding
  behaviour drift brought it to a defensible 0.84.
- **The district that said no.** The first robustness run came back negative: in an all-apartment
  new town the method loses recyclables. We kept the result, wrote the gate that stops a pilot
  there, and published the boundary instead of tuning the district until it agreed.

## Accomplishments that we're proud of

A working, tested product rather than a slide: rejected loads down 69% (117 t → 36 t), recyclables
recycled up 19.7 t per district per quarter (+3.1%), driver hours down 25.2%, cost down 13.2%, CO₂
down 11.2% — the same fleet on the same roads, averaged over ten independent runs. Every one of
those numbers is reproducible in seconds (`python -m cleanload.cli simulate`,
`python -m tools.district_robustness`), and the dashboard runs from a single HTML file with no
install.

## What we learned

Separation is only worth it where contamination is concentrated. Sending everything suspicious to
pre-sort destroys the economics; sending only the chronic offenders keeps the gain. A model a city
cannot explain is a model a city will not use. And the operating point belongs to the district —
its own log, its own sweep — not to us.

## What's next

- Replace the synthetic district with a real collection log in a 12-week shadow-mode pilot
  (`docs/PILOT.md` for the protocol, `docs/DEPLOYMENT.md` for the data contract and the stop rules).
- Photo-based audit capture: the driver photographs the bin, an on-device classifier pre-fills the
  contamination score (with an on-device blur policy for faces and plates).
- Route the resident outreach visit from the audit queue and measure the drop in the next audit.

---

## Checklist

- [x] Repo is public, has `LICENSE` (MIT) and `README.md` at the root
- [x] Video is 2–3 minutes on YouTube, link works
- [x] Theme paragraph pasted (required for the Theme Track)
- [x] Track: **Theme Track, Rethinking Waste**
- [x] One submission only, team size 1
- [x] Live dashboard added to "Try it out"
- [x] Gallery images and 3:2 thumbnail uploaded
- [ ] Demo video re-recorded after 2026-12-15 (the current one says 27 tests) — needs the user's YouTube upload
