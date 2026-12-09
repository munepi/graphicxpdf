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


def pdf(pages, fonts=b""):
    """A PDF file of pages [(mediabox, cropbox or None, content), ...]."""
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
            b"/Resources << %s >> >>" % (boxes, 4 + 2 * i, fonts)
        )
        objs.append(
            b"<< /Length %d >>\nstream\n" % len(content) + content + b"endstream"
        )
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
