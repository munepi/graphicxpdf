GFXPDFVER := $(shell awk '/ProvidesExplPackage\{graphicxpdf\}/{getline; split($$0, a, "[{}]"); print a[4]}' graphicxpdf.sty)

DOCS := graphicxpdf.pdf

## The TeX Live to test with: the directory of its binaries, e.g.
##   make test TEXBIN=/usr/local/texlive/2025/bin/universal-darwin
## (default: the one in PATH)
TEXBIN ?=

## The engines to test with.  latex, platex and uplatex are run with
## the class option dvipdfmx and followed by dvipdfmx, xelatex is run
## with -no-pdf and followed by xdvipdfmx.
ENGINES ?= pdflatex lualatex xelatex uplatex latex

PYTHON ?= python3

## A test is run again while its log asks for it ("Rerun to get ..."),
## at most this number of times.
MAXRUNS ?= 4

.PHONY: ctanzip
ctanzip: graphicxpdf.zip ## Archive for CTAN upload
graphicxpdf.zip: clean $(DOCS)
	git archive --format=tar --prefix=graphicxpdf/ HEAD | gtar -x
	## remove unpacked files
	cd graphicxpdf/ && \
		rm -f .gitignore Makefile ctan.toml
	## then, now just make archive
	zip -9 -r graphicxpdf.zip graphicxpdf/*
	rm -rf graphicxpdf
	@echo finished

.PHONY: graphicxpdf.pdf
graphicxpdf.pdf: graphicxpdf.tex graphicxpdf.sty sample-lines.pdf
	pdflatex -interaction=nonstopmode -halt-on-error $<
	pdflatex -interaction=nonstopmode -halt-on-error $<
	pdflatex -interaction=nonstopmode -halt-on-error $<

## The PDF files of the tests and of the manual (sample-*.pdf and
## sample-lines.ai): see make-samples.py
sample-lines.pdf: make-samples.py
	$(PYTHON) make-samples.py

## Run the test suite ($(GFXPDFVER)), for each engine of $(ENGINES):
##  * every test compiles without errors, without a warning of
##    graphicxpdf and without a warning of (x)dvipdfmx
##  * a test file is compiled as it is, with \GFXPDFoff (graphicxpdf is
##    not loaded) and with \GFXPDFoff and \GFXPDFref (the reference:
##    nothing is set around \includegraphics, or the included file
##    sets its graphics state itself); see test-common.tex.  The
##    checks are those of test-check.py:
##      wrapped  the content streams of the pages have the expected
##               number of "q <initial graphics state> ... Do ... Q"
##      same     the pages of two PDF files look the same (pdftoppm)
##      differ   the pages of two PDF files do not look the same
##      content  the content streams of the pages of two PDF files are
##               the same
##      cases    page by page: see test-params and test-extgstate below
##      extgstate  the entries of the ExtGState of resetgstate=full
##      resources  each name that is set with "gs" is in the ExtGState
##               resources of its page or form XObject
##  * test-basic, test-leak, test-ai: with graphicxpdf the pages look
##    like the reference; without it they do not (so the test would
##    see a leak).  test-ai is not run without the package: pdftex.def
##    and luatex.def do not know the extension .ai.
##  * test-opacity: with resetgstate=full the pages look like the
##    reference; with resetgstate=true they look as without the package
##    (the opacity still applies), which is not like the reference
##  * test-params, test-extgstate: one parameter of the graphics state
##    on each page (see test-cases.tex).  With graphicxpdf (test-params:
##    resetgstate=true, test-extgstate: resetgstate=full) each page
##    looks like the reference; without it, each page whose change a
##    renderer shows does not.  test-extgstate with resetgstate=true
##    looks as without the package.  The check "cases" writes which
##    parameters were seen in which renderer, and which were not.
##  * test-opacity, test-extgstate: the ExtGState of resetgstate=full
##    has the entries that it is meant to have (check "extgstate")
##  * the files with resetgstate=full: each ExtGState that is set is
##    in the resources of its page or form (check "resources")
##  * test-opacity, test-extgstate with the PDF management of LaTeX
##    (\GFXPDFpm: \DocumentMetadata): the same with resetgstate=full,
##    and the ExtGState is set right after the operators in the
##    content streams of the pages, with no form made for it
##    (check "wrapped ... page")
##  * test-keys, test-pdfpages: the pages look the same with
##    graphicxpdf (resetgstate=true and full) as without it
##  * test-image, test-false: the content streams of the pages are the
##    same with graphicxpdf as without it
##  * test-tagging (pdflatex and lualatex, TeX Live 2026 or later):
##    each q ... Q is inside BDC ... EMC
##  * test-errors-*: the expected error message
## The output of the engine and of (x)dvipdfmx is kept in
## <jobname>.term.
## "<case>:<engine>:<error message>" of test-errors.tex: the start of
## the message, as far as it is on the first line in the log
ERRORS := \
  nographicx:pdflatex:"Please load 'graphicxpdf' package after" \
  driver:latex:"The graphics driver 'dvips.def' is not" \
  value:pdflatex:"Unknown value 'maybe' for the key"

## run <jobname> <definitions> <file>: compile <file>.tex with $$eng
## as <jobname> (+ (x)dvipdfmx) and check for errors and warnings.
## check <arguments>: test-check.py
## cases <file> [pm]: compile <file>.tex (test-params or
## test-extgstate) with $$eng as it is, as the reference and without
## the package; test-extgstate with resetgstate=true as well.  With
## "pm", the PDF management is used (<file>-$$eng-pm...).
SETUP = \
  $(if $(TEXBIN),export PATH="$(TEXBIN):$$PATH";) \
  echo "== `pdflatex --version | head -1`"; \
  for c in qpdf pdftoppm $(PYTHON); do \
    command -v $$c >/dev/null || { echo "NG: $$c is needed"; exit 1; }; \
  done; \
  year=`pdflatex --version | sed -n '1s/.*TeX Live \([0-9][0-9]*\).*/\1/p'`; \
  run () { \
    job=$$1; defs=$$2; file=$$3; \
    case $$eng in latex|platex|uplatex) defs="\\def\\CLSOPT{dvipdfmx}$$defs";; esac; \
    opt=; if [ $$eng = xelatex ]; then opt=-no-pdf; fi; \
    rm -f $$job.aux $$job.dvi $$job.xdv $$job.pdf; \
    n=0; while :; do \
      n=`expr $$n + 1`; \
      env max_print_line=1000 $$eng $$opt -interaction=nonstopmode -jobname=$$job "$$defs\\input $$file" >$$job.term 2>&1 || true; \
      grep -q 'Rerun to get' $$job.log || break; \
      [ $$n -lt $(MAXRUNS) ] || break; \
    done; \
    if [ -f $$job.dvi ]; then dvipdfmx $$job.dvi >>$$job.term 2>&1; fi; \
    if [ -f $$job.xdv ]; then xdvipdfmx $$job.xdv >>$$job.term 2>&1; fi; \
    if grep -q '^!' $$job.log; then echo "NG: error in $$job.log"; exit 1; fi; \
    if grep -q 'graphicxpdf Warning' $$job.log; then \
      echo "NG: graphicxpdf warning in $$job.log"; exit 1; fi; \
    if grep -q 'dvipdfmx:warning' $$job.term; then \
      echo "NG: warning of (x)dvipdfmx in $$job.term"; exit 1; fi; \
    [ -f $$job.pdf ] || { echo "NG: no $$job.pdf"; exit 1; }; \
  }; \
  check () { $(PYTHON) test-check.py "$$@" || exit 1; }; \
  off='\def\GFXPDFoff{}'; ref='\def\GFXPDFoff{}\def\GFXPDFref{}'; \
  pm='\def\GFXPDFpm{}'; \
  cases () { \
    p=; t=$$1-$$eng; \
    if [ "$$2" = pm ]; then p="$$pm"; t=$$t-pm; fi; \
    run $$t "$$p" $$1; \
    run $$t-ref "$$p$$ref" $$1; \
    run $$t-off "$$p$$off" $$1; \
    if [ $$1 = test-extgstate ]; then \
      run $$t-true "$$p"'\def\GFXPDFreset{true}' $$1; \
    fi; \
  }

.PHONY: test
test: sample-lines.pdf
	@set -e; \
	$(SETUP); \
	for eng in $(ENGINES); do \
	  for c in basic:2 leak:9 ai:2; do \
	    name=test-$${c%%:*}; count=$${c#*:}; t=$$name-$$eng; \
	    echo "== $$eng $$name"; \
	    run $$t '' $$name; \
	    run $$t-ref "$$ref" $$name; \
	    check wrapped $$count $$t.pdf; \
	    check same $$t.pdf $$t-ref.pdf; \
	    if [ $$name != test-ai ]; then \
	      run $$t-off "$$off" $$name; \
	      check wrapped 0 $$t-off.pdf; \
	      check differ $$t-off.pdf $$t-ref.pdf; \
	    fi; \
	  done; \
	  t=test-opacity-$$eng; \
	  echo "== $$eng test-opacity"; \
	  run $$t '' test-opacity; \
	  run $$t-ref "$$ref" test-opacity; \
	  run $$t-off "$$off" test-opacity; \
	  run $$t-true '\def\GFXPDFreset{true}' test-opacity; \
	  check wrapped 7 $$t.pdf full; \
	  check wrapped 7 $$t-true.pdf; \
	  check same $$t.pdf $$t-ref.pdf; \
	  check same $$t-true.pdf $$t-off.pdf; \
	  check differ $$t-off.pdf $$t-ref.pdf; \
	  check extgstate $$t.pdf; \
	  check resources $$t.pdf; \
	  echo "== $$eng test-params"; \
	  cases test-params; \
	  check wrapped 15 $$t.pdf; \
	  check wrapped 0 $$t-off.pdf; \
	  check cases $$t.cases $$t-ref.pdf $$t-off.pdf $$t.pdf; \
	  echo "== $$eng test-extgstate"; \
	  cases test-extgstate; \
	  check wrapped 10 $$t.pdf full; \
	  check wrapped 10 $$t-true.pdf; \
	  check wrapped 0 $$t-off.pdf; \
	  check extgstate $$t.pdf; \
	  check resources $$t.pdf; \
	  check cases $$t.cases $$t-ref.pdf $$t-off.pdf $$t.pdf $$t-true.pdf; \
	  t=test-opacity-$$eng-pm; \
	  echo "== $$eng test-opacity (PDF management)"; \
	  run $$t "$$pm" test-opacity; \
	  run $$t-ref "$$pm$$ref" test-opacity; \
	  run $$t-off "$$pm$$off" test-opacity; \
	  check wrapped 7 $$t.pdf page; \
	  check same $$t.pdf $$t-ref.pdf; \
	  check differ $$t-off.pdf $$t-ref.pdf; \
	  check extgstate $$t.pdf; \
	  check resources $$t.pdf; \
	  echo "== $$eng test-extgstate (PDF management)"; \
	  cases test-extgstate pm; \
	  check wrapped 10 $$t.pdf page; \
	  check wrapped 0 $$t-off.pdf; \
	  check extgstate $$t.pdf; \
	  check resources $$t.pdf; \
	  check cases $$t.cases $$t-ref.pdf $$t-off.pdf $$t.pdf $$t-true.pdf; \
	  for c in keys:29 pdfpages:6; do \
	    name=test-$${c%%:*}; count=$${c#*:}; t=$$name-$$eng; \
	    echo "== $$eng $$name"; \
	    run $$t '' $$name; \
	    run $$t-full '\def\GFXPDFopt{resetgstate=full}' $$name; \
	    run $$t-off "$$off" $$name; \
	    check wrapped $$count $$t.pdf; \
	    check wrapped $$count $$t-full.pdf full; \
	    check resources $$t-full.pdf; \
	    check same $$t.pdf $$t-off.pdf; \
	    check same $$t-full.pdf $$t-off.pdf; \
	  done; \
	  t=test-image-$$eng; \
	  echo "== $$eng test-image"; \
	  run $$t '' test-image; \
	  run $$t-off "$$off" test-image; \
	  check wrapped 0 $$t.pdf; \
	  check content $$t.pdf $$t-off.pdf; \
	  t=test-false-$$eng; \
	  echo "== $$eng test-false"; \
	  run $$t-off "$$off" test-false; \
	  for c in option setup key; do \
	    run $$t-$$c "\\def\\GFXPDFcase{$$c}" test-false; \
	    check wrapped 0 $$t-$$c.pdf; \
	    check content $$t-$$c.pdf $$t-off.pdf; \
	  done; \
	done; \
	for eng in pdflatex lualatex; do \
	  t=test-tagging-$$eng; \
	  if [ "$$year" -ge 2026 ]; then \
	    echo "== $$eng test-tagging"; \
	    run $$t '' test-tagging; \
	    check wrapped 3 $$t.pdf; \
	    check tagged $$t.pdf; \
	  else \
	    echo "== $$eng test-tagging: skipped (TeX Live $$year)"; \
	  fi; \
	done; \
	for e in $(ERRORS); do \
	  c=$${e%%:*}; rest=$${e#*:}; eng=$${rest%%:*}; msg=$${rest#*:}; \
	  job=test-errors-$$c; \
	  echo "== $$eng $$job"; \
	  $$eng -interaction=nonstopmode -jobname=$$job "\def\CASE{$$c}\input test-errors" >$$job.term 2>&1 || true; \
	  grep -q "^! .*Package graphicxpdf Error: $$msg" $$job.log || \
	    { echo "NG: no expected error in $$job.log"; exit 1; }; \
	done; \
	echo "All tests passed ($(GFXPDFVER))"

## The pages of test-params and test-extgstate side by side, for each
## engine of $(ENGINES): gallery-<engine>.pdf.  Each row is a parameter
## of the graphics state; the columns are the page without graphicxpdf,
## with it and the reference.  The pages are the PDF files that "make
## test" compares, included as they are, so the file shows how a viewer
## renders them.
.PHONY: gallery
gallery: sample-lines.pdf
	@set -e; \
	$(SETUP); \
	for eng in $(ENGINES); do \
	  echo "== $$eng gallery"; \
	  cases test-params; \
	  cases test-extgstate; \
	  for n in 1 2; do \
	    pdflatex -interaction=nonstopmode -halt-on-error -jobname=gallery-$$eng \
	      "\\def\\GALLERYengine{$$eng}\\input gallery" >gallery-$$eng.term 2>&1 || \
	      { echo "NG: error in gallery-$$eng.log"; exit 1; }; \
	  done; \
	  echo "   gallery-$$eng.pdf"; \
	done

.PHONY: clean
clean: ## Clean this repository
	rm -rf graphicxpdf.zip graphicxpdf
	rm -f *.aux *.log *.out *.toc *.dvi *.xdv *.synctex.gz *.term *.cases
	rm -f test-*.pdf gallery-*.pdf sample-*.pdf sample-lines.ai
	find . -type f -name "*~" -delete
