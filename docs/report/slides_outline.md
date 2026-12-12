# Slide outline: final presentation

Status: 2026-12-12, matches the report draft: the held-out test regions are the RQ2 result and
cross-validation is backup. LSTM numbers are for the re-tuned LSTM on boosting's inputs. Talk in finals week, 12–15 min (the course pages say 10–15 in one place
and 12–15 in another, so plan for 13 and finish under 15). The deck is built as a .pptx by
`docs/report/slides/build_deck.js` (`pixi run -e report slides` -> `output/slides/final_talk.pptx`) and
imported into Google Slides. Every slide has its final claim title.

Course rules applied (from the "Giving a scientific talk" guide, final-talk template):

- Each title is the slide's claim, written as a full sentence.
- One claim per slide, at most three visual elements, and about 60 words at most.
- Text is at least 18 pt, and nothing is below 14 pt.
- Every score is labeled with its test set and has an interval.
- Learning curves show training and validation loss.
- Show the data before the model and the baseline before the network. The out-of-domain test is the
  decisive slide, and one failure case is shown.
- One sentence of AI-use disclosure.
- Rehearse aloud twice with a timer.

Time budget (template B): puzzle 10%, data and approach 20%, results 40%, meaning 15%, landing 15%.

Main talk: 12 slides (title + 11), about 12.5 min. In backup: the drying-law curve, the
within/between-station charts, the compute table, the learning curves and the cross-validation skill.

| Act | Slides | Minutes |
|---|---|---|
| Puzzle | title, 1, 2 | 1.5 |
| Data and approach | 3, 4 | 2.5 |
| Results | 5, 6, 7, 8 | 5.5 |
| Meaning | 9, 10 | 2 |
| Landing | 11 | 1 |

---

## Act 1: The puzzle (~1.5 min)

### 1. How fast soil dries after rain controls evaporation, drought onset and the water left for plants

- **Visual:** bullets on why soil moisture matters (water and energy, drought onset, the maps people
  use) and on the drydown timescale τ and the shape q in plain language, beside Araki et al. (2025)
  Fig. 1, shown whole and unmodified (CC BY-NC-ND): q changes the drying curve in panels
  a–b, τ in panels c–d. No formulas on the slide.
- **Say:**
  - After rain, surface water drains, evaporates or feeds plants; how fast the soil dries sets how much
    returns to the air and how soon drought stress begins.
  - τ is how many days the drying takes (small τ drops fast). q is how sharply drying slows as the soil
    dries: q > 1 slows early and leaves a long tail; q < 1 keeps drying fast until it nears the dry
    limit. Both come back in the results.
- **Source:** `docs/report/slides/assets/araki2025_fig1.png`, Araki et al. (2025), Fig. 1 (see
  `docs/report/README.md`).

### 2. Can a model learn how the ground actually dries, and apply it where no probe exists?

- **Visual:** the three research questions as three short lines (RQ1 discrepancy, RQ2 correction in
  unseen regions, RQ3 covariates).
- **On the slide:** the puzzle line: gridded maps are checked on their values, rarely on how they dry;
  L4 surface dries 1.4× faster than probes at the start of a drydown (Sinha et al. 2024).
- **Say:** the tension is that probes are true but sparse, while products are everywhere but dry with
  the wrong shape. Sinha et al. corrected L4 with two exponential parameters and no covariates; nobody
  has compared NLDAS-2 Noah or the L4 root zone with probes.
- **Literature (one line):** satellites and L4 dry faster than probes after rain, but land models err
  in both directions. Our step beyond Sinha et al.: the whole trajectory, covariates, held-out regions.
  ML for soil moisture is trained on the state, never on a drydown target. Wording is from
  `docs/literature/report_background/review.md`, using full-text papers only.

## Act 2: Data and approach (~2.5 min)

### 3. Each sample is one drydown window at one station, and whole regions are held out

- **Visual:** the station map (five CV folds in 300 km blocks, three test regions, 17 buffer
  stations) beside three short blocks: the inputs, the target, and the split.
- **Data facts:**
  - ISMN probes at 1,210 CONUS stations, 2015–2025.
  - L4 at 9 km (surface 0–5 cm, root zone 0–100 cm); NLDAS-2 Noah at 0.125° (0–10 cm).
  - CHIRPS rain, gridMET reference ET, MODIS vegetation, GLDAS soil, TerraClimate aridity.
  - 974 CV stations; 219 test stations (Southwest 112, Southeast 50, North 57), scored once; 17 buffer
    stations unused.
- **Units:** s = (θ − p1)/(p99 − p1) per series, and the target is Δs(t) = s(t) − s(0)
  (dimensionless). Say aloud: "we compare shape, not wetness."
- **Say:** the out-of-domain axis is space: new places, in climates the training regions also contain.
  Each product cell carries equal weight; no coordinates, IDs or probe statistics are inputs.

### 4. Two references, a global rescale and three learned models predict the same Δs(t) and are scored the same way

- **Visual:** one pipeline figure: windows → (uncorrected product | pooled climatology | global rescale |
  boosting | parametric MLP | LSTM) → Δŝ(t) → cell-equal trajectory RMSE → skill vs (uncorrected
  product, pooled climatology).
- **Say:**
  - Classic ML is gradient boosting; boosting without covariates is the RQ3 ablation.
  - Deep learning is a forward LSTM.
  - The physics-constrained model predicts four parameters of the drying law ds/dt = −k_s(s/s\*)^q,
    and the law draws the curve (one sentence here; the labelled curve is in backup).
  - Skill = 1 − RMSE_model / RMSE_ref. The second metric is the error in the drydown timescale of an
    exponential fit (Shellito et al. 2016; McColl et al. 2017), on windows where the probe's fit has
    R² ≥ 0.7.
- **Window regime:** windows start the day after ≥ 10 mm of CHIRPS rain and end before the next ≥ 2 mm
  day. CHIRPS is only partly independent of the products: it times rain from satellite infrared, but its
  totals can share gauge reports with the CPC analyses behind both products (report §2.2).
- **Speaker notes:** methods we tried and dropped (persistence, rescale with a term in t, exponential
  filter, two-stage parametric, bidirectional LSTM, per-station references) are in report Appendix A.
  The MLP's loss is squared error on Δs(t) through the closed form, so the parameters need no labels.

## Act 3: Results (~5.5 min; the most time)

### 5. Every product's drydown timescale is 3–5 days shorter than its probe's

- **Visual:** one bullet per dataset (the shortfall with its 95% interval and the share of stations
  where it holds), then two takeaway bullets (robust to window choice; varies more within stations
  than between them).
- **Say:**
  - On the CHIRPS windows, the product's drydown timescale is shorter by 3.3, 4.6 and 3.2 days (NLDAS,
    L4 surface, L4 root zone), and shorter at 89%, 93% and 64% of stations.
  - Its decline starts faster, and from day 3 its drying rate matches the probe's.
  - This holds however the windows are chosen; the day-4 drop and q do not (report Appendix B).
  - It matches Sinha et al. (2024) for L4 surface, and extends it to Noah and the root zone.
  - The difference spreads 1.4–1.7 times more within stations than between them, and fixed per-site
    offsets explain only 23%, 48% and 29% of the squared Δs error, so a correction needs inputs specific
    to each window (bar charts in backup).

### 6. L4's shortfall grows with aridity, and q is seasonal in both series

- **Visual:** report Figure 2 (both panels): drydown timescale by aridity class, q by season.
- **Say:**
  - The probe's drydown timescale is longer in drier classes (surface 11.3–12.6 vs 9.8–10.3 days; root
    zone 22–31 vs 18 days); L4's is not, so L4's shortfall grows (p < 0.001).
  - NLDAS lengthens with the probe, and its shortfall stays at 2.8–4.4 days (p = 0.42).
  - q is 7–12 in winter and 1.4–2.6 in summer in both series. q = 1 is an exponential decline; a larger
    q means the soil loses water quickly at first and then levels off. The product's q is usually
    slightly above the probe's; the gap is large only for L4 surface in winter.
- **On the slide:** one line under the figure: "High winter q: drying falls fast, then levels off".
- **Speaker notes:** aridity, region and network are confounded (every eastern station is humid, and so
  are many western mountain SNOTEL sites). Shape language only: no "wetter" or "drier" soil.

### 7. In held-out regions, boosting and the LSTM beat both references and the global rescale for every product (RQ2)

- **Visual:** native clustered columns, pooled test skill against the uncorrected product per model and
  dataset (final_test `metrics.csv`). The baselines come first, so they appear before the learned
  models. Bullets: skill against the product per dataset; a rescale is not enough (the learned models
  add 0.07–0.12); the drydown timescale moves toward the probe's but not onto it; CV agrees (backup).
- **Say** (report §4.2, Table 3; intervals resample 31, 32 and 26 blocks of 300 km):
  - Say plainly that the test regions were scored twice: the first final LSTM also read daily rain and
    reference ET, and was re-tuned on boosting's inputs so the two compare fairly; the other models'
    predictions are identical in both passes.
  - Boosting 0.135 / 0.310 / 0.200 and LSTM 0.142 / 0.330 / 0.201 against the product; 0.06–0.11 above
    the rescale and 0.15–0.19 above the pooled climatology, every block interval above zero. The LSTM is
    clearly ahead only on L4 surface (0.028); for NLDAS and the root zone the two tie.
  - L4 surface leaves the most to correct: even the pooled climatology beats it.
  - Drydown timescale: the product is 2.5–3.5 days too short; boosting stays short, the LSTM overshoots
    on NLDAS, matches the probe on L4 surface and stays short in the root zone.
- **Take the most time here.** Report each score with its test set and interval.

### 8. The correction fails in arid NLDAS cells and helps little in the humid root zone and in winter

- **Visual:** report Figure 3 (`scripts/evaluate/test_skill_figure.py`): boosting and LSTM test skill
  with block intervals, pooled and by region, aridity class and season, one column per product.
  Bullets: arid NLDAS cells; the humid root zone; what a user should expect.
- **Say:** the North is corrected best for NLDAS and the root zone, L4 surface everywhere. In the 11
  arid NLDAS cells, all in the Southwest, the product's drydown timescale is already 2.4 days too long,
  and boosting and the LSTM lengthen it to 4.8–5.4, consistent with applying a correction learned where
  the product dries too fast. Root-zone Southeast: the product's timescale is within 0.3 days of the
  probe's; the rescale and the pooled curve make it worse, and only the covariates give the learned
  models their small gain. For a user: expect no correction in arid climates.

## Act 4: What it means (~2 min)

### 9. Covariates add 0.04–0.06 in skill in the held-out regions, for every product (RQ3)

- **Visual:** native columns, pooled skill of boosting and the LSTM against the same model without
  covariates, per dataset. Bullets: the regional spread and what permutation importance shows (report
  Table 4).
- **On the slide:** trends only (uneven by region; reference ET for every model; rain before the window
  most on L4 surface; aridity with vegetation most in the root zone); the numbers are in the notes.
- **Say:** every pooled block interval is above zero; largest in the root-zone Southeast (+0.11, +0.14),
  about −0.01 in the root-zone Southwest. Rain inside the window matters hardly at all. The LSTM's
  permutation covers its window-level inputs only.

### 10. The correction fixes drydown shape, not absolute soil moisture, and treats a point as its cell

- **Visual:** three bullets: normalized units (no m³ m⁻³ without a model of each site's range); a point
  stands in for a cell (Miralles et al. 2010); how windows are chosen without a probe (from CHIRPS rain).
- **Say:** of the four window regimes tested, CHIRPS training had the smallest worst-case shortfall on
  the probe-free validation sets (report Appendix B).

## Act 5: Landing (~1 min)

### 11. Probe-trained corrections carry drydown shape to new regions, except arid ones

- **Visual:** three large numbers: 3–5 days (the products' shorter drydown timescale), 13–32% (lower
  trajectory error in held-out regions), +0.04–0.06 (skill from covariates).
- **Content:**
  - Who could use it: drought monitoring and land-model developers.
  - Where not to trust it: arid climates, winter and snowmelt, irrigated cropland, climates outside
    the training range, other product versions, and as absolute soil moisture.
  - The open question.
- **Engagement:** end with a question to the audience, for example: "Where would you trust a corrected
  drydown map?"
- **AI disclosure (one sentence):** **TBD**, for example: "We used Claude Code and Codex to draft code,
  literature notes and this deck; we checked every number against the result tables and the citations
  against full texts."

## Backup slides

In the deck, in this order:

- B1. The physics-constrained model predicts four drying-law parameters; the law draws the curve
  (`output/reports/2015-2025/figures/D0_drydown_curve.png`: s₀, s\*, the slope −k_s at s = s\*, q
  with faint q = 1 and q = 4 curves, s_w = 0 and the scored Δs). Notes: do not call k_s the maximum
  rate (above s\* the law dries faster than k_s); s\* is where drying turns from limited by
  evaporative demand to limited by soil water; the two-stage version needs a valid probe fit as a
  label, which about 40% of windows lack, and was not better (Appendix A).
- B2. Drydown timescales vary more within stations than between them: paired bar charts of
  within- vs between-station spread for the probe and the product − probe difference
  (rq1 `tables/T9_within_between.csv`; probe 13.0 / 11.7 / 24.8 vs 8.6 / 8.0 / 16.6 days).
- B3. Tuning took minutes for boosting and the MLP and hours for the LSTM; a refit takes seconds to
  minutes: native table of report Table C1 (Klone hardware, final search minutes per product, refit and
  predict seconds summed over the products, from output/benchmarks/final_models/times.csv), and bullets
  on the parallelization, GPU sharing and the CONUS-scale estimate.
- B4. At the chosen epoch counts, held-out loss is level or still falling: little overfitting. Six
  native charts, lines on a numeric epoch axis (MLP and LSTM × three products), training and held-out loss per epoch, mean over
  the 5 CV folds (`learning_curves.csv` in the final run dirs; report Figure 5 has the fold range).
  Provisional until the final settings are reviewed (docs/final_tuning.md).
- B5. Cross-validation on the development stations agrees with the test regions: native columns of CV
  skill per model and dataset (tuned CV runs' `metrics.csv`), with bullets on the same ranking, fold
  agreement and gains by day since rain (report §4.2, last paragraph). Its LSTM is the first version,
  with daily rain and reference ET; the re-tuned LSTM has no CV runs.
- B6–B8. Model diagrams: boosting (D1), end-to-end parametric (D3), forward LSTM (D4).
- B9. **TBD:** window-regime comparison (report Appendix B, Tables B2–B3); hyperparameter grids and chosen values; methods tried and
  not reported (Appendix A). RQ1 by window regime (rq1 F6): window selection flips the sign of the
  day-4 drop and q differences; only the drydown-timescale shortfall holds in every regime.

## Figure sources

Slides use bullets for text; boxes are kept only where a diagram shows something bullets cannot (the
windows → models → skill pipeline) and as dashed TBD placeholders for figures and tables still to come.

The development figures in `output/reports/2015-2025/figures/` and
`output/reports/2015-2025_window_regimes/figures/` show the planned layouts. All of them will be
regenerated after tuning and the final test. Restyle them for slides: at least 18 pt
labels, one panel per claim, and the product and probe in the same colors throughout.
