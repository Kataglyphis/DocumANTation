DOC_TARGETS = book beamer demo example pptx deck cv letter portfolio
WATCH_TARGETS = beamer book cv demo example

.PHONY: $(DOC_TARGETS) cv-all $(addprefix watch-,$(WATCH_TARGETS))

IMAGE ?= pandoc_all
STRICT_WARNINGS ?= 0
# cv only: english (default) or german. Both come from the same sources.
CV_LANG ?= english
# cv only: section set and summary, one file per target in data/cv/profiles/; orthogonal to CV_LANG.
CV_PROFILE ?= default
# cv only: <suffix> of CV_<First>_<Last>_<suffix> (the name comes from style/brand.json); empty means the language.
CV_JOB_SUFFIX ?=
# cv only: full output basename, overriding the generated one entirely.
CV_JOB ?=

$(DOC_TARGETS):
	IMAGE="$(IMAGE)" STRICT_WARNINGS="$(STRICT_WARNINGS)" CV_LANG="$(CV_LANG)" CV_PROFILE="$(CV_PROFILE)" CV_JOB_SUFFIX="$(CV_JOB_SUFFIX)" CV_JOB="$(CV_JOB)" ./scripts/build_in_container.sh $@

# The CV in both languages.
cv-all:
	$(MAKE) cv CV_LANG=english
	$(MAKE) cv CV_LANG=german

# watch-<target> rebuilds via entr; $(eval), not a watch-% rule, which make skips for .PHONY targets.
WATCH_DIR_beamer = data/presentation
WATCH_EXT_beamer = md
WATCH_DIR_book = data/book
WATCH_EXT_book = md
WATCH_DIR_cv = data/cv
WATCH_EXT_cv = tex
WATCH_DIR_demo = data/presentation/demo
WATCH_EXT_demo = md
WATCH_DIR_example = data/example
WATCH_EXT_example = md

define WATCH_RULE
watch-$(1):
	@command -v entr >/dev/null 2>&1 || { echo "entr not found — install with: apt install entr / brew install entr"; exit 1; }
	@echo "Watching $$(WATCH_DIR_$(1))/**/*.$$(WATCH_EXT_$(1)) — rebuilds on every change"
	find $$(WATCH_DIR_$(1)) -name '*.$$(WATCH_EXT_$(1))' | entr -c $$(MAKE) $(1)
endef

$(foreach target,$(WATCH_TARGETS),$(eval $(call WATCH_RULE,$(target))))

# No standalone update-sty target: in a --rm container its texmf changes are discarded; beamer runs it.
