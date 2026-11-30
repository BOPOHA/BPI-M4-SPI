.DEFAULT_GOAL := help
export PYTHONDONTWRITEBYTECODE := 1
export CGO_ENABLED := 0
export GOTOOLCHAIN := local
COPR_CLI ?= copr-cli
PROJECT := vorona/bpi-m4
PACKAGES := bpi-m4-spi bpi-m4-spi-tools
PACKAGE ?= all
GO ?= go
.PHONY: help configure build test test-firmware test-tools tools vet
help:
	@echo 'make configure; make build [PACKAGE=bpi-m4-spi|bpi-m4-spi-tools]; make test'
	@echo 'Native COPR: firmware (both RAM variants) and independent static Go tools.'
configure:
	@set -eu; registered=$$("$(COPR_CLI)" list-package-names "$(PROJECT)"); \
	for package in $(PACKAGES); do \
	  action=add-package-scm; \
	  if printf '%s\n' "$$registered" | grep -Fxq "$$package"; then action=edit-package-scm; fi; \
	  "$(COPR_CLI)" "$$action" --clone-url https://github.com/BOPOHA/BPI-M4-SPI.git \
	    --commit main --spec "packaging/$$package.spec" --method make_srpm \
	    --name "$$package" --webhook-rebuild off "$(PROJECT)"; \
	done
build:
	@set -eu; case "$(PACKAGE)" in \
	  all) packages='$(PACKAGES)' ;; \
	  bpi-m4-spi|bpi-m4-spi-tools) packages='$(PACKAGE)' ;; \
	  *) echo 'Unknown PACKAGE' >&2; exit 1 ;; \
	esac; for package in $$packages; do \
	  "$(COPR_CLI)" build-package --nowait -r fedora-45-aarch64 --name "$$package" "$(PROJECT)"; \
	done
# Local userspace tool only; boot firmware is built in native COPR.
tools:
	mkdir -p bin
	$(GO) build -buildvcs=false -trimpath -ldflags='-s -w' -o bin/bpi-m4-spi-image ./cmd/bpi-m4-spi-image
vet:
	$(GO) vet ./cmd/bpi-m4-spi-image
test: test-firmware test-tools vet
test-firmware:
	python3 -m unittest discover -s tests -p 'test_*boot*.py' -v
test-tools:
	bash -n scripts/bpi-m4-spi
	python3 -m unittest discover -s tests -p 'test_spi_update.py' -v
