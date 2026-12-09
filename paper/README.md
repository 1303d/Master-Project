# paper/ — Section B final report (IEEE conference, 6 pages)

- `main.tex` — the paper. Every number has a `% src:` comment with its repo file.
- `refs.bib` — 22 verified references (21 cited).
- `fig_look_inside.png` — Fig. 4, one frame of `docs/media/rolesmith-demo.gif` (sample data only, no blur in the crop).
- `data/role_stability_displayed.csv` — Fig. 3 data, made by `data/make_role_stability.py` from
  `reports/integration/map_followups.json` (run from the repo root: `py paper/data/make_role_stability.py`).
- `OUTLINE.md` — the approved outline and the fact map.
- `overleaf.zip` — upload to Overleaf (New project → Upload project). Compiles with the default **pdfLaTeX**.

Local build (TeX Live / TinyTeX / MiKTeX): `pdflatex main && bibtex main && pdflatex main && pdflatex main`.
