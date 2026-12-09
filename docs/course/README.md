# Course deliverables of the q phase

These files document the earlier target of this project (predicting the drydown exponent q from covariates) and the course AI-readiness assignment. They are kept for the record; the current target is described in [../project_outline.md](../project_outline.md).

- [proposal_q_prediction.md](proposal_q_prediction.md): the original course proposal
- [ai_ready_dataset.md](ai_ready_dataset.md), [ai_readiness_reflection.md](ai_readiness_reflection.md), [ai_readiness_critique.md](ai_readiness_critique.md): the AI-readiness deliverable

## AI readiness

The [AI-ready dataset report](ai_ready_dataset.md) documents our preprocessing, data quality and distribution analyses, and proposed spatial partitions; see also our [reflection](ai_readiness_reflection.md) and [rubric critique](ai_readiness_critique.md). The following table summarizes the corpus’s current AI readiness against the [project rubric](https://geo-smart.github.io/mlgeo-book/final-project-assignement/).

| Criterion | Score / 2 | Evidence and remaining work |
| --- | ---: | --- |
| A1 Provenance | 2 | The [source registry](../../config/source_provenance.json) and network bibliography record origins, versions, retrievals, citations and declared rights with auditable scope evidence. |
| A2 Homogenization | 2 | The [daily workflow](ai_ready_dataset.md#preprocessing-and-inspection-by-dataset) standardizes units, coordinates and UTC sampling while preserving sensor identities. |
| A3 Quality and gaps | 1 | Quality flags, masking percentages, explicit gaps and candidate rainfall, soil and flatline anomalies are documented. Resolve remaining anomalies and document detection limits and gap causes where available. |
| A4 Structure and metadata | 2 | Parquet/JSON station bundles and the catalog (`config/ai_ready_dataset.json`, since deleted) describe shapes, dtypes, units, hashes and missingness. |
| B1 Diversity | 2 | Catalog and regional tables distinguish station IDs, networks, years and sensor streams. |
| B2 Distribution | 2 | Inspection summaries (`output/inspection/`, since deleted) and regional tables report input distributions, rare classes, tails and geographic composition shifts. |
| B3 Noise characterization | 0 | No quantified instrumental-noise estimate separated from natural variability. Add a defensible noise or SNR estimate with calibration evidence and assumptions. |
| B4 Augmentation potential | 2 | Training-only masking preserves reconstruction targets, whereas independently shuffling precipitation and SM breaks forcing-response alignment. Apply and validate augmentation only if needed for modeling. |
| B5 Labels | 1 | [Event-level fitted q labels](ai_ready_dataset.md#dimensionality-and-labels) quantify soil-moisture loss nonlinearity and are supplied by the pinned Morgan dataset; we can also fit our daily station SM for comparison. Link labels to ancillary variables and assess fit quality, uncertainty and agreement between sources. |
| B6 Dimensionality | 2 | The [defined dimensionality](ai_ready_dataset.md#dimensionality-and-labels) is six variables per sensor-day: daily sensor SM plus precipitation, PET, soil texture, land cover and LAI. |
| B7 Partitioning | 2 | [Station-ID membership](ai_ready_dataset.md#spatial-regions) defines four spatial folds and a southern holdout with verification that station IDs and GLDAS are non-overlapping. |
| **Total** | **18 / 22** | |
