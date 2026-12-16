# CF Conventions documentation build
#
# Contents
#   1. User configuration
#   2. Internal configuration
#   3. Public targets
#   4. Internal targets
#   5. Public reference: help and info
#
# Use make help for available operations and make info for effective settings.
# User configuration can be overridden on the command line or in the environment.


# ========================================================================
# 1. User configuration
# ========================================================================

# --- General ---

# Show operation messages by default; set VERBOSE=1 to echo build commands.
VERBOSE ?= 0


# --- Build directories ---

# Default output directory for distribution-ready artifacts.
BUILD_DIR ?= build

# Working directory for intermediate build and workflow resources.
# Directory settings can be overridden independently; paths must not contain whitespace.
# Use the same settings for subsequent builds, checks and cleaning.
BUILD_WORK_DIR ?= .build-work

# Per-document conversion settings and successful-build receipts.
# Use separate working directories for concurrent make invocations.
BUILD_CONFIG_DIR ?= $(BUILD_WORK_DIR)/config

# Document-specific output directories, independently configurable.
MAIN_DOC_BUILD_DIR ?= $(BUILD_DIR)
CONF_DOC_BUILD_DIR ?= $(BUILD_DIR)


# --- Document rendering and presentation ---

# Document rendering mode: DRAFT, RC or FINAL.
DOC_STATUS ?= DRAFT

# CF Conventions uses a custom PDF theme; CF Conformance uses the default.
MAIN_DOC_PDF_THEME ?= $(PDF_THEME_DIR)/default-theme-CF-version.yml

# Additional user-supplied conversion options.
ADOC_EXTRA_OPTS ?=


# --- Tools and commands ---

# External commands may be overridden through the environment or command line.
RUBY ?= ruby
PYTHON ?= python3
BASH ?= bash

# AsciiDoc converters. Ruby -S locates the PDF executable where available.
# Alternatively: ASCIIDOCTOR_PDF='asciidoctor -r asciidoctor-pdf'
ASCIIDOCTOR ?= asciidoctor
ASCIIDOCTOR_PDF ?= $(RUBY) -S asciidoctor-pdf

# Graphviz and link validation.
DOT ?= dot
LYCHEE ?= lychee


# --- Build provenance ---

# Identify a known CI environment; otherwise the context is unknown.
# Explicit settings remain available for other build environments.
ifeq ($(GITHUB_ACTIONS),true)
  BUILD_CONTEXT ?= GitHub Actions
else ifeq ($(CI),true)
  BUILD_CONTEXT ?= CI
else
  BUILD_CONTEXT ?= UNKNOWN
endif

# AUTO values are resolved in Section 2.
BUILD_REF ?= AUTO
BUILD_REPOSITORY ?= AUTO
BUILD_REVISION ?= AUTO
BUILD_TIMESTAMP ?= AUTO


# --- Link validation ---

# Generated link validation report and Lychee configuration.
TESTS_DIR ?= $(BUILD_WORK_DIR)/tests
LYCHEE_CONFIG_FILE ?= .lychee/config.toml
LYCHEE_REPORT_FILE ?= $(TESTS_DIR)/lychee.md

# Interactive progress for local builds.
# Detailed, non-interactive output for CI logs.
ifneq ($(filter true,$(CI) $(GITHUB_ACTIONS)),)
  LYCHEE_DISPLAY_OPTS ?= --mode plain --no-progress -vv
else
  LYCHEE_DISPLAY_OPTS ?= --mode color
endif

# Additional link validation and exclusion options.
LYCHEE_OPTS ?=
LYCHEE_EXCLUDE ?=


# --- Zenodo synchronisation ---

# zenodo-record.json is the authoritative local record.
# The Python script expects the reviewed artifacts in one directory.
# If document output directories differ, collect the reviewed PDFs in a
# common directory and set ZENODO_ARTIFACT_DIR to that directory.
# Remote operations require ZENODO_DEPOSIT_ID and ZENODO_ACCESS_TOKEN.
# Create a personal access token with the deposit:write scope.
# The Python CLI also supports explicit fetch, diff and import for remote
# metadata enrichment. Use scripts/zenodo.py --help for its advanced interface.
# Use matching --remote and --remote-files paths for fetch and import.
ZENODO_WORK_DIR ?= $(BUILD_WORK_DIR)/zenodo
ZENODO_ARTIFACT_DIR ?= $(BUILD_DIR)

# Set to 1 to preview the push without changing the remote draft.
ZENODO_DRY_RUN ?= 0


# ========================================================================
# 2. Internal configuration
# ========================================================================

# --- Command echo control ---

# Keep this prefix in recipes only, not in converter commands or tracked settings.
ifeq ($(VERBOSE),1)
  Q :=
else
  Q := @
endif


# --- Document sources and dependencies ---

# CF Conventions document

MAIN_DOC := cf-conventions
MAIN_DOC_SRC := $(MAIN_DOC).adoc

# Included AsciiDoc files: metadata, chapters, appendices,
# revision history and bibliography.
MAIN_DOC_INC := version toc-extra authors about-authors
MAIN_DOC_INC += ch01 ch02 ch03 ch04 ch05 ch06 ch07 ch08 ch09
MAIN_DOC_INC += appa appb appc appd appe appf appg apph appi appj appk appl appm
MAIN_DOC_INC += history bibliography
MAIN_DOC_INC := $(addsuffix .adoc,$(MAIN_DOC_INC))

# Static image dependencies.
MAIN_DOC_IMG_STATIC := NFFFFFF-1.0.png cc-zero.svg
MAIN_DOC_IMG_STATIC += ci_1d_interpolation_subarea.svg ci_2d_interpolation_subarea.svg
MAIN_DOC_IMG_STATIC += ci_bounds_interpolation.svg ci_dimensions_overview.svg
MAIN_DOC_IMG_STATIC += ci_interpolation_coefficients.svg ci_interpolation_subarea_generation_process.svg
MAIN_DOC_IMG_STATIC += ci_quadratic1.svg ci_quadratic2.svg ci_quadratic3.svg
MAIN_DOC_IMG_STATIC += mesh_figure.svg
MAIN_DOC_IMG_STATIC += order_horizontal_bounds__1D_coord_variables.svg
MAIN_DOC_IMG_STATIC += order_horizontal_bounds__2D_coord_variables.svg

# SVG figures generated from Graphviz sources in the source tree.
MAIN_DOC_IMG_BLD := cfdm_cf_concepts.svg cfdm_coordinate_reference.svg
MAIN_DOC_IMG_BLD += cfdm_coordinates.svg cfdm_field.svg

# Complete source dependencies, shared by all output formats.
MAIN_DOC_IMG := $(addprefix images/,$(MAIN_DOC_IMG_STATIC) $(MAIN_DOC_IMG_BLD))
MAIN_DOC_DEPS := $(MAIN_DOC_SRC) $(MAIN_DOC_INC) $(MAIN_DOC_IMG)


# CF Conformance document

CONF_DOC := conformance
CONF_DOC_SRC := $(CONF_DOC).adoc
CONF_DOC_INC := version.adoc
CONF_DOC_DEPS := $(CONF_DOC_SRC) $(CONF_DOC_INC)


# --- Document presentation resources ---

THEMES_DIR := themes

# HTML resources
HTML_THEME_DIR := $(THEMES_DIR)/html

# Shared fragments embedded by Asciidoctor in both HTML documents.
# Edit these files directly, retaining Asciidoctor's docinfo filenames.
HTML_DOCINFO_FILES := $(HTML_THEME_DIR)/docinfo.html \
                      $(HTML_THEME_DIR)/docinfo-footer.html

# PDF resources
PDF_THEME_DIR := $(THEMES_DIR)/pdf


# --- Derived release attributes ---

# Canonical release metadata, read from version.adoc.
DOC_VERSION := $(shell sed -n 's/^:version:[[:space:]]*//p' version.adoc | head -n1)
DOC_RELEASE_DATE_ISO := $(shell sed -n 's/^:release-date-iso:[[:space:]]*//p' version.adoc | head -n1)
DOC_DOI := $(shell sed -n 's/^:doi:[[:space:]]*//p' version.adoc | head -n1)
DOC_PUBLISHER := $(shell sed -n 's/^:publisher:[[:space:]]*//p' version.adoc | head -n1)

# GNU date format strings: date only for FINAL, UTC time otherwise.
ifeq ($(DOC_STATUS),FINAL)
  DOC_RELEASE_DATE_FMT := +%d&\#160;%B,&\#160;%Y
else
  DOC_RELEASE_DATE_FMT := +%d&\#160;%B,&\#160;%Y&\#160;%H:%M:%SZ
endif

# Human-readable release date and citation year.
DOC_RELEASE_DATE_TEXT := $(shell LC_ALL=C date -u -d "$(DOC_RELEASE_DATE_ISO)" "$(DOC_RELEASE_DATE_FMT)")
DOC_RELEASE_DATE_YEAR := $(shell LC_ALL=C date -u -d "$(DOC_RELEASE_DATE_ISO)" '+%Y')


# --- Build provenance resolution ---

# Remember whether the timestamp was requested explicitly or resolved automatically.
BUILD_TIMESTAMP_REQUEST := $(BUILD_TIMESTAMP)

# Build timestamp (UTC ISO 8601)
ifeq ($(BUILD_TIMESTAMP),AUTO)
  override BUILD_TIMESTAMP != LC_ALL=C date -u +%Y-%m-%dT%H:%M:%SZ
endif

# Git metadata describing the checked-out source, independent of CI.
GIT_COMMIT := $(shell git rev-parse --verify HEAD 2>/dev/null || printf '%s\n' UNKNOWN)
GIT_DESCRIPTION := $(shell git describe --tags --always --dirty 2>/dev/null || printf '%s\n' UNKNOWN)
GIT_COMMIT_DATE := $(shell git show -s --format=%cI HEAD 2>/dev/null || printf '%s\n' UNKNOWN)
# Determine the state of tracked files in the Git worktree.
GIT_STATUS := $(shell git status --porcelain --untracked-files=no 2>/dev/null || printf '%s\n' UNKNOWN)

ifeq ($(GIT_STATUS),UNKNOWN)
  GIT_WORKTREE := UNKNOWN
else
  GIT_WORKTREE := $(if $(GIT_STATUS),dirty,clean)
endif

# Use a full commit ID and retain the dirty marker for modified tracked files.
# Explicit revision values are preserved for externally managed builds.
ifeq ($(BUILD_REVISION),AUTO)
  ifeq ($(GIT_COMMIT),UNKNOWN)
    override BUILD_REVISION := UNKNOWN
  else ifeq ($(GIT_WORKTREE),dirty)
    override BUILD_REVISION := $(GIT_COMMIT)-dirty
  else ifeq ($(GIT_WORKTREE),UNKNOWN)
    override BUILD_REVISION := $(GIT_COMMIT)-unknown
  else
    override BUILD_REVISION := $(GIT_COMMIT)
  endif
endif

# Git cannot identify the original branch when HEAD is detached.
ifeq ($(BUILD_REF),AUTO)
  ifeq ($(GIT_COMMIT),UNKNOWN)
    override BUILD_REF := UNKNOWN
  else
    override BUILD_REF != git symbolic-ref --quiet --short HEAD 2>/dev/null || printf '%s\n' DETACHED
  endif
endif

# Prefer the current branch's configured remote; fall back to origin when
# there is no tracking remote (including detached CI checkouts).
ifeq ($(BUILD_REPOSITORY),AUTO)
  override BUILD_REPOSITORY != ( \
    BR="$$(git symbolic-ref --quiet --short HEAD 2>/dev/null || true)"; \
    REM="$$(git config --get "branch.$$BR.remote" 2>/dev/null || true)"; \
    if test -z "$$REM" || test "$$REM" = "."; then REM=origin; fi; \
    git remote get-url "$$REM" 2>/dev/null || printf '%s\n' UNKNOWN; \
  )
endif


# --- Document conversion commands ---

# Common converter options and document attributes.
ADOC_OPTS = --failure-level=WARN --verbose --trace

# Document release attributes.
ADOC_OPTS += -a doc-status="$(DOC_STATUS)" \
             -a release-date-text="$(DOC_RELEASE_DATE_TEXT)"
ifeq ($(DOC_STATUS),FINAL)
  ADOC_OPTS += -a release-date-year="$(DOC_RELEASE_DATE_YEAR)"
endif

# Build provenance attributes.
ADOC_OPTS += -a build-context="$(BUILD_CONTEXT)" \
             -a build-ref="$(BUILD_REF)" \
             -a build-repository="$(BUILD_REPOSITORY)" \
             -a build-revision="$(BUILD_REVISION)" \
             -a build-timestamp="$(BUILD_TIMESTAMP)"

# Standalone HTML: embedded images, no external web fonts, shared docinfo.
ADOC_HTML_OPTS := -b html5 \
                  -a data-uri \
                  -a 'webfonts!' \
                  -a docinfo=shared \
                  -a docinfodir="$(abspath $(HTML_THEME_DIR))"

# Explicit PDF backend also supports asciidoctor with the PDF extension.
ADOC_PDF_OPTS := -b pdf -d book
MAIN_DOC_PDF_OPTS := -a pdf-theme="$(MAIN_DOC_PDF_THEME)"

# Complete conversion commands, also used to track effective configuration.
# Keep the four commands explicit and share them with the conversion rules.
MAIN_DOC_HTML_CMD = $(ASCIIDOCTOR) \
    $(ADOC_OPTS) $(ADOC_HTML_OPTS) $(ADOC_EXTRA_OPTS) \
    $(MAIN_DOC_SRC) -D "$(MAIN_DOC_BUILD_DIR)" -o "$(abspath $(MAIN_DOC_BUILD_DIR)/$(MAIN_DOC).html)"
CONF_DOC_HTML_CMD = $(ASCIIDOCTOR) \
    $(ADOC_OPTS) $(ADOC_HTML_OPTS) $(ADOC_EXTRA_OPTS) \
    $(CONF_DOC_SRC) -D "$(CONF_DOC_BUILD_DIR)" -o "$(abspath $(CONF_DOC_BUILD_DIR)/$(CONF_DOC).html)"
MAIN_DOC_PDF_CMD = $(ASCIIDOCTOR_PDF) \
    $(ADOC_OPTS) $(ADOC_PDF_OPTS) $(MAIN_DOC_PDF_OPTS) $(ADOC_EXTRA_OPTS) \
    $(MAIN_DOC_SRC) -D "$(MAIN_DOC_BUILD_DIR)" -o "$(abspath $(MAIN_DOC_BUILD_DIR)/$(MAIN_DOC).pdf)"
CONF_DOC_PDF_CMD = $(ASCIIDOCTOR_PDF) \
    $(ADOC_OPTS) $(ADOC_PDF_OPTS) $(ADOC_EXTRA_OPTS) \
    $(CONF_DOC_SRC) -D "$(CONF_DOC_BUILD_DIR)" -o "$(abspath $(CONF_DOC_BUILD_DIR)/$(CONF_DOC).pdf)"


# --- Build configuration tracking ---

# Configuration files act as ordinary dependencies of their output documents.
MAIN_DOC_HTML_CONFIG_FILE := $(BUILD_CONFIG_DIR)/$(MAIN_DOC).html.json
MAIN_DOC_PDF_CONFIG_FILE := $(BUILD_CONFIG_DIR)/$(MAIN_DOC).pdf.json
CONF_DOC_HTML_CONFIG_FILE := $(BUILD_CONFIG_DIR)/$(CONF_DOC).html.json
CONF_DOC_PDF_CONFIG_FILE := $(BUILD_CONFIG_DIR)/$(CONF_DOC).pdf.json

# Recheck effective settings on every requested build. The helper rewrites
# each configuration file only when its command or successful artifact differs.
# Automatic timestamps do not invalidate otherwise up-to-date documents.
BUILD_CONFIG_TIMESTAMP_OPTS = $(if $(filter AUTO,$(BUILD_TIMESTAMP_REQUEST)),--auto-timestamp "$(BUILD_TIMESTAMP)")


# --- Zenodo command ---

ZENODO_MODE = $(if $(filter 1,$(ZENODO_DRY_RUN)),--dry-run,--execute)

# Shared options for the existing Zenodo CLI.
ZENODO = $(PYTHON) scripts/zenodo.py --artifact-dir="$(ZENODO_ARTIFACT_DIR)" \
    --remote="$(ZENODO_WORK_DIR)/zenodo-record-draft-remote.json" \
    --remote-files="$(ZENODO_WORK_DIR)/zenodo-files-remote.json" \
    --output="$(ZENODO_WORK_DIR)/zenodo-record-draft-deposit.json"


# --- Configuration constraints ---

# An empty directory setting could turn a relative target into an absolute
# path. Reject it before executing any recipe, including clean.
# GNU Make uses whitespace to separate target and prerequisite names.
BUILD_DIR_VARS := BUILD_DIR BUILD_WORK_DIR BUILD_CONFIG_DIR MAIN_DOC_BUILD_DIR CONF_DOC_BUILD_DIR \
                  TESTS_DIR ZENODO_WORK_DIR ZENODO_ARTIFACT_DIR
$(foreach var,$(BUILD_DIR_VARS),$(if $(filter 1,$(words $($(var)))),,$(error $(var) must be a non-empty path without whitespace)))
$(if $(strip $(LYCHEE_REPORT_FILE)),,$(error LYCHEE_REPORT_FILE must not be empty))

# Recommended minimum Lychee version (older versions only produce a warning).
LYCHEE_MIN_VERSION := 0.24.2


# ========================================================================
# 3. Public targets
# ========================================================================

# --- Document generation ---

.DEFAULT_GOAL := all

.PHONY: all html pdf conventions conventions-html conventions-pdf
.PHONY: conformance conformance-html conformance-pdf

# Build all documents and local release metadata.
all: metadata html pdf

# Build by output format or by source document.
html: conventions-html conformance-html
pdf:  conventions-pdf conformance-pdf
conventions: conventions-html conventions-pdf
conformance: conformance-html conformance-pdf

# Build individual output documents.
conventions-html: $(MAIN_DOC_BUILD_DIR)/$(MAIN_DOC).html
conventions-pdf:  $(MAIN_DOC_BUILD_DIR)/$(MAIN_DOC).pdf
conformance-html: $(CONF_DOC_BUILD_DIR)/$(CONF_DOC).html
conformance-pdf:  $(CONF_DOC_BUILD_DIR)/$(CONF_DOC).pdf


# --- Local metadata and source resources ---

.PHONY: authors version metadata figures

# Prepare local metadata and resources independently.
authors: about-authors.adoc zenodo-record.json CITATION.cff
figures: $(addprefix images/,$(MAIN_DOC_IMG_BLD))

# Propagate canonical version metadata to bibliographic resources.
version: | check-tools-python
	@echo "[META  ] Updating release metadata..."
	$(Q)$(PYTHON) scripts/update_version.py \
	    --version-adoc=version.adoc \
	    --update-citation=CITATION.cff \
	    --update-zenodo=zenodo-record.json

# Synchronise author and version metadata sequentially.
# Both operations update shared metadata files.
metadata: authors
	$(Q)$(MAKE) version


# --- Validation ---

.PHONY: check-artifacts test-links

# Validate existing artifacts without rebuilding any documents.
check-artifacts: | check-tools-bash
	@echo "[CHECK ] Checking document artifacts..."
	$(Q)$(BASH) scripts/check_build_artifacts.sh \
	    "$(MAIN_DOC_BUILD_DIR)/$(MAIN_DOC).html" \
	    "$(MAIN_DOC_BUILD_DIR)/$(MAIN_DOC).pdf" \
	    "$(CONF_DOC_BUILD_DIR)/$(CONF_DOC).html" \
	    "$(CONF_DOC_BUILD_DIR)/$(CONF_DOC).pdf"

# Check links in both HTML documents and produce a Markdown report.
# Reject empty or missing reports to prevent silent link extraction failures.
test-links: html | check-tools-lychee
	$(Q)mkdir -p "$$(dirname -- "$(LYCHEE_REPORT_FILE)")"
	@echo "[LINKS ] Checking links with lychee..."
	$(Q)rm -f -- "$(LYCHEE_REPORT_FILE)"
	$(Q)$(LYCHEE) --config "$(LYCHEE_CONFIG_FILE)" \
	    --output "$(LYCHEE_REPORT_FILE)" \
	    $(LYCHEE_DISPLAY_OPTS) \
	    $(LYCHEE_OPTS) $(LYCHEE_EXCLUDE) \
	    "$(MAIN_DOC_BUILD_DIR)/$(MAIN_DOC).html" \
	    "$(CONF_DOC_BUILD_DIR)/$(CONF_DOC).html"; \
	rc=$$?; \
	if [ $$rc -eq 0 ] && ! awk -F '|' \
	    '$$2 ~ /Total[[:space:]]*$$/ { total = $$3 + 0 } END { exit !(total > 0) }' \
	    "$(LYCHEE_REPORT_FILE)"; then \
	    echo "[LINKS ] ERROR: Lychee did not report any checked links." >&2; \
	    exit 1; \
	fi; \
	if [ $$rc -eq 0 ]; then \
	    echo "[LINKS ] Link check OK. Report written to $(LYCHEE_REPORT_FILE)"; \
	else \
	    echo "[LINKS ] Link check FAILED (exit code $$rc). See $(LYCHEE_REPORT_FILE) for details."; \
	    exit $$rc; \
	fi

.PHONY: check-tools

# Check every tool, even after a failure, and report the overall result.
check-tools:
	$(Q)fail=0; \
	for t in check-tools-make check-tools-ruby check-tools-python \
	         check-tools-bash check-tools-date check-tools-asciidoctor check-tools-asciidoctor-pdf \
	         check-tools-dot check-tools-lychee; do \
	    echo "[TOOLS ] == $$t =="; \
	    if $(MAKE) --no-print-directory $$t; then \
	        echo "[TOOLS ] == OK"; \
	    else \
	        echo "[TOOLS ] == FAIL"; \
	        fail=1; \
	    fi; \
	    echo ""; \
	done; \
	if [ $$fail -ne 0 ]; then \
	    echo "[TOOLS ] ERROR: one or more tool checks failed."; \
	    exit 1; \
	fi


# --- Zenodo synchronisation ---

.PHONY: zenodo-prepare zenodo-record

# Update local release metadata and register the reviewed files in the manifest.
# The Python CLI checks file existence and size, and calculates checksums.
# No document conversion or network access is performed.
zenodo-prepare: metadata | check-tools-python
	@echo "[ZENODO] Preparing local Zenodo file manifest..."
	$(Q)$(ZENODO) files

# Push the authoritative local record and its existing file manifest.
# Do not prepare metadata, update checksums, rebuild or enrich metadata implicitly.
# Refresh remote-owned fields only after successful verification.
# The Python CLI validates the manifest before modifying the remote draft.
# Replace changed files and prune remote-only files; never publish.
zenodo-record: | check-tools-python
	$(Q)case "$(ZENODO_DRY_RUN)" in 0|1) ;; *) \
	    echo "[ZENODO] ERROR: ZENODO_DRY_RUN must be 0 or 1." >&2; exit 1 ;; esac
	@echo "[ZENODO] Synchronising Zenodo draft (dry run: $(ZENODO_DRY_RUN))..."
	$(Q)$(ZENODO) fetch
	$(Q)$(ZENODO) diff
	$(Q)$(ZENODO) deposit
	$(Q)$(ZENODO) files-diff
	$(Q)$(ZENODO) metadata-upload $(ZENODO_MODE) --replace --prune
	$(Q)$(ZENODO) files-upload $(ZENODO_MODE) --replace --prune
ifneq ($(ZENODO_DRY_RUN),1)
	$(Q)$(ZENODO) fetch
	$(Q)$(ZENODO) verify --update-record
endif


# --- Maintenance ---

.PHONY: clean

# Remove known generated files, not entire directories. Preserve source
# resources, persistent metadata and unrelated files in shared directories.
clean:
	@echo "[CLEAN ] Removing generated build files..."
	$(Q)rm -f -- "$(MAIN_DOC_BUILD_DIR)/$(MAIN_DOC).html"
	$(Q)rm -f -- "$(MAIN_DOC_BUILD_DIR)/$(MAIN_DOC).pdf"
	$(Q)rm -f -- "$(CONF_DOC_BUILD_DIR)/$(CONF_DOC).html"
	$(Q)rm -f -- "$(CONF_DOC_BUILD_DIR)/$(CONF_DOC).pdf"
	$(Q)rm -f -- "$(MAIN_DOC_HTML_CONFIG_FILE)" "$(MAIN_DOC_HTML_CONFIG_FILE:.json=.built.json)"
	$(Q)rm -f -- "$(MAIN_DOC_PDF_CONFIG_FILE)" "$(MAIN_DOC_PDF_CONFIG_FILE:.json=.built.json)"
	$(Q)rm -f -- "$(CONF_DOC_HTML_CONFIG_FILE)" "$(CONF_DOC_HTML_CONFIG_FILE:.json=.built.json)"
	$(Q)rm -f -- "$(CONF_DOC_PDF_CONFIG_FILE)" "$(CONF_DOC_PDF_CONFIG_FILE:.json=.built.json)"
	$(Q)rm -f -- "$(LYCHEE_REPORT_FILE)"
	$(Q)rm -f -- "$(ZENODO_WORK_DIR)/zenodo-record-draft-remote.json"
	$(Q)rm -f -- "$(ZENODO_WORK_DIR)/zenodo-files-remote.json"
	$(Q)rm -f -- "$(ZENODO_WORK_DIR)/zenodo-record-draft-deposit.json"


# ========================================================================
# 4. Internal targets
# ========================================================================

# --- Metadata files and generated source resources ---

# A single invocation updates all three persistent files.
# Preserve these files if a recipe fails; they are versioned source resources.
.PRECIOUS: about-authors.adoc zenodo-record.json CITATION.cff
about-authors.adoc zenodo-record.json CITATION.cff &: authors.adoc scripts/update_authors.py | check-tools-python
	@echo "[META  ] Updating author metadata..."
	$(Q)$(PYTHON) scripts/update_authors.py \
	    --authors-adoc=authors.adoc \
	    --write-about-authors=about-authors.adoc \
	    --update-zenodo=zenodo-record.json \
	    --update-citation=CITATION.cff

# SVG files are referenced by the AsciiDoc sources, not specific to a backend.
images/%.svg: images/%.gv | check-tools-dot
	@echo "[BUILD ] Generating $@"
	$(Q)$(DOT) -Tsvg "$<" -o "$@"


# --- Document conversion ---

# Delete incomplete output targets if a recipe fails. Persistent metadata
# files declared .PRECIOUS are exempt. Remove the old output before invoking the converter
# so that a successful command cannot pass validation with a stale artifact.
.DELETE_ON_ERROR:

# HTML output documents

# CF Conventions
$(MAIN_DOC_BUILD_DIR)/$(MAIN_DOC).html: $(MAIN_DOC_DEPS) $(HTML_DOCINFO_FILES) $(MAIN_DOC_HTML_CONFIG_FILE) scripts/check_build_artifacts.sh | $(MAIN_DOC_BUILD_DIR) check-build-config check-tools-html check-tools-bash
	@echo "[BUILD ] Building $@"
	$(Q)rm -f -- "$@"
	$(Q)$(MAIN_DOC_HTML_CMD)
	$(Q)$(BASH) scripts/check_build_artifacts.sh "$@"
	$(Q)$(PYTHON) scripts/track_build_config.py record "$(MAIN_DOC_HTML_CONFIG_FILE)" "$@"

# CF Conformance
$(CONF_DOC_BUILD_DIR)/$(CONF_DOC).html: $(CONF_DOC_DEPS) $(HTML_DOCINFO_FILES) $(CONF_DOC_HTML_CONFIG_FILE) scripts/check_build_artifacts.sh | $(CONF_DOC_BUILD_DIR) check-build-config check-tools-html check-tools-bash
	@echo "[BUILD ] Building $@"
	$(Q)rm -f -- "$@"
	$(Q)$(CONF_DOC_HTML_CMD)
	$(Q)$(BASH) scripts/check_build_artifacts.sh "$@"
	$(Q)$(PYTHON) scripts/track_build_config.py record "$(CONF_DOC_HTML_CONFIG_FILE)" "$@"

# PDF output documents

# CF Conventions
$(MAIN_DOC_BUILD_DIR)/$(MAIN_DOC).pdf: $(MAIN_DOC_DEPS) $(MAIN_DOC_PDF_THEME) $(MAIN_DOC_PDF_CONFIG_FILE) scripts/check_build_artifacts.sh | $(MAIN_DOC_BUILD_DIR) check-build-config check-tools-pdf check-tools-bash
	@echo "[BUILD ] Building $@"
	$(Q)rm -f -- "$@"
	$(Q)$(MAIN_DOC_PDF_CMD)
	$(Q)$(BASH) scripts/check_build_artifacts.sh "$@"
	$(Q)$(PYTHON) scripts/track_build_config.py record "$(MAIN_DOC_PDF_CONFIG_FILE)" "$@"

# CF Conformance
$(CONF_DOC_BUILD_DIR)/$(CONF_DOC).pdf: $(CONF_DOC_DEPS) $(CONF_DOC_PDF_CONFIG_FILE) scripts/check_build_artifacts.sh | $(CONF_DOC_BUILD_DIR) check-build-config check-tools-pdf check-tools-bash
	@echo "[BUILD ] Building $@"
	$(Q)rm -f -- "$@"
	$(Q)$(CONF_DOC_PDF_CMD)
	$(Q)$(BASH) scripts/check_build_artifacts.sh "$@"
	$(Q)$(PYTHON) scripts/track_build_config.py record "$(CONF_DOC_PDF_CONFIG_FILE)" "$@"


# --- Build directory management ---

# Create output directories only when needed. Remove duplicate directory names.
$(sort $(MAIN_DOC_BUILD_DIR) $(CONF_DOC_BUILD_DIR)):
	@echo "[BUILD ] Creating $@"
	$(Q)mkdir -p "$@"


# --- Build configuration checks and tracking ---

.PHONY: check-build-config
check-build-config:
	$(Q)case "$(DOC_STATUS)" in DRAFT|RC|FINAL) ;; *) \
	    echo "[BUILD ] ERROR: DOC_STATUS must be DRAFT, RC or FINAL." >&2; exit 1 ;; esac
	$(Q)test -n "$(DOC_RELEASE_DATE_ISO)" && \
	    LC_ALL=C date -u -d "$(DOC_RELEASE_DATE_ISO)" +%Y >/dev/null 2>&1 || { \
	    echo "[BUILD ] ERROR: DOC_RELEASE_DATE_ISO is missing or invalid (GNU date required)." >&2; exit 1; }

.PHONY: FORCE_BUILD_CONFIG
FORCE_BUILD_CONFIG:

$(MAIN_DOC_HTML_CONFIG_FILE): FORCE_BUILD_CONFIG | check-build-config check-tools-python
	$(Q)$(PYTHON) scripts/track_build_config.py check $(BUILD_CONFIG_TIMESTAMP_OPTS) \
	    "$@" "$(MAIN_DOC_BUILD_DIR)/$(MAIN_DOC).html" -- $(MAIN_DOC_HTML_CMD)

$(CONF_DOC_HTML_CONFIG_FILE): FORCE_BUILD_CONFIG | check-build-config check-tools-python
	$(Q)$(PYTHON) scripts/track_build_config.py check $(BUILD_CONFIG_TIMESTAMP_OPTS) \
	    "$@" "$(CONF_DOC_BUILD_DIR)/$(CONF_DOC).html" -- $(CONF_DOC_HTML_CMD)

$(MAIN_DOC_PDF_CONFIG_FILE): FORCE_BUILD_CONFIG | check-build-config check-tools-python
	$(Q)$(PYTHON) scripts/track_build_config.py check $(BUILD_CONFIG_TIMESTAMP_OPTS) \
	    "$@" "$(MAIN_DOC_BUILD_DIR)/$(MAIN_DOC).pdf" -- $(MAIN_DOC_PDF_CMD)

$(CONF_DOC_PDF_CONFIG_FILE): FORCE_BUILD_CONFIG | check-build-config check-tools-python
	$(Q)$(PYTHON) scripts/track_build_config.py check $(BUILD_CONFIG_TIMESTAMP_OPTS) \
	    "$@" "$(CONF_DOC_BUILD_DIR)/$(CONF_DOC).pdf" -- $(CONF_DOC_PDF_CMD)


# --- Tool checks ---

.PHONY: check-tools-make check-tools-ruby check-tools-python
.PHONY: check-tools-bash check-tools-date check-tools-html check-tools-pdf
.PHONY: check-tools-asciidoctor check-tools-asciidoctor-pdf
.PHONY: check-tools-dot check-tools-lychee

# Output format checks do not require unrelated tools.
check-tools-html: check-tools-asciidoctor
check-tools-pdf: check-tools-asciidoctor-pdf

# Language interpreters and shell.
check-tools-ruby:
	$(Q)$(RUBY) -v >/dev/null 2>&1 || { \
	    echo "[TOOLS ] ERROR: Ruby is not available or not runnable."; \
	    echo "[TOOLS ]        Install Ruby via your package manager or conda-forge."; exit 1; }

check-tools-python:
	$(Q)$(PYTHON) -V >/dev/null 2>&1 || { \
	    echo "[TOOLS ] ERROR: Python is not available or not runnable."; \
	    echo "[TOOLS ]        Install Python 3 via your package manager or conda-forge."; exit 1; }

check-tools-bash:
	$(Q)$(BASH) --version >/dev/null 2>&1 || { \
	    echo "[TOOLS ] ERROR: Bash is not available or not runnable."; exit 1; }

# GNU date is needed for document release attributes.
check-tools-date:
	$(Q)LC_ALL=C date -u -d '2000-01-01' +%Y >/dev/null 2>&1 || { \
	    echo "[TOOLS ] ERROR: GNU-compatible date is required."; exit 1; }

# AsciiDoc converters.
check-tools-asciidoctor:
	$(Q)$(ASCIIDOCTOR) -V >/dev/null 2>&1 || { \
	    echo "[TOOLS ] ERROR: Asciidoctor is not available or not runnable."; \
	    echo "[TOOLS ]        RubyGems: gem install asciidoctor"; exit 1; }

check-tools-asciidoctor-pdf:
	$(Q)$(ASCIIDOCTOR_PDF) -V >/dev/null 2>&1 || { \
	    echo "[TOOLS ] ERROR: Asciidoctor PDF is not available or not runnable."; \
	    echo "[TOOLS ]        RubyGems: gem install asciidoctor-pdf"; \
	    echo "[TOOLS ]        Alternatively set ASCIIDOCTOR_PDF='asciidoctor -r asciidoctor-pdf'."; exit 1; }

# Document source resource generation.
check-tools-dot:
	$(Q)$(DOT) -V >/dev/null 2>&1 || { \
	    echo "[TOOLS ] ERROR: Graphviz dot is not available or not runnable."; \
	    echo "[TOOLS ]        Install Graphviz via your package manager or conda-forge."; exit 1; }

check-tools-lychee:
	$(Q)output=$$($(LYCHEE) --version 2>/dev/null) || { \
	    echo "[TOOLS ] ERROR: Lychee is not available or not runnable."; \
	    echo "[TOOLS ]        Install Lychee via your package manager, conda-forge or Cargo."; exit 1; }; \
	echo "[TOOLS ] $$output"; \
	version=$$(printf '%s\n' "$$output" | awk 'NR == 1 {print $$2}'); \
	if ! printf '%s\n' "$$version" | grep -Eq '^[0-9]+\.[0-9]+\.[0-9]+$$'; then \
	    echo "[TOOLS ] WARNING: Could not determine the Lychee release version."; \
	elif ! printf '%s\n' "$$version" | awk -F. -v min="$(LYCHEE_MIN_VERSION)" \
	    '{split(min,m,"."); for(i=1;i<=3;i++) {if ($$i+0 > m[i]+0) exit 0; if ($$i+0 < m[i]+0) exit 1}}'; then \
	    echo "[TOOLS ] WARNING: Lychee $(LYCHEE_MIN_VERSION) or later is recommended."; \
	fi

# GNU Make: warn rather than imposing a version requirement.
check-tools-make:
	@echo "[TOOLS ] GNU Make $(MAKE_VERSION)"
ifeq ($(filter grouped-target,$(.FEATURES)),)
	@echo "[TOOLS ] WARNING: This GNU Make version does not support grouped targets."
	@echo "[TOOLS ]          GNU Make 4.3 or later is recommended."
	@echo "[TOOLS ]          Resource generation may run multiple times."
	@echo "[TOOLS ]          Avoid parallel builds (-j); older versions may not support all rules."
endif


# ========================================================================
# 5. Public reference: help and info
# ========================================================================

.PHONY: help info

# These public targets are placed last to keep the build rules easy to navigate.


# List the main operations without running a build.
help:
	@printf '%s\n' \
	    'Document generation:' \
	    '  all (default)       Build all documents and local metadata' \
	    '  html / pdf          Build both documents in one format' \
	    '  conventions         Build CF Conventions in both formats' \
	    '  conformance         Build CF Conformance in both formats' \
	    '  conventions-html / conventions-pdf' \
	    '  conformance-html / conformance-pdf' \
	    '' \
	    'Local metadata and resources:' \
	    '  authors             Update derived author metadata' \
	    '  version             Update derived version metadata' \
	    '  metadata            Update author and version metadata' \
	    '  figures             Generate SVG source resources' \
	    '' \
	    'Validation and maintenance:' \
	    '  check-tools         Check all build and validation tools' \
	    '  check-artifacts     Validate existing HTML and PDF files' \
	    '  test-links          Build HTML and check links with Lychee' \
	    '  clean               Remove known generated files only' \
	    '  help                Show this help' \
	    '  info                Show effective build configuration' \
	    '' \
	    'Zenodo (explicit editorial operations):' \
	    '  zenodo-prepare      Update local release metadata and reviewed file manifest' \
	    '  zenodo-record       Push local record and reviewed files (does not publish)' \
	    '' \
	    'Set VERBOSE=1 to show the commands being executed.' \
	    'See the Makefile for configuration and RELEASE.md for the release procedure.'


# Display the effective build configuration without modifying files.
# Configuration variables and source files are shown in parentheses.
info:
	@printf '%s\n' \
	    'CF Conventions documentation build' \
	    '' \
	    'Configuration variables and source files are shown in parentheses.'
	@printf '\nGeneral:\n'
	@printf '  %-40s %s\n' \
	    'Verbosity (VERBOSE):'                    "$(VERBOSE)"
	@printf '\nDocument configuration:\n'
	@printf '  %-40s %s\n' \
	    'CF version (version.adoc):'          "$(DOC_VERSION)" \
	    'Release date (version.adoc):'        "$(DOC_RELEASE_DATE_ISO)" \
	    'DOI (version.adoc):'                 "$(DOC_DOI)" \
	    'Publisher (version.adoc):'           "$(DOC_PUBLISHER)" \
	    'Rendering mode (DOC_STATUS):'        "$(DOC_STATUS)"
	@printf '\nBuild provenance:\n'
	@printf '  %-40s %s\n' \
	    'Build context (BUILD_CONTEXT):'           "$(BUILD_CONTEXT)" \
	    'Repository URL (BUILD_REPOSITORY):'       "$(BUILD_REPOSITORY)" \
	    'Git ref (BUILD_REF):'                     "$(BUILD_REF)" \
	    'Revision (BUILD_REVISION):'              "$(BUILD_REVISION)" \
	    'Git description:'                       "$(GIT_DESCRIPTION)" \
	    'Git commit date:'                         "$(GIT_COMMIT_DATE)" \
	    'Git worktree status:'                     "$(GIT_WORKTREE)" \
	    'Build timestamp UTC (BUILD_TIMESTAMP):'   "$(BUILD_TIMESTAMP)"
	@printf '\nDocument presentation and conversion:\n'
	@printf '  %-40s %s\n' \
	    'HTML docinfo directory:'                  "$(HTML_THEME_DIR)" \
	    'HTML docinfo files:'                      "$(notdir $(HTML_DOCINFO_FILES))" \
	    'CF Conventions PDF (MAIN_DOC_PDF_THEME):' "$(MAIN_DOC_PDF_THEME)" \
	    'CF Conformance PDF:'                      'Asciidoctor default theme' \
	    'Extra options (ADOC_EXTRA_OPTS):'        "$(ADOC_EXTRA_OPTS)"
	@printf '\nDocument artifacts:\n'
	@printf '  %-40s %s\n' \
	    'CF Conventions HTML:'                   "$(MAIN_DOC_BUILD_DIR)/$(MAIN_DOC).html" \
	    'CF Conventions PDF:'                    "$(MAIN_DOC_BUILD_DIR)/$(MAIN_DOC).pdf" \
	    'CF Conformance HTML:'                   "$(CONF_DOC_BUILD_DIR)/$(CONF_DOC).html" \
	    'CF Conformance PDF:'                    "$(CONF_DOC_BUILD_DIR)/$(CONF_DOC).pdf"
	@printf '\nBuild directories:\n'
	@printf '  %-40s %s\n' \
	    'Default output (BUILD_DIR):'              "$(BUILD_DIR)" \
	    'Working files (BUILD_WORK_DIR):'         "$(BUILD_WORK_DIR)" \
	    'CF Conventions (MAIN_DOC_BUILD_DIR):'    "$(MAIN_DOC_BUILD_DIR)" \
	    'CF Conformance (CONF_DOC_BUILD_DIR):'    "$(CONF_DOC_BUILD_DIR)" \
	    'Build configuration (BUILD_CONFIG_DIR):'  "$(BUILD_CONFIG_DIR)" \
	    'Validation (TESTS_DIR):'                  "$(TESTS_DIR)"
	@printf '\nBuild and validation tools:\n'
	@printf '  %-40s %s\n' \
	    'GNU Make version:'                        "$(MAKE_VERSION)" \
	    'Git:'                                   'git' \
	    'GNU date:'                              'date' \
	    'Ruby (RUBY):'                            "$(RUBY)" \
	    'Python (PYTHON):'                        "$(PYTHON)" \
	    'Bash (BASH):'                            "$(BASH)" \
	    'HTML converter (ASCIIDOCTOR):'           "$(ASCIIDOCTOR)" \
	    'PDF converter (ASCIIDOCTOR_PDF):'        "$(ASCIIDOCTOR_PDF)" \
	    'Graphviz (DOT):'                         "$(DOT)" \
	    'Link checker (LYCHEE):'                  "$(LYCHEE)"
	@printf '\nLink validation:\n'
	@printf '  %-40s %s\n' \
	    'Configuration file (LYCHEE_CONFIG_FILE):' "$(LYCHEE_CONFIG_FILE)" \
	    'Report file (LYCHEE_REPORT_FILE):'        "$(LYCHEE_REPORT_FILE)" \
	    'Display options (LYCHEE_DISPLAY_OPTS):'  "$(LYCHEE_DISPLAY_OPTS)" \
	    'Extra options (LYCHEE_OPTS):'            "$(LYCHEE_OPTS)" \
	    'Exclusions (LYCHEE_EXCLUDE):'            "$(LYCHEE_EXCLUDE)"
	@printf '\nZenodo configuration:\n'
	@printf '  %-40s %s\n' \
	    'Local record file:'                       'zenodo-record.json' \
	    'Deposit ID (ZENODO_DEPOSIT_ID):'        "$(if $(strip $(ZENODO_DEPOSIT_ID)),$(ZENODO_DEPOSIT_ID),not configured)" \
	    'Access token (ZENODO_ACCESS_TOKEN):'    '$(if $(strip $(ZENODO_ACCESS_TOKEN)),configured,not configured)' \
	    'Artifacts (ZENODO_ARTIFACT_DIR):'        "$(ZENODO_ARTIFACT_DIR)" \
	    'Working directory (ZENODO_WORK_DIR):'    "$(ZENODO_WORK_DIR)" \
	    'API dry run (ZENODO_DRY_RUN):'               "$(ZENODO_DRY_RUN)"
