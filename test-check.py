#!/usr/bin/env python3
# test-check.py -- the checks of "make test" of graphicxpdf
#
# Copyright (c) 2026 Munehiro Yamamoto <munepixyz@gmail.com>
# License: LPPL 1.3c or later
#
# Usage: python3 test-check.py <check> <arguments>
#
#   wrapped <count> <a.pdf> [full]
#       The content streams of the pages of <a.pdf> have <count> times
#           q <the initial graphics state> ... Do ... Q
#       where Q is the one that belongs to q.  With "full", an
#       ExtGState is set in each of them as well (dvipdfmx: "gs"
#       inside q ... Q; pdfTeX, LuaTeX: "/GfxPdfGS gs" in a form).
#   tagged <a.pdf>
#       As "wrapped", and each q ... Q is inside BDC ... EMC.
#   same <a.pdf> <b.pdf>
#       The pages of the two files look the same (pdftoppm).
#   differ <a.pdf> <b.pdf>
#       The pages of the two files do not look the same.
#   content <a.pdf> <b.pdf>
#       The content streams of the pages of the two files are the same.
#
# The exit status is 0 if the check passes; otherwise the reason is
# written and the exit status is 1.  qpdf and pdftoppm are needed.
import glob
import os
import re
import subprocess
import sys
import tempfile

OPERATORS = (
    "1 w 0 J 0 j 10 M [] 0 d 0 g 0 G "
    "0 Tc 0 Tw 100 Tz 0 TL 0 Tr 0 Ts /RelativeColorimetric ri 1 i"
).split()

# pdftoppm: resolution, the difference of a sample (0..255) that is
# taken for a difference of the pages, and the number of such samples
# that two pages need to be different
DPI = 144
TOLERANCE = 24
DIFFERENT = 50


def ng(text):
    print("NG: " + text)
    sys.exit(1)


def qdf(name):
    """The file in the QDF form of qpdf, where no stream is compressed."""
    if not os.path.exists(name):
        ng("no file " + name)
    r = subprocess.run(
        ["qpdf", "--qdf", "--object-streams=disable", name, "-"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if r.returncode not in (0, 3):  # 3: there were warnings
        ng("qpdf failed for %s: %s" % (name, r.stderr.decode("latin-1")))
    return r.stdout


STREAM = re.compile(rb"\nstream\n(.*?)\n?endstream", re.S)


def page_contents(data):
    """The content streams of the pages: qpdf marks them with comments."""
    pages = {}
    for m in re.finditer(rb"%% Contents for page (\d+)\n", data):
        s = STREAM.search(data, m.end())
        if s:
            pages[int(m.group(1))] = pages.get(int(m.group(1)), b"") + s.group(1)
    if not pages:
        ng("no page content found")
    return [pages[k] for k in sorted(pages)]


def tokens(stream):
    """The operands and operators of a content stream (strings dropped)."""
    text = stream.decode("latin-1")
    text = re.sub(r"\((?:\\.|[^\\()])*\)", " () ", text)
    text = re.sub(r"<[0-9A-Fa-f\s]*>", " <> ", text)
    text = re.sub(r"\[\s*\]", " [] ", text)
    return text.split()


def blocks(toks):
    """(start, end) of each q <operators> ... Q in the tokens."""
    n = len(OPERATORS)
    found = []
    for i, t in enumerate(toks):
        if t != "q" or toks[i + 1 : i + 1 + n] != OPERATORS:
            continue
        depth = 0
        for j in range(i, len(toks)):
            if toks[j] == "q":
                depth += 1
            elif toks[j] == "Q":
                depth -= 1
                if depth == 0:
                    found.append((i, j))
                    break
        else:
            ng("q without its Q")
    return found


def check_wrapped(count, name, full=False, tagged=False):
    data = qdf(name)
    total = 0
    for page, stream in enumerate(page_contents(data), 1):
        toks = tokens(stream)
        for start, end in blocks(toks):
            total += 1
            inside = toks[start:end]
            if "Do" not in inside:
                ng("%s, page %d: no Do inside q ... Q" % (name, page))
            if full and "gs" not in inside and b"/GfxPdfGS gs" not in data:
                ng("%s, page %d: no ExtGState is set" % (name, page))
            if tagged:
                before = toks[:start]
                if before.count("BDC") + before.count("BMC") <= before.count("EMC"):
                    ng("%s, page %d: q ... Q is not in marked content" % (name, page))
                if "EMC" in inside or "BDC" in inside or "BMC" in inside:
                    ng("%s, page %d: marked content and q ... Q overlap" % (name, page))
    if count is not None and total != count:
        ng("%s: %d times q <initial graphics state> ... Q, not %d" % (name, total, count))
    if count is None and total == 0:
        ng("%s: no q <initial graphics state> ... Q" % name)
    return total


def render(name, tmp, prefix):
    """The pages of the file as PPM data (pdftoppm)."""
    if not os.path.exists(name):
        ng("no file " + name)
    out = os.path.join(tmp, prefix)
    r = subprocess.run(
        ["pdftoppm", "-r", str(DPI), name, out],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if r.returncode != 0:
        ng("pdftoppm failed for %s: %s" % (name, r.stderr.decode("latin-1")))
    if r.stderr.strip():
        ng("pdftoppm for %s: %s" % (name, r.stderr.decode("latin-1").strip()))
    pages = []
    for f in sorted(glob.glob(out + "-*.ppm")):
        with open(f, "rb") as h:
            pages.append(h.read())
    return pages


def samples(ppm):
    """The size and the samples of a PPM (P6) image."""
    m = re.match(rb"P6\s+(\d+)\s+(\d+)\s+(\d+)\s", ppm)
    return (int(m.group(1)), int(m.group(2))), ppm[m.end() :]


def differences(a, b):
    """Number of samples of two pages that differ by more than TOLERANCE."""
    if a == b:
        return 0
    (sa, da), (sb, db) = samples(a), samples(b)
    if sa != sb:
        return max(len(da), len(db))
    return sum(1 for x, y in zip(da, db) if abs(x - y) > TOLERANCE)


def compare(a, b):
    """The number of different samples of each page of the two files."""
    with tempfile.TemporaryDirectory() as tmp:
        pa, pb = render(a, tmp, "a"), render(b, tmp, "b")
    if len(pa) != len(pb):
        ng("%s has %d pages, %s has %d" % (a, len(pa), b, len(pb)))
    return [differences(x, y) for x, y in zip(pa, pb)]


def check_same(a, b):
    for page, n in enumerate(compare(a, b), 1):
        if n:
            ng("page %d of %s and of %s differ (%d samples)" % (page, a, b, n))


def check_differ(a, b):
    if max(compare(a, b)) < DIFFERENT:
        ng("%s and %s look the same" % (a, b))


def check_content(a, b):
    ca, cb = page_contents(qdf(a)), page_contents(qdf(b))
    if len(ca) != len(cb):
        ng("%s has %d pages, %s has %d" % (a, len(ca), b, len(cb)))
    for page, (x, y) in enumerate(zip(ca, cb), 1):
        if x != y:
            ng("the content streams of page %d of %s and of %s differ" % (page, a, b))


def main(argv):
    check, args = argv[1], argv[2:]
    if check == "wrapped":
        check_wrapped(int(args[0]), args[1], full=args[2:] == ["full"])
    elif check == "tagged":
        check_wrapped(None, args[0], tagged=True)
    elif check == "same":
        check_same(args[0], args[1])
    elif check == "differ":
        check_differ(args[0], args[1])
    elif check == "content":
        check_content(args[0], args[1])
    else:
        ng("unknown check " + check)


if __name__ == "__main__":
    main(sys.argv)
