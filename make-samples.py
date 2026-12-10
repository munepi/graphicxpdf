#!/usr/bin/env python3
# make-samples.py -- writes the PDF files of the tests of graphicxpdf
#
# Copyright (c) 2026 Munehiro Yamamoto <munepixyz@gmail.com>
# License: LPPL 1.3c or later
#
# Each file leaves out the operators that would set a parameter of the
# graphics state to its initial value, as Adobe Illustrator does, so
# what is set around \includegraphics shows in the included page.
#
#   sample-lines.pdf      200x90bp, three lines: 1bp (no "w"), 0.5bp
#                         and 2bp from top to bottom.  When the line
#                         width leaks, the line at the top is thinner
#                         than the one of 0.5bp.
#   sample-lines.ai       a copy of sample-lines.pdf (for the extension
#                         .ai)
#   sample-lines-ref.pdf  sample-lines.pdf with "1 w" written out: what
#                         sample-lines.pdf has to look like wherever it
#                         is included
#   sample-text.pdf       200x90bp, a line of text in Helvetica and a
#                         line of 6bp: no text state but the font, no
#                         line cap, join or dash, no colour
#   sample-fill.pdf       200x90bp, two rectangles that overlap, with
#                         colours but no ExtGState (opacity, blend mode)
#   sample-pages.pdf      two pages (A: 200x90bp, B: 120x60bp) with a
#                         CropBox that is smaller than the MediaBox
#
# The files of test-params.tex and test-extgstate.tex (200x90bp), each
# for the parameters that it shows:
#
#   sample-join.pdf       a line of 8bp with a sharp corner (line join,
#                         miter limit)
#   sample-words.pdf      a string with spaces, and after "T*" a string
#                         of underscores that underlines the first one
#                         as long as the leading is 0 (word spacing,
#                         leading)
#   sample-curve.pdf      a circle of four Bezier curves (flatness)
#   sample-grid.pdf       thin lines that are not on the pixel grid
#                         (stroke adjustment)
#   sample-stroke.pdf     a filled rectangle and a line of 14bp across
#                         it (stroking alpha)
#   sample-spot.pdf       a rectangle in cyan (DeviceCMYK) and, over
#                         it, a rectangle and a line in a Separation
#                         colour space (overprint)
#   sample-opm.pdf        a rectangle in cyan and, over it, a rectangle
#                         and a line in yellow (DeviceCMYK), painted
#                         with overprint: the file has /OP true and
#                         /op true but no /OPM (overprint mode)
#   sample-glyphs.pdf     glyphs that overlap, with /ca 0.5 of the file
#                         itself (text knockout)
#   sample-knockout.pdf   two rectangles that overlap with /ca 0.5 in a
#                         knockout group (alpha source)


def pdf(pages, resources=b"", objects=()):
    """A PDF file of pages [(mediabox, cropbox or None, content), ...].

    resources: the entries of the resource dictionary of each page.
    objects: more objects; the first one is object 3 + 2 * len(pages).
    """
    n = len(pages)
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [%s] /Count %d >>"
        % (b" ".join(b"%d 0 R" % (3 + 2 * i) for i in range(n)), n),
    ]
    for i, (mediabox, cropbox, content) in enumerate(pages):
        boxes = b"/MediaBox [%s]" % mediabox
        if cropbox:
            boxes += b" /CropBox [%s]" % cropbox
        objs.append(
            b"<< /Type /Page /Parent 2 0 R %s /Contents %d 0 R "
            b"/Resources << %s >> >>" % (boxes, 4 + 2 * i, resources)
        )
        objs.append(stream(b"", content))
    objs.extend(objects)
    out = b"%PDF-1.4\n"
    offs = []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    x = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    for o in offs:
        out += b"%010d 00000 n \n" % o
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objs) + 1,
        x,
    )
    return out


def stream(entries, data):
    """A stream object with <entries> in its dictionary."""
    return (
        b"<< %s/Length %d >>\nstream\n" % (entries, len(data))
        + data
        + b"endstream"
    )


def write(name, data):
    with open(name, "wb") as f:
        f.write(data)


LINES = b"""0 0 0 1 K
10 70 m 190 70 l S
0.5 w
10 45 m 190 45 l S
2 w
10 20 m 190 20 l S
"""

TEXT = b"""BT
/F1 24 Tf
10 55 Td
(graphicxpdf) Tj
ET
6 w
20 30 m 100 30 l 180 15 l S
"""

FILL = b"""1 0 0 rg
20 20 100 50 re f
0 0 1 rg
80 10 100 50 re f
"""

PAGE_A = b"""0.8 g
0 0 200 90 re f
0 g
20 15 160 60 re S
2 w
20 15 m 180 75 l S
"""

PAGE_B = b"""0.6 g
0 0 120 60 re f
0 g
10 10 100 40 re S
10 10 m 110 50 l S
"""

FONT = b"/Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> >>"

JOIN = b"""8 w
20 20 m 150 45 l 20 70 l S
"""

WORDS = b"""BT
/F1 24 Tf
20 40 Td
(a b c d e) Tj
T*
(_________) Tj
ET
"""

# a circle of radius 35bp around (100, 45)
K = 0.5523 * 35
CURVE = b"""2 w
135 45 m
135 %.2f %.2f 80 100 80 c
%.2f 80 65 %.2f 65 45 c
65 %.2f %.2f 10 100 10 c
%.2f 10 135 %.2f 135 45 c
S
""" % (45 + K, 100 + K, 100 - K, 45 + K, 45 - K, 100 - K, 100 + K, 45 - K)

# lines of 0.4bp, 5.37bp apart
GRID = (
    b"0.4 w\n"
    + b"".join(
        b"%.2f 10 m %.2f 80 l S\n" % (10 + 5.37 * i, 10 + 5.37 * i)
        for i in range(34)
    )
    + b"".join(
        b"10 %.2f m 190 %.2f l S\n" % (10 + 5.37 * i, 10 + 5.37 * i)
        for i in range(14)
    )
)

STROKE = b"""1 0 0 rg
20 20 160 50 re f
0 0 1 RG
14 w
10 10 m 190 80 l S
"""

# /CS1: a Separation colour space; the alternate colour is magenta
SPOT = b"""1 0 0 0 k
20 15 110 60 re f
/CS1 cs 1 scn
100 25 80 55 re f
/CS1 CS 1 SCN
10 w
10 8 m 120 85 l S
"""
SPOT_RESOURCES = (
    b"/ColorSpace << /CS1 [/Separation /GfxPdfSpot /DeviceCMYK "
    b"<< /FunctionType 2 /Domain [0 1] /C0 [0 0 0 0] /C1 [0 1 0 0] /N 1 >>] >>"
)

OPM = b"""1 0 0 0 k
20 15 110 60 re f
/GS1 gs
0 0 1 0 k
100 25 80 55 re f
0 0 1 0 K
10 w
10 8 m 120 85 l S
"""
OPM_RESOURCES = (
    b"/ExtGState << /GS1 << /Type /ExtGState /OP true /op true >> >>"
)

GLYPHS = b"""/GS1 gs
BT
/F1 44 Tf
-14 Tc
20 30 Td
(OOOOOOO) Tj
ET
"""
GLYPHS_RESOURCES = (
    b"/Font << /F1 << /Type /Font /Subtype /Type1 "
    b"/BaseFont /Helvetica-Bold >> >> "
    b"/ExtGState << /GS1 << /Type /ExtGState /ca 0.5 >> >>"
)

# /Fm1 (object 5): a knockout group, in which /ca 0.5 is set
KNOCKOUT = b"""/Fm1 Do
"""
KNOCKOUT_RESOURCES = b"/XObject << /Fm1 5 0 R >>"
KNOCKOUT_FORM = stream(
    b"/Type /XObject /Subtype /Form /BBox [0 0 200 90] "
    b"/Group << /S /Transparency /K true >> "
    b"/Resources << /ExtGState << /GS1 << /Type /ExtGState /ca 0.5 >> >> >> ",
    b"/GS1 gs\n" + FILL,
)

write("sample-lines.pdf", pdf([(b"0 0 200 90", None, LINES)]))
write("sample-lines.ai", pdf([(b"0 0 200 90", None, LINES)]))
write("sample-lines-ref.pdf", pdf([(b"0 0 200 90", None, b"1 w\n" + LINES)]))
write("sample-text.pdf", pdf([(b"0 0 200 90", None, TEXT)], FONT))
write("sample-fill.pdf", pdf([(b"0 0 200 90", None, FILL)]))
write(
    "sample-pages.pdf",
    pdf(
        [
            (b"0 0 200 90", b"10 5 190 85", PAGE_A),
            (b"0 0 120 60", b"5 5 115 55", PAGE_B),
        ]
    ),
)
for name, content, resources, objects in (
    ("join", JOIN, b"", ()),
    ("words", WORDS, FONT, ()),
    ("curve", CURVE, b"", ()),
    ("grid", GRID, b"", ()),
    ("stroke", STROKE, b"", ()),
    ("spot", SPOT, SPOT_RESOURCES, ()),
    ("opm", OPM, OPM_RESOURCES, ()),
    ("glyphs", GLYPHS, GLYPHS_RESOURCES, ()),
    ("knockout", KNOCKOUT, KNOCKOUT_RESOURCES, (KNOCKOUT_FORM,)),
):
    write(
        "sample-%s.pdf" % name,
        pdf([(b"0 0 200 90", None, content)], resources, objects),
    )
