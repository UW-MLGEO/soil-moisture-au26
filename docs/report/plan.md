# Report and presentation plan

Status: 2026-12-10. For the team and the agents working on the project. The report draft is in
[report.tex](report.tex) (build: `pixi run -e report report`, see [README.md](README.md)) and the talk outline in [slides_outline.md](slides_outline.md).

## Decisions so far (user, 2026-12-10)

- **Track:** research paper.
- **Settled, written as final:** the framing and target, the data and protocol, and the model lineup.
- **Window regime (decided 2026-12-10):** rain v2 windows chosen by CHIRPS (start after
  ≥ 10 mm, end before the next ≥ 2 mm day), with CHIRPS as the model rain input. The reason: windows
  chosen by a product-independent rain dataset catch events the product's own forcing missed. §4.2
  motivates the choice with the regimes tested and their tradeoffs in dataset statistics and skill.
- **Open, left as TBD:** all other results, and whether full training adds product-guided windows to the
  CHIRPS rain windows.
- **Formats:**
  - The report is LaTeX in the AGU journal template (`docs/report/report.tex`, `agujournal2025` class in
    manuscript mode without line numbers; user, 2026-12-10), compiled with Tectonic to
    `output/report/report.pdf`. Each section is its own file in `docs/report/sections/`, pulled into
    `report.tex` with `\input` (user, 2026-12-10).
  - The slides are a .pptx, imported into Google Slides.
- **Talk:** finals week.
- **Citations:** only papers read in full. Abstract-only and title-only papers are excluded. A
  full-text background search is running; its results will be in `docs/literature/report_background/`,
  with a PDF-needed list for paywalled papers. Put those PDFs in `docs/literature/pdfs/`. This folder is
  not git-ignored yet, and publisher PDFs should not be committed.

## Rubric map (report 35%, repository 30%, talk 35%)

| Criterion | Weight | Where it is addressed | State |
|---|---|---|---|
| Report: content and research quality | 25% | §1 question and literature; §2 AI-ready data, imbalance; §3 classic ML and DL; §4–5 training performance and generalization; §4.8 compute | framing done; literature pending the full-text search; results TBD |
| Report: structure and organization | 15% | Intro → Data → Methods → Results → Generalization → Discussion → Conclusions; captioned, numbered figures and tables | skeleton done |
| Report: clarity and writing | 15% | the whole draft | first pass |
| Report: critical thinking | 15% | §6: limitations, alternatives, what ML adds; §4.7 failure cases | limitations drafted; ML-adds TBD |
| Report: communication deliverables | 20% | §8.1 two audiences, same numbers; §8.2 downstream impact (about half a page) | structure drafted; numbers TBD |
| Report: formatting, citations, disclosure | 10% | CRediT, AI-use disclosure, reflections, one citation style | TBD (needs the team's input) |
| Talk: content | 25% | slides 2–11 | outline done |
| Talk: structure | 15% | five acts, template B | done |
| Talk: visual aids | 10% | figures restyled for slides | TBD |
| Talk: critical thinking | 15% | slides 10, 12, 13 | partial |
| Talk: delivery, engagement, professionalism | 35% | rehearsal, closing question, timing | TBD (rehearse twice) |
| Repository: AI review and critique | (within reproducibility and documentation) | separate deliverable: an agentic review of the repository plus a written critique | not started; nobody has been assigned it yet |

## Page budget (5 pages, user 2026-12-10; AGU manuscript format, 10 pt, about 550 words per page with floats)

Measured 2026-12-10: about 3,900 words of body text and 17 tables and figures (19 pages with draft notes
hidden), with most results not yet written. Target, about 2,300 words and 4–5 floats:

| Section | Pages | Words | Floats |
|---|---|---|---|
| Title + abstract | 0.3 | 150 | |
| §1 Introduction | 0.7 | 400 | |
| §2 Data | 0.6 | 250 | 1 (sources + sample size) |
| §3 Methods | 0.6 | 250 | 1 (models) |
| §4 Results + §5 Generalization | 2.0 | 650 | 3 |
| §6–7 Discussion, conclusions | 0.5 | 300 | |
| §8 Communication | 0.3 | 150 | |

Decided by the user, 2026-12-10:
- References, CRediT, the AI disclosure, the reflections and the Open Research statement do not count
  toward the 5 pages (the last four "for now").
- No appendix and no separate cited document: what does not fit is cut.
- Narrow the study to the models most useful for the comparisons, keeping one classic-ML, one
  physics-constrained and one deep-learning model (exact set to be chosen in the Methods walkthrough).
- Introduction condensed (about 400 words); the research-question table and the written hypotheses were
  removed.
- §2 Data condensed (about 350 words): the temporal check is cut (from the report and the protocol's
  reporting), the station map stays (Figure 1), and the AI-readiness score is dropped.
- Do not use the word "headline" in the report or slides (say "the CHIRPS windows" or "the windows we use").

## Figures and tables

| ID | Content | Source today | Needed |
|---|---|---|---|
| Fig. 1 | Station map: CV folds, test regions, buffer | `output/reports/2015-2025/figures/F1_stations.png` | restyle |
| Fig. 2 | Probe vs product mean Δs(t) by day (RQ1), with example windows | F0, F10 | regime-dependent; regenerate |
| Fig. 3 | Window regimes: (a) each regime's boosting on three common validation sets; (b) CHIRPS windows split by the product's day-4 response | window-regimes F9, F10 | regenerate after tuning |
| Tables 7–8 | Regime dataset statistics; cross-regime boosting skill and worst-case shortfall | window-regimes T1, T8, T12, T13 | drafted in §4.2; refresh after tuning |
| Fig. 4 | CV and test-region skill vs both references, with intervals | F2 (CV only) | test regions not run yet |
| Fig. 5 | Grouped permutation importance / covariates ablation (RQ3) | F6, T16 | regenerate |
| Fig. 6 | MLP and LSTM learning curves: training **and validation** loss | none | **missing:** the code logs training loss only |
| Table 4 | Sample size by dataset and split | T1 | regenerate per regime |
| Table 9 | Main skill table | T2, T4 | regenerate for the CHIRPS rain regime; add the test regions |

## Gaps to raise with the development agent

These come from reading the code and the rubric. I have not acted on them.

1. **Learning curves.** The rubric and the talk guide ask for training and validation loss curves.
   `src/sm_drydown/models/neural.py` keeps `loss_history` for training loss only, and neither neural
   model logs a validation loss.
2. **Inference time.** `T10_compute.csv` gives training time per model, but the rubric asks for
   inference time too.
3. ~~**AI-readiness re-score**~~ dropped from the report (user, 2026-12-10). Was: (x/22) for the current window dataset. The 18/22 in `docs/course/` scored
   the earlier q dataset.
4. **Provenance mismatch.** The LAI product is MOD15A2H v6.1 in `src/sm_drydown/ingest/modis.py`, but
   `config/source_provenance.json` lists MCD15A3H. The report says MOD15A2H; please check which is right.
5. **Test regions.** These are scored once, only on request, after the regime and the grids are frozen.
   The decisive slide and §4.6 depend on this.
6. **Imbalance figures.** The outline's "SNOTEL is about half of the stations" does not match the split
   file: SNOTEL is 464 of 1,210 stations (38%) and 407 of the 974 development stations (42%). The
   report uses the measured counts.

7. **RQ1 statistics** (stays in Results; user, 2026-12-10). The current code
   (`src/sm_drydown/evaluate/drydowns.py` `paired`) already uses cell medians, a cell bootstrap and a
   Wilcoxon test on cell medians. Still needed:
   - cell-bootstrap bands on the T0/F0 drying curves, which have no interval now;
   - the discrepancy on both probe-guided and product-guided windows, to bracket the selection effect;
   - a day-4 sensitivity over all windows, not only those of 8+ days;
   - a block bootstrap over the 300 km CV blocks as a conservative check.

   Optional: compute RQ1 from the window tables directly instead of from a CV run's "uncorrected"
   predictions, so that it visibly does not depend on any training run.

8. **"Morgan settings" vs 4 days** (from the literature search). The protocol says windows use
   "Morgan et al. 2025 settings" with ≥ 4 declining days, and drydown-q's `default.yml` has
   `min_decline_days: 4`. The search agent read Morgan's Methods as requiring "at least 6 consecutive
   days". Check the paper, then either change the rule or describe it as "drydown-q defaults, adapted
   from Morgan et al. (2025)".
9. **Probe q is below the published in situ values** (from the literature search). In development data
   the probe q is 0.3–0.6, while Morgan et al. (2025) report ISMN medians of 0.85–1.08. The definitions
   differ: s_w = 0 in normalized units, θ\*, the event rules, depth pooling. Run a sensitivity check
   before the report calls probe drydowns near-linear.

10. **A Sinha et al. baseline?** (decision for the user). Sinha et al. (2024, 2026) correct L4 surface
    drydowns by bivariate quantile mapping of the exponential k and θ0, with no covariates. It is the
    published method closest to ours. Options:
    - re-implement it as a baseline;
    - only discuss it, with `boosting_no_covariates` as the nearest existing comparison.
11. **RQ1 direction for L4 surface.** RQ1's hypothesis says the product's normalized drop is smaller
    than the probe's. Sinha et al. (2024) find L4 v6 surface drying 1.4× faster than probes over days
    0–4, converging by day 5. Their setup differs: absolute rates, rain-selected events using L4's own
    rain, and exponential fits kept if R² > 0.7. The development data show L4 surface tracking the probe
    for about 3 days, then flattening. Discuss the comparison explicitly in §4.1 so it does not read as
    a contradiction.
    **New (2026-12-10):** on the CHIRPS rain windows, the product's day-4 Δs is larger in size
    than the probe's in all three datasets (window-regimes T8: product −0.085 / −0.168 / −0.030 vs probe
    −0.053 / −0.053 / −0.019, NLDAS / L4 surface / root zone; no interval or test yet). The direction
    matches Sinha et al. and is the opposite of the current RQ1 hypothesis. The RQ1 statistics on these
    windows (item 7) decide it; the hypothesis wording in Table 1 may need to change. **Decided 2026-12-10
    (user):** the CHIRPS rain v2 windows are the main RQ1 set, with probe- and product-guided windows as
    the two selection-biased brackets.

## Questions for the team (needed before submission)

- The author list and order. I used Megan Frisella and Benjamin Buchovecky, from the git history.
- CRediT roles for each person.
- The AI-use disclosure: which tools were used, for which tasks, and what each person checked.
- Each person's answers to the three reflection questions.
- Whether CRediT, the disclosure, the reflections and the references count toward the 5 pages.
- The submission deadline for the report and the repository (the course page gives none).
