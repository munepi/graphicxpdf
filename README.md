# graphicxpdf Package

**LaTeX: Include PDF files with graphicx from the initial graphics state**

The content stream of a PDF page is written for the initial graphics state: an operator that would set a parameter to its initial value may be left out. Adobe Illustrator, for one, does not write `1 w` for a line of 1bp.

pdfTeX, LuaTeX, dvipdfmx and XeTeX (xdvipdfmx) make a form XObject of an included page and paint it with the operator `Do`. A form XObject starts with the graphics state at the time of `Do` (PDF Reference, sixth edition, 4.9; ISO 32000-1, 8.10), so what the surrounding material has set leaks into the included page. PGF sets the line width to 0.4pt at the start of every picture, which its driver writes as `0.3985 w`. A tcolorbox is such a picture, with its text put into it, so the line of 1bp of an Illustrator file that is included in the box gets 0.3985bp wide: thinner than a line of 0.5bp of the same file. The same happens in a node of TikZ. The same holds for the line cap, join and dash, the colours and the text state (e.g. the outline of `1 Tr`).

Loaded after graphicx, the graphicxpdf package wraps the inclusion of PDF files, so that the output of each `\includegraphics` of a PDF file is

```
q <the initial graphics state> <the original output of the driver> Q
```

Nothing else has to be changed in the document. The size, the place and the clipping of the included page are the same as without the package, and the output for bitmap images (PNG, JPEG, ...) is not changed.

The package also makes `.ai` and `.AI` (Adobe Illustrator, PDF compatible) file extensions of PDF files for pdfTeX and LuaTeX, as they are for dvipdfmx and XeTeX.

* **Supported drivers:** `pdftex`, `luatex`, `dvipdfmx`, `xetex` (pdfLaTeX, LuaLaTeX, XeLaTeX, and pLaTeX, upLaTeX or LaTeX + dvipdfmx)

## Files

| File | Description |
|---|---|
| `graphicxpdf.sty` | The package |
| `graphicxpdf.tex` / `.pdf` | Documentation |
| `make-samples.py` | Writes the PDF files of the tests and of the documentation |
| `test-*.tex`, `test-check.py` | Test suite (see below) |
| `gallery.tex` | The pages of two of the tests side by side, one row for each parameter of the graphics state (`make gallery`, see below) |
| `aiinclude.tex` | A naive example without the package: `\includegraphicsAI` puts `q`, the line parameters and `Q` around `\includegraphics` (needs `sample-lines.pdf` of `make-samples.py`) |

## Requirements

* `graphicx` with one of the drivers `pdftex`, `luatex`, `dvipdfmx`, `xetex`
* TeX Live 2025 (frozen: LaTeX2e 2025-11-01) or TeX Live 2026 (LaTeX2e 2026-11-01) and later; tested with graphics-def 2025/09/29 and 2025/11/01

## Installation

Copy `graphicxpdf.sty` to your local TeX tree:
`$TEXMF/tex/latex/graphicxpdf/`

## Usage

Load the `graphicxpdf` package *after* loading the `graphicx` package.

```latex
\usepackage{graphicx}
\usepackage{graphicxpdf}
\begin{document}
\includegraphics{example.pdf}
\includegraphics{example.ai}
\end{document}
```

The key `resetgstate` chooses what is set back for the included page:

| Value | What is set to its initial value |
|---|---|
| `true` (default) | The parameters that have operators: line width, cap, join, miter limit and dash (`1 w 0 J 0 j 10 M [] 0 d`), the colours (`0 g 0 G`), the text state but the font (`0 Tc 0 Tw 100 Tz 0 TL 0 Tr 0 Ts`), rendering intent and flatness (`/RelativeColorimetric ri 1 i`) |
| `full` | In addition, the parameters that can only be set with an ExtGState dictionary: opacity (`/CA 1 /ca 1`), blend mode (`/BM /Normal`), soft mask (`/SMask /None`), overprint (`/OP false /op false /OPM 0`), stroke adjustment (`/SA false`), alpha source (`/AIS false`) and text knockout (`/TK true`) |
| `false` | Nothing: the output of the driver as it is without the package |

It can be given as an option of the package, with `\graphicxpdfsetup` for what follows, and as a key of `\includegraphics` for one inclusion:

```latex
\usepackage[resetgstate=full]{graphicxpdf}
\graphicxpdfsetup{resetgstate=true}
\includegraphics[resetgstate=false]{example.pdf}
```

`full` is not the default: an opacity that is set around `\includegraphics` on purpose, as in `{\transparent{0.5}\includegraphics{example.pdf}}`, would no longer apply to a PDF file, while it still applies to a bitmap image.

`full` is implemented for all four drivers; the way it is done (see "How it works") may change in a later version. Of its parameters, the tests that compare the rendered pages cover the nonstroking alpha, the blend mode, the soft mask, overprint and text knockout, and the stroking alpha with XeTeX (it does not apply to a transparency group, which is what the other drivers make of an included page); for stroke adjustment and the alpha source, only the output is checked (see "Testing").

One difference is known: Ghostscript strokes with stroke adjustment unless `/SA false` is set, although the initial value is `false` (PDF Reference, table 4.2). With `full`, thin lines of an included file that does not set `/SA` itself are therefore rendered without stroke adjustment there.

One limitation is known, with pdfTeX and LuaTeX without the PDF management of LaTeX (`\DocumentMetadata`): the PDF renderer of macOS (Preview; seen with macOS 27.2.1) may not draw an included file that uses a soft mask, such as a fading of TikZ. The coordinate system of a soft mask is the one at the time of `gs` (PDF Reference, 7.5.4; ISO 32000-1, 11.6.5.2), but in a form XObject that is not a transparency group, that renderer places the mask as if the transformation to the place of the form applied twice. Without the PDF management, `full` puts the included page into such a form with these engines (see "How it works"). Poppler and Ghostscript draw the file, and so does the renderer of macOS with `resetgstate=true`, with dvipdfmx, and with the PDF management.

The driver is the one of graphicx. The package also takes the options `pdftex`, `luatex`, `dvipdfmx` and `xetex`; they are only looked at if the driver file of graphicx is not one of these four.

## How it works

The package wraps `\Ginclude@pdf`, the macro of the graphics driver that includes a PDF file. `\Ginclude@png`, `\Ginclude@jpg` and `\Ginclude@bmp` are other macros and are not touched.

* **dvipdfmx, XeTeX:** `\special{pdf:code q ...}` in front of the inclusion and `\special{pdf:code Q}` after it, in the same `\hbox`. With `resetgstate=full`, the specials `pdf:bxgstate` and `pdf:exgstate` are put around the inclusion as well: (x)dvipdfmx writes `/DPX_GS<n> gs` and puts the ExtGState dictionary into the resources of the page.
* **pdfTeX, LuaTeX:** `q` and `Q` are written by `\pdfsave` and `\pdfrestore` at the same place, with the included page to the right of that place. These engines move the origin with `cm` operators that add up; a `Q` at another place than its `q` would leave them with a wrong origin. With `resetgstate=full`, the ExtGState dictionary has to be a named resource:
  * With the PDF management of LaTeX (`\DocumentMetadata`), the dictionary is given to it at the first use (`\pdfmanagement_add:nnn`, `Page/Resources/ExtGState`), and `/GfxPdfGS gs` follows the operators: `q <operators> /GfxPdfGS gs ... Do ... Q`.
  * Without it, the included page (at its natural size) is put into one more form XObject that has the dictionary in its own resources and starts with `/GfxPdfGS gs`. There is one such form for each included page, however often it is used.

Without the PDF management, the resources of the pages are not touched by the package, so it does not get in the way of packages that set them (pgf, transparent). With it, the resources are those of the PDF management. The forms of `\pdfxform_new:nnn` and those of PGF have them; a form XObject that other code makes with the primitive of the engine (`\pdfxform`, `\saveboxresource`) and without these resources does not have the dictionary, so `resetgstate=full` cannot be used inside such a form.

## Limitations

* Only files of the type `pdf` are wrapped. MetaPost files (`\Ginclude@mps` of pdfTeX and LuaTeX, which are written into the content stream of the page) and EPS files are not handled.
* The current transformation matrix and the clipping path are inherited, as they have to be. The font has no initial value.
* A line of the width 0 inside the included file (`0 w`) is still drawn as the thinnest line of the device (a hairline; PDF Reference, sixth edition, 4.3.2, "Line Width", p. 215): this cannot be changed from outside the file. What the package does prevent is a line width of 0 that is set around `\includegraphics` from reaching the included file.
* A driver other than the four above is an error: the inclusion of PDF files is left as it is.

## Testing

`make test` compiles every test with pdfLaTeX, LuaLaTeX, XeLaTeX, upLaTeX and LaTeX (+ dvipdfmx), and checks the PDF files with `test-check.py`. It needs `python3`, `qpdf` (11 or later) and `pdftoppm`; Ghostscript (`gs`) is used if it is there. `make test TEXBIN=<directory of the binaries>` runs the tests with another TeX Live than the one in `PATH`, `make test ENGINES="pdflatex lualatex"` with some of the engines.

A test file is compiled as it is, without the package (`\GFXPDFoff`) and as the reference (`\GFXPDFref`: nothing is set around `\includegraphics`, or the included file sets its graphics state itself); see `test-common.tex`. The checks are:

* `wrapped`: the content streams of the pages have the expected number of `q <the initial graphics state> ... Do ... Q`, where `Q` is the one that belongs to `q`. With the PDF management, the ExtGState of `resetgstate=full` is set right after the operators, and no form is made for it.
* `same`, `differ`: the pages of two PDF files look the same, or do not (rendered with `pdftoppm`).
* `content`: the content streams of the pages of two PDF files are the same.
* `cases`: for the tests with one parameter on each page (`test-params.tex`, `test-extgstate.tex`; see `test-cases.tex`), page by page: with the package the page looks like the reference, and without it the page does not, in the renderer that shows the change. The check writes which parameters it has seen in which renderer, and which it has not.
* `extgstate`: the ExtGState dictionary of `resetgstate=full` has the entries that it is meant to have.
* `resources`: each name that is set with `gs` is in the ExtGState resources of its page or form XObject.
* No error, no warning of graphicxpdf and no warning of (x)dvipdfmx in any test.

| Test | Engines | What it covers |
|---|---|---|
| `test-basic.tex` | all | `sample-lines.pdf` (a line of 1bp without `w`) outside and inside a tcolorbox: with the package the pages look like the reference; without it they do not |
| `test-leak.tex` | all | line width, cap, join, miter limit, dash, colours and text state set in front of `\includegraphics`, also in a tcolorbox and with `angle` and `scale`: as `test-basic.tex` |
| `test-ai.tex` | all | the extension `.ai` |
| `test-opacity.tex` | all | an opacity and a blend mode set around `\includegraphics` with TikZ: with `resetgstate=full` the pages look like the reference; with `resetgstate=true` they look as without the package. Also with the PDF management (`\GFXPDFpm`) |
| `test-params.tex` | all | the 15 parameters that have operators, one on each page |
| `test-extgstate.tex` | all | the 10 parameters of the ExtGState dictionary of `resetgstate=full`, one on each page: with `full` the page looks like the reference; with `true` it looks as without the package. Also with the PDF management (`\GFXPDFpm`) |
| `test-keys.tex` | all | `width`, `height`, `keepaspectratio`, `scale`, `angle`, `origin`, `trim`, `viewport`, `clip`, `page`, `pagebox`, `\includegraphics*`, `\scalebox`, `\rotatebox`: the pages look the same with the package (`true` and `full`) as without it |
| `test-pdfpages.tex` | all | pdfpages: the pages are wrapped and look the same as without the package |
| `test-image.tex` | all | PNG and JPEG: the content streams of the pages are the same as without the package |
| `test-false.tex` | all | `resetgstate=false` as an option, with `\graphicxpdfsetup` and as a key: the content streams of the pages are the same as without the package |
| `test-tagging.tex` | pdflatex, lualatex | `\DocumentMetadata{tagging=on}` (only with TeX Live 2026 or later): each `q ... Q` is inside `BDC ... EMC` |
| `test-errors.tex` | pdflatex, latex | the error messages (loaded before graphicx; the driver `dvips`; an unknown value of `resetgstate`) |

`test-common.tex` holds the preamble shared by the tests, `test-cases.tex` the one of `test-params.tex` and `test-extgstate.tex`.

A renderer does not show every change of the graphics state. This is what `test-params.tex` and `test-extgstate.tex` see (poppler 26.12, Ghostscript 10.08):

| Parameters | The change shows in |
|---|---|
| `w` `J` `j` `M` `d`, `g` `G`, `Tc` `Tw` `Tz` `TL` `Tr` `Ts` | `pdftoppm` |
| `/ca`, `/BM`, `/SMask` | `pdftoppm` |
| `/CA` | `pdftoppm`, with XeTeX only: the stroking alpha that is set around a transparency group does not apply to the group, and `pdftex.def`, `luatex.def` and `dvipdfmx.def` include a page as such a group |
| `/OP`, `/op`, `/OPM` | `pdftoppm -overprint`, or `gs -dOverprint=/simulate` if `pdftoppm` does not have the option |
| `/TK` | Ghostscript (not checked without `gs`) |
| `ri`, `i`, `/SA`, `/AIS` | no renderer that the tests can rely on: only the output is checked (`ri`, `i` and `/SA true` show in neither; `/AIS true` shows in `pdftoppm` where the included page is a transparency group, but not in Ghostscript) |

### Looking at the pages

`make gallery` compiles `test-params.tex` and `test-extgstate.tex` and writes `gallery-<engine>.pdf` for each engine: one row for each parameter, with the page without the package, with it (`resetgstate=true`, and `full` for the ExtGState dictionary) and the reference side by side. The pages are the PDF files that `make test` compares, included as they are, so the file shows how a viewer renders them: for overprint, turn on the overprint preview of the viewer.

## References

* Adobe Systems Incorporated: *PDF Reference, sixth edition: Adobe Portable Document Format version 1.7*. October 2006. <https://opensource.adobe.com/dc-acrobat-sdk-docs/pdfstandards/pdfreference1.7old.pdf>
  * 4.3 (tables 4.2 and 4.3): the parameters of the graphics state and their initial values
  * 4.3.1: the graphics state stack (`q`, `Q`)
  * 4.3.2, 4.3.3: line width, cap, join, miter limit and dash, and their operators
  * 4.3.4 (table 4.8): ExtGState dictionaries
  * 4.5.4, 4.5.6, 4.5.7: rendering intents, overprint, colour operators
  * 4.9: form XObjects
  * 5.2 (tables 5.1 and 5.2): the text state
  * 5.2.7: text knockout (ISO 32000-1: 9.3.8)
  * 6.5.1, 6.5.4: flatness tolerance, stroke adjustment
  * 7.5.2 to 7.5.5: blend mode, opacity, soft masks, transparency groups
* ISO 32000-1:2008, *Document management -- Portable document format -- Part 1: PDF 1.7* (the copy that Adobe provides under an agreement with ISO). <https://opensource.adobe.com/dc-acrobat-sdk-docs/pdfstandards/PDF32000_2008.pdf>

## Repository

* <https://github.com/munepi/graphicxpdf>
* Bug reports: <https://github.com/munepi/graphicxpdf/issues>

## License

This package is licensed under the conditions of the [LaTeX Project Public License](https://www.latex-project.org/lppl.txt), either version 1.3c of this license or any later version.

Copyright (c) 2026 Munehiro Yamamoto
