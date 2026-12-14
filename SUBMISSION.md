# Devpost submission — ready-to-paste fields

Track: **Theme Track — Rethinking Waste** (one submission per team, one track only; team size 1–4; students only, ages 13+; Republic of Korea is not on the excluded list).
Deadline: **Dec 20, 2026 9:00 pm PST = 2026-12-21 14:00 KST**. Late submissions are not judged.
Required: public code repository + 2–3 minute demo video + written description (+ theme paragraph).

---

## Project name

CleanLoad

## Elevator pitch (≤200 chars)

A contaminated bin can send a whole truck of recyclables to landfill. CleanLoad predicts it,
separates clean and risky loads, and cuts rejected loads by 69% while saving a quarter of driver hours.

## Thumbnail / gallery

- `docs/plan-map.png` — today's collection plan (use as thumbnail)
- Add 2–3 dashboard screenshots taken from `http://localhost:5000` (map, KPI strip, audit queue)
- Optional: a frame from the video showing the terminal test run

## Links

- Repository: `https://github.com/jin010511/CleanLoad` (public, MIT)
- Video: _(paste YouTube/Vimeo link after recording — see `docs/DEMO.md`)_
- Try it out: `pip install -r requirements.txt && python -m cleanload.cli serve`

## Theme Track paragraph (required)

**The waste problem we targeted:** recycling loads are rejected because of contamination, and a
rejected load is landfilled even though most of it was recyclable. In a mixed weekly round, a
handful of chronic offenders — a market with food waste in the paper bin, a commercial strip
that treats the recycling bin as a general-waste bin — raise a truck's average contamination
above the facility's acceptance limit, so the whole load is turned away and the city pays twice.
**How we measure whether it worked:** (1) loads and tonnage rejected at the facility, from the
facility's own rejection slips — simulated 42 loads / 116.9 t down to 14 loads / 36.1 t over 12
weeks, averaged over ten independent runs; (2) recycling rate, recycled tonnage ÷ collected
tonnage — 71.3% to 74.3%; (3) cost per collected tonne including landfill gate fees — ₩48.2k to
₩42.3k. In a field pilot the same three
numbers come from weighbridge tickets and rejection slips the district already keeps; success is
fewer rejected loads at equal or lower cost per tonne with no rise in overflow complaints
(12-week protocol in `docs/PILOT.md`).

## Inspiration

Recycling fails at the load, not at the bin. A truck arrives at the sorting facility with three
tonnes of paper, plastic and glass, and one market's bin full of food waste pushes the load over
the acceptance limit. The whole load is landfilled. Cities know which stops do this — the
rejection slips say so — but their routing software still treats every stop the same.

## What it does

CleanLoad predicts contamination per stop from the audit history a city already has, keeps the
risky stops out of clean loads, routes them to a pre-sort line, and ranks the stops an auditor
should visit next. Every risk score is shown as named contributions, so an officer can see why a
market is at 96% and argue with it.

The dashboard shows one planning morning (which stops are due, which routes go to the MRF and
which to pre-sort, and what each load is predicted to contain), the 12-week comparison against
today's fixed weekly round, and the audit queue.

## How we built it

Python and NumPy throughout, no build step on the front end.

- **Risk model** — L2-regularised logistic regression, 13 features (history mean/last/σ of
  contamination, weeks since audit, last fill, rejection history, stop type, bin size, generation
  rate). Trained on weeks 1–38, tested on weeks 39–52 of a 52-week audit log; held-out AUC 0.836,
  precision@10% 0.984. Shipped as one JSON file with explanations.
- **Routing** — capacity-constrained clustering (farthest-point seeding + load rebalancing),
  nearest-neighbour construction and 2-opt, separate clean and contaminated routes with different
  facilities, shift and capacity accounting shared with the baseline.
- **Simulation** — 12-week discrete event simulation: 240 stops, 2.4 × 2.0 km, daily generation
  with seasonality and noise, per-load contamination and facility decisions, weighbridge-style
  tonnage, cost and CO₂.
- **Dashboard** — Flask + JSON API + vanilla JS canvas map, 5 endpoints.
- **Tests** — 34 pytest tests: every stop served exactly once, capacity never exceeded,
  determinism, model quality on held-out weeks, API contract, and an accounting identity that
  ties every kilogram back to the simulation. CI runs them on Python 3.11 and 3.12.

## Challenges we ran into

- **Fairness of the comparison.** The first version of CleanLoad looked *worse*: it drove more
  kilometres and recycled less, because splitting clean and contaminated stops fragmented routes
  into many small trips to two distant facilities. Fixing that meant geographic clustering,
  batching pre-sort trips, and a threshold sweep — the honest operating point is a specific risk
  cutoff (0.80), not "separate everything".
- **Leakage in the model.** A random train/test split gave an AUC of 0.94 that meant nothing,
  because the same stop appears on both sides. Moving to a strictly future time split and adding
  behaviour drift brought it to a defensible 0.84.
- **Making the numbers auditable.** Every kilogram, kilometre and won comes out of the simulator;
  the assumptions are in `docs/ASSUMPTIONS.md` with a sensitivity table, so a judge can change
  one number and see the result move.

## Accomplishments that we're proud of

A working, tested product rather than a slide: rejected loads down 69% (117 t → 36 t), recyclables
recycled up 19.7 t per district per quarter (+3.1%), driver hours down 25.2%, cost down 13.2%,
CO₂ down 11.2% — all from the same fleet on the same roads, averaged over ten independent runs.

## What we learned

Separation is only worth it where contamination is concentrated. Sending everything suspicious to
pre-sort destroys the economics; sending only the chronic offenders keeps the gain. And a model a
city cannot explain is a model a city will not use.

## What's next

- Replace the synthetic district with a real collection log in a 12-week shadow-mode pilot
  (`docs/PILOT.md`), then split loads.
- Photo-based audit capture: driver photographs the bin, an on-device classifier pre-fills the
  contamination score.
- Route the resident outreach visit from the audit queue and measure the drop in the next audit.

## Built with

python, numpy, flask, javascript, html5-canvas, pytest, github-actions

---

## Checklist before submitting

- [ ] Repo is public, has `LICENSE` (MIT) and `README.md` at the root
- [ ] Video is 2–3 minutes, uploaded to YouTube/Vimeo, link works in an incognito window
- [ ] Theme paragraph pasted (required for the Theme Track)
- [ ] Track selected: **Theme Track, Rethinking Waste** (cannot switch after submission)
- [ ] One submission only, team size 1
- [ ] Devpost account is the user's own (registration needs their login)
