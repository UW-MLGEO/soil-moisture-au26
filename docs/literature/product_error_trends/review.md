# SMAP L4 and NLDAS-2 Noah error trends vs in situ probes: literature review

Compiled 2026-12-08 from the notes in `docs/literature/product_error_trends/notes/` (`l4_papers.md`, `nldas_multiproduct_papers.md`, `drydown_papers.md`, `added_papers.md`; 23 papers in total).

This review covers published trends only. Our own product-vs-probe comparison will be added separately once the 2015–2025 product downloads are complete.

## Summary

The most robust patterns, reported by several papers:

- Deeper layers have lower ubRMSE than surface layers.
- Both products damp the probes' variability.
- Bias depends on wetness. Products are too wet when soil is dry and too dry when it is wet.
- Noah is too wet at mountain and dry-West sites.
- Agreement is weakest at mountain SNOTEL sites and best at USCRN.
- Fast, sub-monthly variability is captured worst.
- Forest lowers Noah's surface skill but not L4's.

Where the priors conflict or depend on the validation set:

- **L4 surface bias.** Core sites show a wet bias of 0.02–0.05. Sparse networks and NEON show near-zero or dry bias.
- **L4 in mountains.** One paper finds ubRMSE lowest in the dry, mountainous West; another finds it high in mountains.
- **L4 in winter.** Most papers find skill worse in winter, but Tavakol 2019 finds L4 *best* in winter.
- **Variability.** Most papers find the products damped, but Reichle 2019 finds L4 v4 surface SD matches in situ, and Xia 2014 finds models too variable.

Drydowns:

- Against SMAP retrievals, models (Noah, and Catchment, the model inside L4) have too much drying-phase memory, and their wilting floors are too wet.
- **None of the 23 papers fits drydowns from L4 or NLDAS-2 Noah against probes.** The comparisons are against SMAP, and probes themselves dry about 2× more slowly than SMAP ([Shellito 2016](https://doi.org/10.1002/2016GL069946)). So "slow vs SMAP" does not imply "slow vs probes".

## Main table

How to read it:

- Each row is a published trend, with the regime it applies to and the papers that report it.
- Notes record caveats and disagreements among the papers.
- Row IDs are stable. To add a paper later, append its DOI link to the Prior evidence cell of the matching row. Give a new trend the next free ID in its theme.

| # | Trend (product, metric, direction) | Regime | Prior evidence | Notes |
|---|---|---|---|---|
| **Depth / layer** |||||
| D1 | L4 and Noah: deeper layer has lower ubRMSE than surface; L4 RZ meets 0.04 | RZ vs surface | [Reichle 2017](https://doi.org/10.1175/JHM-D-17-0063.1), [Reichle 2019](https://doi.org/10.1029/2019MS001729), [Reichle 2021](https://doi.org/10.1175/JHM-D-20-0217.1), [Ayres 2024](https://doi.org/10.1109/JSTARS.2024.3430928): L4 v4 ubRMSE RZ 0.026 vs surface 0.040 (core, 2015–19); both products ~0.03 vs 0.05 (NEON, 0–1 m) | Ayres: the gain reflects steadier RZ dynamics, not better modelling. Prior RZ probes were ≤50 cm, or only 5–20 cm at SCAN/USCRN. |
| D2 | Mismatch between product layer and probe depth matters: bias shifts with probe depth, and probe dynamics decouple with depth | Vertical support | [Reichle 2019](https://doi.org/10.1029/2019MS001729): a perfect model shows a dry surface bias and a wet RZ bias vs probes ≤50 cm. [Tavakol 2019](https://doi.org/10.1016/j.rse.2019.05.006): the 5 vs 0–10 cm gradient adds error. [Feldman 2023](https://doi.org/10.1029/2022WR033814): USCRN 5-cm anomaly R >0.8 with 10–20 cm, decaying (sometimes negative) at 50–100 cm. [Raoult 2021](https://doi.org/10.1175/JHM-D-20-0115.1): probe τ 6.6 → 13.9 d from 0–0.2 to 0.6–0.8 m (n.s.). | |
| D3 | Noah too dry at 40–100 cm, and drier with depth, in humid and agricultural regions | Depth × region | [Xia 2014](https://doi.org/10.1016/j.jhydrol.2014.02.027): OK relative bias −12% → −19% from 0–10 to 40–100 cm. [Xia 2015a](https://doi.org/10.1175/JHM-D-14-0096.1): 70 cm too dry in all 4 states (AL −0.097). | |
| D4 | Noah 40–100 cm anomaly skill ≥ 0–10 cm | Depth | [Xia 2014](https://doi.org/10.1016/j.jhydrol.2014.02.027): OK daily AC 0.77 (0–10 cm) vs 0.82 (40–100 cm). [Xia 2015a](https://doi.org/10.1175/JHM-D-14-0096.1): 70-cm AC ≈0.89. [Ford 2019](https://doi.org/10.1029/2018WR024039): R² 0.265 vs 0.215. | These papers remove a seasonal climatology, which keeps intraseasonal and interannual signal. A shorter-window anomaly would remove most of the slow deep-layer signal. |
| **Land cover / forest** |||||
| F1 | Bias is wetter at forest sites (L4 surface; RZ of both products) | IGBP forest | [Reichle 2017](https://doi.org/10.1175/JHM-D-17-0063.1): L4 forest surface +0.103, the highest of any class. [Zhang 2017](https://doi.org/10.3390/rs9111111) (lower tier): conifer +0.059. [Ayres 2024](https://doi.org/10.1109/JSTARS.2024.3430928): RZ bias dry at unforested sites and wet (+0.02) at forested ones. | Reichle blames probes sited in clearings. |
| F2 | Forest degrades Noah surface skill but not L4 | Forest vs not | [Ayres 2024](https://doi.org/10.1109/JSTARS.2024.3430928): NLDAS r 0.69 → 0.52; L4 ubRMSD unchanged at 0.047. [Beck 2021](https://doi.org/10.5194/hess-25-17-2021): L4 R does not depend on LAI. [Tavakol 2019](https://doi.org/10.1016/j.rse.2019.05.006): SPoRT-Noah forest ρ 0.37, the lowest class. | Tavakol also finds L4 ρ lowest in forest (0.39), which conflicts with Ayres and Beck for L4. |
| F3 | Noah surface drier under forest and tall canopy | Forest / canopy | [Ayres 2024](https://doi.org/10.1109/JSTARS.2024.3430928): NLDAS bias becomes more negative with canopy height. [Tavakol 2019](https://doi.org/10.1016/j.rse.2019.05.006): SPoRT-LIS forest bias −0.03. | Ayres classified land cover over the SMAP footprint, not at the station. |
| **Terrain / mountains** |||||
| T1 | L4 ubRMSE is *lowest* in the dry, mountainous West; bias is wetter in complex terrain | Mountain sites | [Reichle 2017](https://doi.org/10.1175/JHM-D-17-0063.1): ubRMSE lowest in the dry, mountainous West; outside-mask bias +0.078 vs +0.028. [Zhang 2017](https://doi.org/10.3390/rs9111111): Heihe mountains ubRMSE 0.070, bias +0.026. | The two papers disagree on ubRMSE. Reichle 2017's western sites were SCAN, USCRN and OK Mesonet, with few high-elevation sites. |
| T2 | Noah too wet at mountain and dry-West sites (ET suppressed) | SNOTEL / West | [Xia 2015a](https://doi.org/10.1175/JHM-D-14-0096.1): 5 cm CO +12.7%, UT +22.2%. [Xia 2014](https://doi.org/10.1016/j.jhydrol.2014.02.027): ≈+40–50% in GP/NW/SW, 0–1 m (figure-read). | |
| T3 | Agreement weakest at mountain SNOTEL and best at USCRN; probe representativeness falls with elevation | Network / elevation | [Tavakol 2019](https://doi.org/10.1016/j.rse.2019.05.006): correlation USCRN > SCAN > SNOTEL. [Ford 2019](https://doi.org/10.1029/2018WR024039): SNOTEL UT R² ≈0.1; representativeness falls with elevation. [Xia 2015a](https://doi.org/10.1175/JHM-D-14-0096.1): July AC dips in CO/UT. [Dirmeyer 2016](https://doi.org/10.1175/JHM-D-15-0196.1): SNOTEL memory biases are largest there and opposite in sign (Catchment +23 to +31 d, Noah 2.7 GLDAS −9.3 d). | Beck 2021 finds no dependence of L4 R on slope. Dirmeyer: point memory does not scale to grid boxes, since averaging stations raises memory by +14% to about +200%. |
| **Climate / aridity / region** |||||
| C1 | Noah 0–10 cm dry outside the mountain West | Humid / agricultural regions | [Xia 2015a](https://doi.org/10.1175/JHM-D-14-0096.1): 5 cm MI −9.8%, OK −11.0%. [Xia 2014](https://doi.org/10.1016/j.jhydrol.2014.02.027): OK, Midwest and Southeast dry. [Ayres 2024](https://doi.org/10.1109/JSTARS.2024.3430928): NEON surface −0.012. | Xia used OK Mesonet and MAWN (heat-dissipation and reflectometer sensors). Dirmeyer 2016 shows sensor type changes the apparent variability and memory. |
| C2 | L4 skill best in the Great Plains and lower in arid or cold climates | Region / aridity | [Tavakol 2019](https://doi.org/10.1016/j.rse.2019.05.006): ρ GP 0.57 vs West 0.44, East 0.42. [Beck 2021](https://doi.org/10.5194/hess-25-17-2021): L4 R arid (B) 0.68 < temperate (C) 0.73 (figure-read). | |
| **Season** |||||
| S1 | Skill worse in winter and the cold season (both products) | Winter | [Xia 2014](https://doi.org/10.1016/j.jhydrol.2014.02.027), [Xia 2015a](https://doi.org/10.1175/JHM-D-14-0096.1), [Xia 2015b](https://doi.org/10.1175/JHM-D-14-0097.1), [Tavakol 2019](https://doi.org/10.1016/j.rse.2019.05.006), [Zhang 2017](https://doi.org/10.3390/rs9111111), [Ayres 2024](https://doi.org/10.1109/JSTARS.2024.3430928): e.g. Noah RMSE larger Nov–Apr; L4 winter bias +0.074 (Heihe) | Tavakol found L4 *best* in winter, so the priors disagree. |
| S2 | Products driest (most dry-biased) in summer | Month | [Tavakol 2019](https://doi.org/10.1016/j.rse.2019.05.006): L4 JJA bias ≈ −0.015 to −0.03 (figure-read); SPoRT-Noah dry in 70% of months. [Xia 2015b](https://doi.org/10.1175/JHM-D-14-0097.1): Noah summer ET dries deep layers. | Tavakol's summer values are figure-read and come from SPoRT-LIS, not NLDAS-2. |
| **Wetness level / dynamic range** |||||
| W1 | Products damp in situ variability | All | [Tavakol 2019](https://doi.org/10.1016/j.rse.2019.05.006): L4 monthly SDV never >1. [Ford 2019](https://doi.org/10.1029/2018WR024039): L4 Δσ −0.012; Noah −0.007 to −0.013. [Reichle 2017](https://doi.org/10.1175/JHM-D-17-0063.1): damped at South Fork. [Xia 2015a](https://doi.org/10.1175/JHM-D-14-0096.1): Noah 5-cm seasonal cycle too flat. [Dirmeyer 2016](https://doi.org/10.1175/JHM-D-15-0196.1): JJA SD bias vs probes Noah 2.7 −0.005 to −0.011, Catchment −0.011 to −0.015 (network mean 0.017). | Two priors disagree: Reichle 2019 found v4 surface SD 0.055 vs 0.053 in situ, and Xia 2014 found models too variable. Ford's damping grows with depth. |
| W2 | Bias depends on wetness: too wet when soil is dry (wilting floor too wet), too dry when wet (range compressed) | Wetness | [Zhang 2017](https://doi.org/10.3390/rs9111111): L4 −0.095 to −0.113 in the wettest classes, +0.057 in the driest. [Reichle 2017](https://doi.org/10.1175/JHM-D-17-0063.1): L4 RZ −0.043 in a persistent wet spell. [He 2023](https://doi.org/10.1029/2022EF003215): reanalysis-LSM drydown floor θw 0.13 vs SMAP 0.05 (vs SMAP, not probes). | Zhang's wetness classes are across sites, not within a site over time. |
| **Drydown / drying rate** |||||
| DD1 | L4's model (Catchment) is too persistent, and assimilation speeds L4 dry-downs toward in situ | Post-rain | [Reichle 2017](https://doi.org/10.1175/JHM-D-17-0063.1), [Reichle 2019](https://doi.org/10.1029/2019MS001729): faster, better-shaped dry-downs after assimilation (qualitative, 2 sites). [McColl 2019](https://doi.org/10.1175/JHM-D-18-0141.1): Catchment Nature Run τL overestimated vs SMAP (up to ~40–60 d). [Dirmeyer 2016](https://doi.org/10.1175/JHM-D-15-0196.1): Catchment JJA memory +10 d vs probes. | The L4 evidence against probes is qualitative and limited to core sites. |
| DD2 | Models dry too slowly after rain: long-term (drying-phase) memory τL too long, short-term memory τS too short; Noah 0–10 cm ~2× slower than SMAP early | Days 1–10 after rain | [Shellito 2018](https://doi.org/10.5194/hess-22-1649-2018): Noah ~2× slower, more linear recession. [He 2023](https://doi.org/10.1029/2022EF003215): GLDAS-Noah τL 12.8 vs SMAP 6.4 d; τS 0.86 vs 1.4 d. [McColl 2019](https://doi.org/10.1175/JHM-D-18-0141.1): Catchment, same pattern. All vs SMAP, not probes. | Probes dry about 2× slower than SMAP ([Shellito 2016](https://doi.org/10.1002/2016GL069946)), so "slow vs SMAP" does not imply "slow vs probes". Dirmeyer finds Noah 2.7 *autocorrelation* memory slightly **short** vs probes (−1.9 d); that metric covers all days, not drydown amplitude. |
| DD3 | Drydown τ shortens with aridity and sand in SMAP; models invert or miss this | Aridity / texture | [McColl 2017](https://doi.org/10.1002/2017GL072819): SMAP τ ~12 → ~5 d with aridity, ~8 → ~5 d with sand (figure-read). [Akbar 2018](https://doi.org/10.1175/JHM-D-17-0200.1): ~3 d hyperarid SW → ~7 d humid E. [Raoult 2021](https://doi.org/10.1175/JHM-D-20-0115.1): ORCHIDEE τ *rises* with aridity (semi-arid 5.7 vs probe 22.6 d). [Shellito 2018](https://doi.org/10.5194/hess-22-1649-2018): Noah ~5× oversensitive to sand. | L4 assimilates SMAP, so it may inherit SMAP's aridity pattern. |
| **Temporal scale** |||||
| TS1 | Fast (sub-monthly, drydown-band) variability is the weakest-captured component | Fast vs slow | [Beck 2021](https://doi.org/10.5194/hess-25-17-2021): L4 R_hi 0.52 vs R_lo 0.79 (figure-read). [Shellito 2016](https://doi.org/10.1002/2016GL069946): ubRMSE meets 0.04 while drydown dynamics are wrong. | |
| **Assimilation vs model and forcing** |||||
| A1 | L4 beats Noah-type models on correlation; NLDAS is closer on mean bias | Same sites | [Ayres 2024](https://doi.org/10.1109/JSTARS.2024.3430928): surface r L4 0.70 vs NLDAS 0.61; bias −0.036 vs −0.012. [Tavakol 2019](https://doi.org/10.1016/j.rse.2019.05.006): L4 beats SPoRT-Noah on 83% of days. [Beck 2021](https://doi.org/10.5194/hess-25-17-2021): GLDAS-Noah has the lowest R. | |
| **Network / representativeness** |||||
| N1 | L4 surface is wet-biased by 0.02–0.05 | Validation set | [Reichle 2017](https://doi.org/10.1175/JHM-D-17-0063.1), [Reichle 2019](https://doi.org/10.1029/2019MS001729): core sites, v2 0.046, v4 0.029 | Sparse and NEON results disagree: [Tavakol 2019](https://doi.org/10.1016/j.rse.2019.05.006) −0.006; [Ayres 2024](https://doi.org/10.1109/JSTARS.2024.3430928) −0.036 (v7), which notes the sign is opposite to core sites. The sign depends on the validation set. |

### Other reported trends (single paper or tangential; not in the table)

- **Spatial scale.** Skill is better at 36 km than at 9 km ([Reichle 2017](https://doi.org/10.1175/JHM-D-17-0063.1)). Watershed averages beat points: ubRMSE 0.042 vs 0.071 ([Zhang 2017](https://doi.org/10.3390/rs9111111)). NLDAS R² jumps at the dense SoilSCAPE network ([Ford 2019](https://doi.org/10.1029/2018WR024039)). Models match regional patterns of variance and memory but not local ones ([Dirmeyer 2016](https://doi.org/10.1175/JHM-D-15-0196.1)).
- **Assimilation and forcing.** Tb assimilation raises L4 surface R and anomaly R over model-only runs, significantly at the surface but not in the RZ. Gauge precipitation drives runoff skill and open-loop skill ([Reichle 2017](https://doi.org/10.1175/JHM-D-17-0063.1), [2019](https://doi.org/10.1029/2019MS001729), [2021](https://doi.org/10.1175/JHM-D-20-0217.1); [Beck 2021](https://doi.org/10.5194/hess-25-17-2021)).
- **Very arid regions.** The ensemble makes L4 wet-biased there ([Reichle 2017](https://doi.org/10.1175/JHM-D-17-0063.1)).
- **Shrubland.** L4 ubRMSE is lowest in shrubland ([Reichle 2017](https://doi.org/10.1175/JHM-D-17-0063.1), [Tavakol 2019](https://doi.org/10.1016/j.rse.2019.05.006)).
- **L4 bias by land cover.** L4 is wet in every land-cover class ([Reichle 2017](https://doi.org/10.1175/JHM-D-17-0063.1)).
- **Noah 10–40 cm.** It has the best anomaly skill and drought POD ([Ford 2019](https://doi.org/10.1029/2018WR024039)).
- **Noah soil texture and vegetation.** Mismatches in these parameters change AC and MAE, with mixed results ([Xia 2015b](https://doi.org/10.1175/JHM-D-14-0097.1)).
- **Drought detection.** No product catches more than 48% of in situ droughts ([Ford 2019](https://doi.org/10.1029/2018WR024039)).

## Drydown trends

**None of the 23 papers compares SMAP L4 or NLDAS-2 Noah drydowns (τ, dθ/dt, loss function) against in situ probes.** The closest work:

- **[Raoult 2021](https://doi.org/10.1175/JHM-D-20-0115.1)** is the only direct comparison of model drydowns with probes. It uses ORCHIDEE run at 18 point sites with local FLUXNET forcing, not a gridded product.
- **[Dirmeyer 2016](https://doi.org/10.1175/JHM-D-15-0196.1)** compares 12 gridded model configurations with probes from 19 US networks. It includes Noah 2.7 and Catchment, but not NLDAS-2 or L4, and it measures autocorrelation memory, not drydowns.
- **Comparisons against SMAP retrievals instead of probes:**
  - [Shellito 2018](https://doi.org/10.5194/hess-22-1649-2018) (NLDAS-2 Noah)
  - [He 2023](https://doi.org/10.1029/2022EF003215) (GLDAS-Noah, Catchment and other reanalysis LSMs)
  - [McColl 2019](https://doi.org/10.1175/JHM-D-18-0141.1) (the Catchment Nature Run, i.e. L4 without assimilation)
- **Other near misses:**
  - Reichle 2017 and 2019 compare L4 and in situ dry-downs only qualitatively, at three core sites.
  - Farmani 2025 uses Noah-MP, not NLDAS-2 Noah.
  - Beck 2021 reports correlation by frequency band.

| Prior trend | Product / reference | Key number | Source |
|---|---|---|---|
| Model τ vs probe τ depends on spell length and aridity; probes have more τ spread; τ grows with sensor depth | ORCHIDEE (site runs) vs ISMN 0.02–0.69 m | Model faster in 60% of spells <20 d, slower in 78% of spells >20 d; semi-arid 5.7 vs 22.6 d | [Raoult 2021](https://doi.org/10.1175/JHM-D-20-0115.1) |
| Gridded-model memory biases vs probes differ in sign by model | Noah 2.7 (GLDAS-1, CFSR…), Catchment (MERRA…) vs 19 networks, JJA | Noah GLDAS −1.9 d; Catchment about +10 d; SNOTEL is the extreme for both | [Dirmeyer 2016](https://doi.org/10.1175/JHM-D-15-0196.1) |
| Models have τL too long, τS too short, and wilting floor too wet vs SMAP | GLDAS-Noah, NCEP-Noah, Catchment, others vs SMAP | Noah τL 12.8 vs 6.4 d; θw 0.13 vs 0.05 | [He 2023](https://doi.org/10.1029/2022EF003215), [McColl 2019](https://doi.org/10.1175/JHM-D-18-0141.1) |
| SMAP τ shortens with aridity and sand | SMAP L3 | ~12 → ~5 d with aridity; ~3 d hyperarid to ~7 d humid | [McColl 2017](https://doi.org/10.1002/2017GL072819), [Akbar 2018](https://doi.org/10.1175/JHM-D-17-0200.1) |
| L-band retrieval dries faster than probes after rain | SMAP L2 v3 vs upscaled 5-cm probes | τ 4.08 vs 7.33 d (44% shorter); about 2× faster on days 1–6; same after day 6; same dry floor | [Shellito 2016](https://doi.org/10.1002/2016GL069946) |
| SMOS dries faster than the South Fork network | SMOS L2 vs 5-cm probes | Initial rate ≥0.10 vs ≤0.03 m³/m³/d in 4 of 9 events | [Rondinelli 2015](https://doi.org/10.1175/JHM-D-14-0137.1) |
| Noah dries more slowly and more linearly than SMAP; weakly sensitive to vegetation; oversensitive to sand | NLDAS-2 Noah vs SMAP L3E | About 2× slower early; crossover at about 8–10 d; sand EE about 5×; 0–5 cm layer changes rates by only +6% | [Shellito 2018](https://doi.org/10.5194/hess-22-1649-2018) |
| Assimilation speeds L4 dry-downs toward in situ | L4 v2 / v4 vs core sites | Qualitative (Little Washita, South Fork) | [Reichle 2017](https://doi.org/10.1175/JHM-D-17-0063.1), [Reichle 2019](https://doi.org/10.1029/2019MS001729) |
| Fast (drydown-band) variability is the weakest component | L4 v4, GLDAS-Noah vs ISMN 5 cm | R_hi 0.52 (L4), 0.44 (GLDAS-Noah) | [Beck 2021](https://doi.org/10.5194/hess-25-17-2021) |
| Root-zone water-limited memory τ_L too short in the model | Noah-MP (Clapp–Hornberger hydraulics) vs ISMN 0–1 m | Wet regions 9.8 vs 18 d; dry regions 19 vs 23 d | [Farmani 2025](https://doi.org/10.5194/hess-29-547-2025) |
| τ about 2× longer in winter; 10-cm probes give shorter τ than CRNP and LSMs | JULES / CHESS, COSMOS-UK | Summer τ ≈11 d vs winter ≈30 d | [Tso 2023](https://doi.org/10.1175/JHM-D-23-0018.1) |

Points to keep in mind when comparing with these papers:

- **Root-zone definition.** Prior L4 RZ validation used probes ≤50 cm, or only 5–20 cm at SCAN/USCRN (Reichle 2017), not a full 0–1 m profile.
- **Scale.** Products are 9–12 km cell averages. A cell average of a patchy landscape has a smaller drydown amplitude than a single point, and spatial averaging lengthens memory (Dirmeyer 2016).
- **An inference in our notes.** `drydown_papers.md` (row 22) infers that Noah 0–10 cm drying is roughly comparable to probes. That inference combines two papers with different sites, years and SMAP versions, so it is weak.

## Papers not yet read

None outstanding. The seven previously unread papers have been read in full; see `added_papers.md` and the citations in rows D2, T3, W1, W2, DD1–DD3 and the drydown section.

## Verification notes

**How the papers were read**

- **Text extraction.** For the 10 local PDFs (the four L4 papers, the six NLDAS and multi-product papers, and Shellito 2016), the full text of every page was extracted with macOS PDFKit (Shellito 2016 with pypdf), because the PDF renderer (poppler) was unavailable.
- **Figure-read values.** Several NLDAS-paper figures and image tables were rendered and read by eye. Values marked "figure-read" are approximate (about ±0.02 for R, ±5% for relative bias). This affects, for example, Xia 2014 Fig. 16, Ford Figs. 4–6, Tavakol Fig. 6 and Beck Fig. 3.
- **Figures not seen.** For the four L4 papers, figures were not viewed; figure trends come only from text.
- **HTML sources.** Shellito 2018, Beck 2021, Rondinelli 2015, Tso 2023 and Farmani 2025 were read as full-text HTML. Table values for Rondinelli and Tso were not in the HTML.
- **AMS minus signs.** Minus signs lost in AMS tables were restored from column structure and the papers' text: Xia 2015a Tables 3–5, Xia 2015b Tables 1–3 and the Reichle 2017 numbers.
- **Supplements.** Reichle 2019 and 2021 supplementary per-site tables (S1–S5) were unavailable.
- **Added papers.** Raoult 2021, He 2023, Feldman 2023, Dirmeyer 2016, McColl 2017, McColl 2019 and Akbar 2018 were read in full from local PDFs (PDFKit text). Figure and table pages were rendered and checked by eye, so box-plot medians are approximate.

**Source quality and inconsistencies inside papers**

- **Zhang 2017** (MDPI *Remote Sensing*) is a lower-tier source. It misdescribes L4 as assimilating L2/L3 retrievals. Its seasonal text contradicts its own table, and it gives two different end dates.
- **Xia 2014.** Table 2 prints OK biases as positive, but the text says they are dry. Its SCAN text ("wetter in all six sub-regions") conflicts with Fig. 16.
- **Xia 2015a vs 2015b.** Their Nebraska 5-cm AC and RMSE disagree with each other.
- **Tavakol 2019.** Its conclusion that L4 "overestimated in summer in the West" conflicts with its Fig. 6.
- **Tso 2023.** The abstract and body give opposite directions for the τ bias.
- **Reichle 2017** gives two different metric periods.
- **Ayres 2024** cites Xia for a positive NLDAS bias, but its own NLDAS surface bias is negative.
- **Dirmeyer 2016.** Section 6 swaps the signs of the ERA-Interim memory biases. We followed Fig. 6 and the conclusions.
- **He 2023.** The text gives short-term memory τS as about 0.3 d for the 5–10 cm models, but the figure insets show 0.55–0.99 d (Noah 0.86 d). We used the figure values. The text also calls the ERA5 τL bias ">2×", while the inset gives 9.68 vs 6.41 d (about 1.5×).
- **Raoult 2021.** The authors conclude the model "dries faster" overall, but only 54% of τ points lie on that side of the 1:1 line.
