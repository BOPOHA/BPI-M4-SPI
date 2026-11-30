.DEFAULT_GOAL := help
export PYTHONDONTWRITEBYTECODE := 1
COPR_CLI ?= copr-cli
PROJECT := vorona/bpi-m4
.PHONY: help configure build test
help:
	@echo 'make configure; make build; make test'
	@echo 'COPR builds both RAM variants in one native fedora-45-aarch64 RPM.'
configure:
	"$(COPR_CLI)" add-package-scm --clone-url https://github.com/BOPOHA/BPI-M4-SPI.git \
	  --commit main --spec packaging/bpi-m4-spi.spec --method make_srpm \
	  --name bpi-m4-spi --webhook-rebuild off "$(PROJECT)"
build:
	"$(COPR_CLI)" build-package --nowait -r fedora-45-aarch64 --name bpi-m4-spi "$(PROJECT)"
test:
	bash -n scripts/bpi-m4-spi
	python3 -m unittest discover -s tests -v
