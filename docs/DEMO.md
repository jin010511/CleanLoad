# 2–3 minute demo video — shot list and script

Devpost requires a 2–3 minute video of the project working. Record the screen at 1080p, no
voice-over needed if on-screen text carries it, but a voice track scores better on
"presentation & demo clarity" (20% of the Theme rubric).

Before recording:

```bash
python -m cleanload.cli serve     # http://localhost:5000
```

Open the dashboard full screen, zoom to 100%, hide the bookmarks bar.

| Time | On screen | Say (or subtitle) |
|---|---|---|
| 0:00–0:15 | Title slide: **CleanLoad** — "One contaminated bin sends a whole truck to landfill." | "In recycling, one bad bin can sink a whole load. This is CleanLoad." |
| 0:15–0:40 | Dashboard hero, scroll slowly through the four KPI cards | "We ran 12 weeks of a 240-stop district against today's fixed weekly round. Same trucks, same roads. Loads rejected: down 69 percent. Recyclables actually recycled: up 20 tonnes. Driver hours: down 25 percent. Cost: down 13 percent." |
| 0:40–1:15 | "This morning's plan" — point at the map, hover the clean (green) and pre-sort (amber) routes, click a red stop | "Every morning the planner asks two questions per stop: how full is it, and will it arrive contaminated? This market has been contaminated at the last three audits, so its load does not travel with clean recyclables. It goes to a pre-sort line instead of sinking a clean truck." |
| 1:15–1:40 | Click a stop → the "why" panel (named contributions) | "Every score explains itself. This stop is at 96 percent because it is a market and its last audit was 58 percent contamination. A district officer can argue with that — which matters, because they have to defend the plan." |
| 1:40–2:05 | Audit queue section | "The same model ranks the stops worth visiting. Eight visits cover most of the district's contamination. That is the intervention a city can actually staff." |
| 2:05–2:25 | Terminal: `python -m pytest -q` → 27 passed; then `python -m cleanload.cli simulate` | "Twenty-seven tests — routing feasibility, model quality, API, and an accounting identity that ties every kilogram back to the simulation. All runs in two seconds on a laptop." |
| 2:25–2:45 | README "Deploying it in a real district" section | "No sensors, no cameras. A district imports its existing collection log, runs in shadow mode for four weeks, then splits loads. Twelve weeks to a decision." |
| 2:45–3:00 | Title card with repo URL | "CleanLoad. Keep clean recyclables clean — and measure it." |

## Recording tips

- Record at 1920×1080, 30 fps; the dashboard is designed for 1440 px wide.
- Do **one** take of the terminal commands first so the numbers in `data/results.json` are the
  ones you show.
- If the browser canvas looks blurry on a HiDPI screen, set the zoom to 100% and record the
  window rather than the screen.
- Upload to YouTube (unlisted is fine) or Vimeo and put the link in the Devpost submission —
  the rules require the video to be reachable, and a missing repo or video makes the entry
  ineligible.

## Devpost description draft

> **Inspiration.** Recycling fails at the load, not at the bin. A truck arrives at the sorting
> facility carrying 3 tonnes of paper, plastic and glass, and one market's bin full of food
> waste pushes the load over the acceptance limit. The whole load is landfilled. Cities know
> which stops do this, but their routing software still treats every stop the same.
>
> **What it does.** CleanLoad predicts contamination per stop from the audit history the city
> already has, keeps risky stops out of clean loads, routes them to a pre-sort line, and ranks
> the stops an auditor should visit next. Every risk score is shown as named contributions.
>
> **How we built it.** Python and NumPy: an L2 logistic regression (13 features, AUC 0.84 on
> strictly future weeks), a capacity-clustered CVRP with nearest-neighbour + 2-opt, a 12-week
> discrete-event simulation with the same road model for both strategies, and a Flask +
> canvas dashboard with no build step. 27 tests.
>
> **What we measured.** Over 12 weeks in a 240-stop district, averaged over ten independent runs:
> rejected loads ~42 → ~14, rejected tonnage −69.0%, recyclables recycled +19.7 t, recycling rate
> 71.3% → 74.3%, driver hours −25.2%, cost −13.2%, CO₂ −11.2%.
>
> **What's next.** Replace the synthetic district with a real collection log in a 12-week
> shadow-mode pilot, then split loads. Add photo-based audit capture.
>
> **Built with.** Python, NumPy, Flask, JavaScript, Canvas, pytest.
