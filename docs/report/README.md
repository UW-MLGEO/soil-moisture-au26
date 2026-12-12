# Final report

`report.tex` is the MLGEO final-project report, written in the AGU journal LaTeX template.
`references.bib` holds its references. `plan.md` and `slides_outline.md` are planning notes for the
report and the talk; they are not part of the PDF.

`report.tex` holds the preamble, title block and bibliography. It pulls in each section from its own
file in `sections/` with `\input`, in this order:

| File | Section |
|---|---|
| `00_abstract.tex` | Abstract (and the commented-out draft-status note) |
| `01_introduction.tex` | 1 Introduction |
| `02_data.tex` | 2 Data |
| `03_methods.tex` | 3 Methods |
| `04_results.tex` | 4 Results |
| `05_generalization.tex` | 5 Generalization |
| `06_discussion.tex` | 6 Discussion |
| `07_conclusions.tex` | 7 Conclusions and outlook |
| `appendix_a_explored.tex` | Appendix A: methods explored and not reported |
| `appendix_b_windows.tex` | Appendix B: choice of drydown windows |
| `appendix_c_communication.tex` | Appendix C: communication |
| `09_author_contributions.tex` | Author Contributions (CRediT) |
| `10_ai_disclosure.tex` | AI-use disclosure |
| `11_reflections.tex` | Reflections |
| `12_open_research.tex` | Open Research |

Shared macros (`\tbd`, `\ds`, `\devfigs`, …) are defined in the `report.tex` preamble and work in
every section file. Paths in section files, such as figure paths, are relative to `docs/report/`, not
to `sections/`. Compile `report.tex`, not a section file.

## Build

From the repository root:

```sh
pixi run -e report report
```

This writes `output/report/report.pdf` (git-ignored).

To rebuild on every save, leave this running in a terminal (Ctrl-C stops it):

```sh
pixi run -e report report-watch
```

It builds once at start, then about two seconds after any `.tex`, `.bib` or `.cls` file anywhere
under `docs/report/` is saved, `sections/` included ([watchexec](https://github.com/watchexec/watchexec)).
Saving does nothing while the watcher is not running. In VS Code, a local, git-ignored
`.vscode/tasks.json` can start it whenever the folder opens: a shell task that runs the command above
with `"isBackground": true` and `"runOptions": { "runOn": "folderOpen" }`. VS Code asks once to allow
automatic tasks. A PDF tab open in VS Code
with the vscode-pdf extension reloads by itself. Build errors appear in that terminal. The `report` pixi environment contains only
[Tectonic](https://tectonic-typesetting.github.io) 0.17, a self-contained XeTeX engine that also runs
BibTeX. No system TeX installation is needed. The first build downloads the TeX packages it uses into
Tectonic's cache (`~/Library/Caches/Tectonic` on macOS, `~/.cache/Tectonic` on Linux), so it needs
network access; later builds work offline.

The figures for RQ1 (§4.1) are read from `output/reports/2015-2025_rq1/figures/paper/`, which
`scripts/evaluate/rq1.py` writes. If they are missing, the PDF shows a placeholder box instead.

Draft notes (yellow boxes) and red **TBD** markers show open items. Set `\shownotesfalse` in the
preamble to hide the notes; every marker must be gone before submission.

## Template provenance

`agujournal2025.cls` is copied unmodified from AGU's official template repository,
<https://github.com/AGU-Publications/agujournal2025-latex-template>, commit
`355052226d872cf6b9211c12b73b2ed2da133a7d` (2026-03-27), retrieved 2026-12-10. The report uses the
class's manuscript mode with the `final` option: single spacing and no line numbers. The class's
`published` option is not used, because it needs the STIX Two and FreeSans fonts installed on the
system. Citations use the class's apacite style: `\cite` for parenthetical and `\citeA` for in-text
citations.

`references.bib` was generated on 2026-12-10 from doi.org metadata (Crossref and DataCite) for each
DOI. Keys were renamed and `url` fields dropped. Acronyms and proper nouns in titles are braced so that
the style keeps their capitals.

## Slides

The final-talk deck is generated, not hand-edited: `docs/report/slides/build_deck.js` builds
`output/slides/final_talk.pptx` (16:9, for import into Google Slides) from the plan in
`docs/report/slides_outline.md`.

    pixi run -e report slides

The task installs the pinned builder (`pptxgenjs`, `jszip`; `docs/report/slides/package.json` and
`package-lock.json`, Node.js from the `report` environment) and writes the deck. It reads the report
figures and the RQ1 spread table (`tables/T9_within_between.csv`) from the git-ignored `output/reports/`
folders; anything missing becomes a dashed TBD box. Unsettled results (RQ2, RQ3, test regions, failure
case, compute) are TBD boxes until confirmed. Speaker notes carry the spoken points. Formatting follows Google
Slides' default Simple Light theme: 10 × 5.625 in, Arial, Google's layout names and placeholder
positions, and the Simple Light colours in the theme; content titles are 24 pt instead of 28 pt
because each is a one-sentence claim. Keynote does not
render the deck's native charts; PowerPoint and Google Slides do.

The first content slide shows Araki et al. (2025), Fig. 1
([doi:10.1029/2024GL111403](https://doi.org/10.1029/2024GL111403)), cited on the slide. The article is
CC BY-NC-ND, so the figure is shown whole and unmodified. The tracked image
`docs/report/slides/assets/araki2025_fig1.png` is the figure's own bounding box on page 2 of the
published PDF, rendered at 300 dpi:

    pixi exec --spec pymupdf python -c "import pymupdf,sys; pymupdf.open(sys.argv[1])[1].get_pixmap(dpi=300, clip=pymupdf.Rect(175,91,562,464)).save(sys.argv[2])" <Araki-2025.pdf> docs/report/slides/assets/araki2025_fig1.png
