.DEFAULT_GOAL := help
export PYTHONDONTWRITEBYTECODE := 1
COPR_CLI ?= copr-cli
PROJECT := vorona/bpi-m4
PACKAGE := bpi-m4-spi
.PHONY: help configure build test clean
help:
	@echo 'make configure; make build; make test; make clean'
	@echo 'Native COPR firmware RPM contains both RAM variants.'
configure:
	@set -eu; registered=$$("$(COPR_CLI)" list-package-names "$(PROJECT)"); \
	action=add-package-scm; \
	if printf '%s\n' "$$registered" | grep -Fxq "$(PACKAGE)"; then action=edit-package-scm; fi; \
	"$(COPR_CLI)" "$$action" --clone-url https://github.com/BOPOHA/BPI-M4-SPI.git \
	  --commit main --spec packaging/bpi-m4-spi.spec --method make_srpm \
	  --name "$(PACKAGE)" --webhook-rebuild off "$(PROJECT)"
build:
	"$(COPR_CLI)" build-package --nowait -r fedora-45-aarch64 --name "$(PACKAGE)" "$(PROJECT)"
test:
	python3 -m unittest discover -s tests -p 'test_*boot*.py' -v

clean:
	rm -rf -- cache work out
	find tests -type d -name __pycache__ -prune -exec rm -rf -- {} +
