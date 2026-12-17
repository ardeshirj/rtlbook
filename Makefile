# Common commands. `make` alone lists them. Everything runs in Docker (nothing to install).

.DEFAULT_GOAL := help
.PHONY: help build core core-amd64 test regress regress-pages readers bench bench-page tag github-release

# The version the image prints: git describe's (the last tag, the commits since it), as CI's builds other than a tag
VERSION := $(shell git describe --tags --match 'v[0-9]*' --dirty 2>/dev/null | sed 's/^v//')
VERSION_ARG = --build-arg RTLBOOK_VERSION=$(or $(VERSION),dev)

help: ## List the commands
	@awk 'BEGIN {FS = ":.*## "} /^[a-z0-9-]+:.*## / {printf "  make %-11s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

build: ## The image, rtlbook:dev
	docker build -f docker/Dockerfile $(VERSION_ARG) -t rtlbook:dev .

core: ## The same image as rtlbook:core, the name other projects build on
	docker build -f docker/Dockerfile --target core $(VERSION_ARG) -t rtlbook:core .

core-amd64: ## The image for linux/amd64 hosts, rtlbook:core-amd64 (emulated, so slower, on Apple Silicon)
	docker buildx build --platform linux/amd64 -f docker/Dockerfile --target core $(VERSION_ARG) -t rtlbook:core-amd64 --load .

test: ## Run the tests in rtlbook:dev (tests that need PDFs in input/ run when they are there)
	docker run --rm -v "$$PWD":/app -w /app --entrypoint python rtlbook:dev -m pytest -q -p no:cacheprovider tests

regress: ## Each book of bench/regress/ (and input/regress-books.json's) against its last output: make regress [SAVE=1] [BOOK=name]
	docker run --rm -v "$$PWD":/app -w /app --user "$$(id -u):$$(id -g)" --entrypoint rtlbook rtlbook:dev regress \
		$(if $(SAVE),--save) $(if $(BOOK),--book $(BOOK))

regress-pages: ## The public-domain books' pages, read from their PDFs, into bench/regress/<book>/ (what CI converts from; public domain only, CLAUDE.md)
	docker run --rm -v "$$PWD":/app -w /app --user "$$(id -u):$$(id -g)" --entrypoint rtlbook rtlbook:dev regress \
		--save-pages $(if $(BOOK),--book $(BOOK))

readers: ## The scorecard's other readers (Hezar, WeightedAI, Ketab OCR, Bina): rtlbook:readers, on rtlbook:dev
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

comma := ,
compare-readers: ## Scan readers on the regression's books with a checked text, a record each in bench/readers/: make compare-readers READERS=parisaocr,tesseract [BOOK=name] [JOBS=1]
	@test -n "$(READERS)" || { echo "make compare-readers READERS=parisaocr,tesseract,ketab [BOOK=name] [JOBS=n]"; exit 2; }
	for r in $(subst $(comma), ,$(READERS)); do \
		case $$r in tesseract|parisaocr) image=rtlbook:dev; size=rtlbook:core;; *) image=rtlbook:readers; size=rtlbook:readers;; esac; \
		docker run --rm -v "$$PWD":/app -w /app --user "$$(id -u):$$(id -g)" --entrypoint rtlbook $$image regress \
			--readers $$r $(if $(BOOK),--book $(BOOK)) $(if $(JOBS),-j $(JOBS)) --commit $$(git describe --always --dirty) \
			--image-mb $$(docker image inspect $$size --format '{{.Size}}' | awk '{print int($$1 / 1e6)}') || exit 1; \
	done

bench-page: ## The releases' numbers (bench/releases/) as graphs, a line per book, then the readers on the same books (bench/readers/): output/releases.html
	docker run --rm -v "$$PWD":/app -w /app --user "$$(id -u):$$(id -g)" --entrypoint rtlbook rtlbook:dev releases

tag: ## Tag a release: make tag V=0.6.0 NOTE="…" (its dated CHANGELOG section pushed, CI passed), then git push origin v0.6.0
	tools/release tag "$(V)" "$(NOTE)"

github-release: ## By hand, if CI's release step failed: a tag's GitHub Release, notes from CHANGELOG.md (V=0.12.2)
	tools/release github $(V)
