# rtlbook — notes for AI assistants and contributors

rtlbook converts PDF books in right-to-left languages (Persian first) into EPUB 3, its only output, for Readium-based
readers (such as Thorium); device formats (Kindle, Kobo) are out of scope. This repo is public.

Where things are: `README.md` (the short version, how to release), `docs/USAGE.md` (every option and command),
`bench/README.md` (how the engine is measured), `docs/DESIGN.md` (the engine today, short, with its diagram;
earlier decisions in full: `git show 9fb3150:docs/HISTORY.md`, troubleshooting notes: `git show
22c957e:docs/LESSONS.md`), `docs/ROADMAP.md` (plans, in FarsiEPUB's shared sections), `CHANGELOG.md` (versions,
when to raise which number), `make` (targets: build, test, core, …).

## Running things
- Everything runs in Docker: `make build`, then the `./rtlbook` wrapper, which sees only this folder, so inputs go in
  `input/` (`input/public-domain/` for public-domain scans, `input/test/` for the rest, records in `input/BOOKS.md`).
  Tests: `make test` (tests needing PDFs in `input/` run when they are there).
- **Sandbox** off since 2026-12-17 (`"enabled": false` in the committed `.claude/settings.json`, its rules kept:
  turning it back on is that one value); it blocked more than it helped (a proxy cutting downloads short, keys
  hidden). If it's turned back on, add once to `~/.claude/settings.json` on a new Mac (merged; repositories side by
  side in `~/Github/`):
  `{"sandbox": {"filesystem": {"allowRead": ["~/.docker", "~/Github/rtlbook"], "allowWrite": ["~/.docker/buildx", "~/.docker/contexts", "~/Github/rtlbook"]}}}`

## Conventions
- **No book text in git**, nor the user's name. `input/` and `output/` are git-ignored; tests use made-up Persian
  sentences. The only real text is public-domain ground truth in `tests/data/` (author dead 70+ years, checked
  first), never scans or PDFs.
- **Measure OCR or text changes** with `rtlbook eval` and `tests/test_ground_truth.py`; keep or beat the baselines in
  `tests/data/*/README.md`. Run `make regress` before and after: every changed paragraph is looked at
  (`output/regress/report.html`) before `make regress SAVE=1`. The snapshot tests (`make test`, CI) run it from the
  saved pages in `bench/regress/<book>/`: after an OCR change, `make regress-pages` too, in the same commit. The
  full regression (the books with public scans, from their PDFs, a job each) runs in CI on every push, more letters
  or words wrong failing it (a slowdown only reported, as GitHub's processors vary); code it already passed on (a
  release's tag) reuses that result (below); a push of docs only (docs/, .md files) runs no CI.
- **A regression book** is one folder, `bench/regress/<book>/` (`bench/regress/README.md` says what is kept where): nothing of
  a book goes anywhere else in git.
- **Saved pages** (`bench/regress/<book>/pages/`) and a book's checked text (`reference.txt` there) are book text in
  this public repo: only public-domain books, checked before every commit that adds or changes one. Its PDF is in
  `input/public-domain/` (never `input/test/`); the author died 70+ years ago, and so did every editor, translator or
  annotator whose text is on the saved pages (leave a later edition's notes or index out by the page range in its
  `book.json`); a reprint or plain retyping adds nothing new; it's recorded in `input/BOOKS.md` and has its row, with
  the reason, in `bench/regress/README.md`. If any of it is unknown, ask. Only what `make regress-pages` wrote: no
  PDFs, images or edits by hand.
- **A regression book's scan** is fetched from FarsiEPUB's copy of it, named by its SHA-256 (`url` and `sha256` in
  its `book.json`; `source`, where it came from, is a record and never fetched; DESIGN.md 4.10). A new book gets all
  three; the copy is put there from FarsiEPUB's repository, before its `book.json` names it.
- Experiments go in `output/poc/<NN>-<name>/` (git-ignored); keep outcomes, with numbers, in the commit that
  acts on them and a line in `DESIGN.md`, never citing those folders.
- `DESIGN.md` says in a few lines a stage how the engine works now; a change's reasons and numbers go in its
  commit message and `CHANGELOG.md`, and a line in `DESIGN.md` when they decide how it works. Plans go in
  `ROADMAP.md` and move to `DESIGN.md` when shipped. Diagram: `docs/diagrams/diagrams.py`, `make diagrams`.
  Both are public: no private service or library plans, no admin or visitor details; naming and linking FarsiEPUB
  (RTLBook is its product) is fine.
- **General rules, not one book's.** The engine follows what print has in common (a standard typesetting
  convention, or a layout seen in more than one book), never one PDF's habit: a single book's quirks (its sign-off
  lines, an odd font, digits it misreads) are fixed for that book with `convert --corrections` on FarsiEPUB's side,
  not with a new rule. A rule found on one book is tried on the others (the regression, the local books) before it's
  kept, and asked about first when only one book needs it. Every page is OCR'd (the PDF's text layer isn't used).
  The same holds for what FarsiEPUB asks for: a feature goes in only when any user of the engine would use it (an
  option, an output, a documented behaviour), judged on RTLBook's own terms; what only FarsiEPUB's way of working
  needs stays on its side.
- **Versions:** each version goes in `CHANGELOG.md`; docs and experiments need none. The version is
  only the tag, written into the image when it's built (no bump, no version commit). To release: date the version's
  section, commit and push; once main's CI passed on its code (the full regression is the green light; the dated section is docs, so the run
  is its last code commit's), `make tag
  V=x.y.z`, then `git push origin vX.Y.Z`. The tag's CI checks again (the full regression reused from main's on that
  commit) and publishes only if every check passes (the image, the Release, then `bench/releases/vX.Y.Z.json`
  committed to main); a failed tag stays unreleased, so fix it and release the next version. The full regression is
  rtlbook's own: other projects don't need it yet.
