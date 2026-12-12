# Common commands. `make` alone lists them. Everything runs in Docker (nothing to install).

.DEFAULT_GOAL := help
.PHONY: help build core core-amd64 test regress regress-pages readers bench bump tag github-release

help: ## List the commands
	@awk 'BEGIN {FS = ":.*## "} /^[a-z0-9-]+:.*## / {printf "  make %-11s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

build: ## The image, rtlbook:dev
	docker build -f docker/Dockerfile -t rtlbook:dev .

core: ## The same image as rtlbook:core, the name other projects build on
	docker build -f docker/Dockerfile --target core -t rtlbook:core .

core-amd64: ## The image for linux/amd64 hosts, rtlbook:core-amd64 (emulated, so slower, on Apple Silicon)
	docker buildx build --platform linux/amd64 -f docker/Dockerfile --target core -t rtlbook:core-amd64 --load .

test: ## Run the tests in rtlbook:dev (tests that need PDFs in input/ run when they are there)
	docker run --rm -v "$$PWD":/app -w /app --entrypoint python rtlbook:dev -m pytest -q -p no:cacheprovider tests

regress: ## Each book of bench/regress-books.json (and input/'s) against its last output: make regress [SAVE=1] [BOOK=name]
	docker run --rm -v "$$PWD":/app -w /app --user "$$(id -u):$$(id -g)" --entrypoint rtlbook rtlbook:dev regress \
		$(if $(SAVE),--save) $(if $(BOOK),--book $(BOOK))

regress-pages: ## The public-domain books' pages, read from their PDFs, into regress-data/ (rtlbook-regress), committed there and pinned
	@test -d regress-data/.git || git clone git@github.com:ardeshirj/rtlbook-regress.git regress-data
	docker run --rm -v "$$PWD":/app -w /app --user "$$(id -u):$$(id -g)" --entrypoint rtlbook rtlbook:dev regress \
		--save-pages $(if $(BOOK),--book $(BOOK))
	v=$$(sed -n 's/^version = "\(.*\)"$$/\1/p' pyproject.toml); cd regress-data && git add -A && \
		(git diff --cached --quiet || git commit -q -m "Pages saved by rtlbook $$v") && git rev-parse HEAD > ../bench/regress-data.txt
	@echo "regress-data at $$(cat bench/regress-data.txt): push it (cd regress-data && git push), then commit bench/regress-data.txt"

readers: ## The scorecard's other readers (Hezar, WeightedAI): rtlbook:readers, on rtlbook:dev
	docker build -f docker/Dockerfile.readers -t rtlbook:readers .

# Tesseract and ParisaOCR run in rtlbook's own image; the other readers in rtlbook:readers (its size counts all of them)
BENCH_READER = $(or $(READER),tesseract)
BENCH_IMAGE = $(if $(filter tesseract parisaocr,$(BENCH_READER)),rtlbook:dev,rtlbook:readers)
BENCH_SIZE = $(if $(filter tesseract parisaocr,$(BENCH_READER)),rtlbook:core,rtlbook:readers)

bench: ## The scorecard (ROADMAP.md), added to bench/results.jsonl and bench/README.md: make bench SET=path/to/set [READER=parisaocr]
	docker run --rm -v "$$PWD":/app -w /app $(if $(SET),-v "$(abspath $(SET))":/sets/$(notdir $(abspath $(SET))):ro) \
		--entrypoint rtlbook $(BENCH_IMAGE) bench --reader $(BENCH_READER) \
		$(if $(SET),--set /sets/$(notdir $(abspath $(SET)))) --save bench/results.jsonl \
		--image-mb $$(docker image inspect $(BENCH_SIZE) --format '{{.Size}}' | awk '{print int($$1 / 1e6)}') \
		--commit $$(git describe --always --dirty)

bump: ## Set the version in pyproject.toml, __init__.py and uv.lock: make bump V=0.6.0
	tools/release bump $(V)

tag: ## Tag the committed version on this commit as vX.Y.Z (optional NOTE="…"); push it yourself
	tools/release tag "$(NOTE)"

github-release: ## By hand, if CI's release job failed: a tag's GitHub Release, notes from CHANGELOG.md (V=0.12.2)
	tools/release github $(V)
