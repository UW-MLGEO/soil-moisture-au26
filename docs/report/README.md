# Final report

`report.tex` is the MLGEO final-project report, written in the AGU journal LaTeX template.
`references.bib` holds its references. `plan.md` holds planning notes for the
report and the talk; it is not part of the PDF.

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
| `appendix_c_compute.tex` | Appendix C: compute |
| `appendix_d_communication.tex` | Appendix D: communication |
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

This writes `docs/report/report.pdf` (tracked in git).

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
