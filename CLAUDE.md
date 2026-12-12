# rtlbook — notes for AI assistants and contributors

rtlbook converts PDF books in right-to-left languages (Persian first) into EPUB 3, its only output, for Readium-based
readers (such as Thorium); device formats (Kindle, Kobo) are out of scope. This repo is public.

Where things are: `README.md` (usage), `docs/DESIGN.md` (the engine as built, dated decisions), `docs/ROADMAP.md`
(plans, in FarsiEPUB's shared sections), `docs/LESSONS.md` (troubleshooting), `CHANGELOG.md` (versions, when to bump,
`make bump` / `make tag`), `make` (targets: build, test, core, …).

## Running things
- Everything runs in Docker: `make build`, then the `./rtlbook` wrapper, which sees only this folder, so inputs go in
  `input/` (`input/public-domain/` for public-domain scans, `input/test/` for the rest, records in `input/BOOKS.md`).
  Tests: `make test` (tests needing PDFs in `input/` run when they are there).
- **Sandbox** (2026-11-11): on, from the committed `.claude/settings.json`. On a new Mac add once to
  `~/.claude/settings.json` (merged; repositories side by side in `~/Github/`):
  `{"sandbox": {"filesystem": {"allowRead": ["~/.docker", "~/Github/rtlbook"], "allowWrite": ["~/.docker/buildx", "~/.docker/contexts", "~/Github/rtlbook"]}}}`

## Conventions
- **No book text in git**, nor the user's name. `input/` and `output/` are git-ignored; tests use made-up Persian
  sentences. The only real text is public-domain ground truth in `tests/data/` (author dead 70+ years, checked
  first), never scans or PDFs.
- **Measure OCR or text changes** with `rtlbook eval` and `tests/test_ground_truth.py`; keep or beat the baselines in
  `tests/data/*/README.md`. Run `make regress` before and after: every changed paragraph is looked at
  (`output/regress/report.html`) before `make regress SAVE=1`. CI runs it from the saved pages in rtlbook-regress: after
  an OCR change, `make regress-pages` too, and push that repository before this one. It is public: only
  public-domain books go in, checked first (its `CLAUDE.md`).
- Experiments go in `output/poc/<NN>-<name>/` (git-ignored); keep outcomes, with numbers, in `DESIGN.md` or
  `LESSONS.md`, never citing those folders.
- `DESIGN.md` holds only the built (or dropped) engine; plans go in `ROADMAP.md` and move to `DESIGN.md` when shipped.
  Both are public: no private service or library plans, no admin or visitor details; naming and linking FarsiEPUB
  (RTLBook is its product) is fine.
- Simple, general rules over per-PDF special cases; every page is OCR'd (the PDF's text layer isn't used).
- **Versions:** each version goes in `CHANGELOG.md`; docs, experiments and training tools need none.
