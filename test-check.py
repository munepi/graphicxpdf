#!/usr/bin/env python3
# test-check.py -- the checks of "make test" of graphicxpdf
#
# Copyright (c) 2026 Munehiro Yamamoto <munepixyz@gmail.com>
# License: LPPL 1.3c or later
#
# Usage: python3 test-check.py <check> <arguments>
#
#   wrapped <count> <a.pdf> [full|page]
#       The content streams of the pages of <a.pdf> have <count> times
#           q <the initial graphics state> ... Do ... Q
#       where Q is the one that belongs to q.  With "full", an
#       ExtGState is set in each of them as well (dvipdfmx: "gs"
#       inside q ... Q; pdfTeX, LuaTeX: "/GfxPdfGS gs" in a form).
#       With "page", it is set right after the operators in each of
#       them, and "/GfxPdfGS gs" is in no other stream (no form is
#       made for it).
#   tagged <a.pdf>
#       As "wrapped", and each q ... Q is inside BDC ... EMC.
#   same <a.pdf> <b.pdf>
#       The pages of the two files look the same (pdftoppm).
#   differ <a.pdf> <b.pdf>
#       The pages of the two files do not look the same.
#   content <a.pdf> <b.pdf>
#       The content streams of the pages of the two files are the same.
#   cases <a.cases> <ref.pdf> <off.pdf> <on.pdf> [<as-off.pdf>]
#       The files have one page for each line of <a.cases> (see
#       test-cases.tex), and for each page:
#        * <on.pdf> (with graphicxpdf) looks like <ref.pdf> (the
#          reference);
#        * <off.pdf> (without graphicxpdf) does not look like
#          <ref.pdf> in the renderer that the line names, so the
#          change of the graphics state shows there, and <on.pdf>
#          looks like <ref.pdf> in that renderer as well;
#        * <as-off.pdf> looks like <off.pdf>.
#       The renderers are pdftoppm ("poppler"), pdftoppm -overprint or
#       gs -dOverprint=/simulate ("overprint") and gs ("gs").  What a
#       missing renderer would show is not checked; this is written.
#   extgstate <a.pdf>
#       The ExtGState dictionaries that resetgstate=full sets are in
#       <a.pdf> and have the entries of EXTGSTATE.
#   resources <a.pdf>
#       Each name that is set with "gs" in the content stream of a
#       page or of a form XObject of <a.pdf> is in the ExtGState
#       resources of that page or form.
#
# The exit status is 0 if the check passes; otherwise the reason is
# written and the exit status is 1.  qpdf (11 or later, for its JSON
# output) and pdftoppm are needed;
# Ghostscript (gs) is used if it is there.
import base64
import glob
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib

OPERATORS = (
    "1 w 0 J 0 j 10 M [] 0 d 0 g 0 G "
    "0 Tc 0 Tw 100 Tz 0 TL 0 Tr 0 Ts /RelativeColorimetric ri 1 i"
).split()

# The entries of the ExtGState of resetgstate=full
EXTGSTATE = {
    "/Type": "/ExtGState",
    "/CA": 1,
    "/ca": 1,
    "/BM": "/Normal",
    "/SMask": "/None",
    "/OP": "false",
    "/op": "false",
    "/OPM": 0,
    "/SA": "false",
    "/AIS": "false",
    "/TK": "true",
}

# Rendering: resolution, the difference of a sample (0..255) that is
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


def check_wrapped(count, name, full=False, tagged=False, page_level=False):
    data = qdf(name)
    total = 0
    n = len(OPERATORS)
    if page_level:
        contents = page_contents(data)
        if data.count(b"/GfxPdfGS gs") != sum(c.count(b"/GfxPdfGS gs") for c in contents):
            ng("%s: /GfxPdfGS gs outside the content streams of the pages" % name)
    for page, stream in enumerate(page_contents(data), 1):
        toks = tokens(stream)
        for start, end in blocks(toks):
            total += 1
            inside = toks[start:end]
            if "Do" not in inside:
                ng("%s, page %d: no Do inside q ... Q" % (name, page))
            if full and "gs" not in inside and b"/GfxPdfGS gs" not in data:
                ng("%s, page %d: no ExtGState is set" % (name, page))
            if page_level and toks[start + n + 2 : start + n + 3] != ["gs"]:
                ng("%s, page %d: no ExtGState is set after the operators" % (name, page))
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


def command(mode):
    """The command of a renderer (without the file names), or None.

    poppler: pdftoppm.  overprint: overprint is simulated.  gs:
    Ghostscript.
    """
    gs = [
        "gs", "-q", "-dBATCH", "-dNOPAUSE", "-dSAFER", "-sDEVICE=ppmraw",
        "-r%d" % DPI, "-dGraphicsAlphaBits=4", "-dTextAlphaBits=4",
    ]  # fmt: skip
    if mode == "poppler":
        return ["pdftoppm", "-r", str(DPI)]
    if mode == "overprint":
        r = subprocess.run(
            ["pdftoppm", "-h"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT
        )
        if b"-overprint" in r.stdout:
            # pdftoppm -overprint does not write PPM files
            return ["pdftoppm", "-overprint", "-png", "-r", str(DPI)]
        if shutil.which("gs"):
            return gs + ["-dOverprint=/simulate"]
    if mode == "gs" and shutil.which("gs"):
        return gs
    return None


def render(name, tmp, prefix, mode="poppler"):
    """The pages of the file as images (PPM or PNG data)."""
    if not os.path.exists(name):
        ng("no file " + name)
    out = os.path.join(tmp, prefix)
    cmd = command(mode)
    if cmd[0] == "gs":
        cmd = cmd + ["-sOutputFile=%s-%%03d.ppm" % out, name]
    else:
        cmd = cmd + [name, out]
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    message = (r.stdout + r.stderr).decode("latin-1").strip()
    if r.returncode != 0:
        ng("%s failed for %s: %s" % (cmd[0], name, message))
    if message:
        ng("%s for %s: %s" % (cmd[0], name, message))
    pages = []
    for f in sorted(glob.glob(out + "-*.p[pn][mg]")):
        with open(f, "rb") as h:
            pages.append(h.read())
    return pages


def png(data):
    """The size and the samples of a PNG image (8 bit, not interlaced)."""
    pos, idat = 8, b""
    while pos < len(data):
        n, kind = struct.unpack(">I4s", data[pos : pos + 8])
        body = data[pos + 8 : pos + 8 + n]
        if kind == b"IHDR":
            w, h, depth, colour, _, _, interlace = struct.unpack(">IIBBBBB", body)
        elif kind == b"IDAT":
            idat += body
        pos += 12 + n
    if depth != 8 or interlace != 0 or colour not in (0, 2, 4, 6):
        ng("a PNG image that the tests cannot read")
    bpp = {0: 1, 2: 3, 4: 2, 6: 4}[colour]
    raw = zlib.decompress(idat)
    row = w * bpp
    out, prev = bytearray(), bytearray(row)
    for y in range(h):
        f = raw[y * (row + 1)]
        cur = bytearray(raw[y * (row + 1) + 1 : (y + 1) * (row + 1)])
        if f:
            for i in range(row):
                a = cur[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                if f == 1:
                    x = a
                elif f == 2:
                    x = b
                elif f == 3:
                    x = (a + b) // 2
                else:  # Paeth
                    p = a + b - c
                    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                    x = a if pa <= pb and pa <= pc else b if pb <= pc else c
                cur[i] = (cur[i] + x) & 255
        out += cur
        prev = cur
    return (w, h), bytes(out)


def samples(image):
    """The size and the samples of an image (PPM P6 or PNG)."""
    if image[:4] == b"\x89PNG":
        return png(image)
    m = re.match(rb"P6\s+(?:#[^\n]*\n)*(\d+)\s+(\d+)\s+(\d+)\s", image)
    return (int(m.group(1)), int(m.group(2))), image[m.end() :]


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


def check_cases(listname, ref, off, on, as_off=None):
    if not os.path.exists(listname):
        ng("no file " + listname)
    with open(listname) as h:
        cases = [line.rstrip("\n").split("|", 3) for line in h if line.strip()]
    files = {"ref": ref, "off": off, "on": on}
    if as_off:
        files["as-off"] = as_off

    def where(i):
        return "page %d (%s, %s)" % (i + 1, cases[i][1], cases[i][3])

    shown, missing = {}, {}
    with tempfile.TemporaryDirectory() as tmp:
        for mode in ("poppler", "overprint", "gs"):
            pages = [i for i, c in enumerate(cases) if c[2] == mode]
            if mode != "poppler" and not pages:
                continue
            if command(mode) is None:
                missing[mode] = [cases[i][1] for i in pages]
                continue
            img = {k: render(f, tmp, k + "-" + mode, mode) for k, f in files.items()}
            for k, f in files.items():
                if len(img[k]) != len(cases):
                    ng("%s has %d pages, not %d" % (f, len(img[k]), len(cases)))
            for i in pages if mode != "poppler" else range(len(cases)):
                n = differences(img["on"][i], img["ref"][i])
                if n:
                    ng(
                        "%s: %s does not look like %s (%s, %d samples)"
                        % (where(i), on, ref, mode, n)
                    )
                if as_off and mode == "poppler":
                    n = differences(img["as-off"][i], img["off"][i])
                    if n:
                        ng(
                            "%s: %s does not look like %s (%d samples)"
                            % (where(i), as_off, off, n)
                        )
            for i in pages:
                if differences(img["off"][i], img["ref"][i]) < DIFFERENT:
                    ng(
                        "%s: %s looks like %s (%s): the change does not show"
                        % (where(i), off, ref, mode)
                    )
            if pages:
                shown[mode] = [cases[i][1] for i in pages]
    for mode, labels in shown.items():
        print("   shown (%s): %s" % (mode, " ".join(labels)))
    for mode, labels in missing.items():
        print("   NOT CHECKED (no renderer for %s): %s" % (mode, " ".join(labels)))
    labels = [c[1] for c in cases if c[2] == "none"]
    if labels:
        print("   no renderer to rely on: " + " ".join(labels))


def dictionaries(data, name):
    """The dictionaries that are the values of the keys <name>."""
    found = []
    for m in re.finditer(name + rb"\s*<<", data):
        depth, pos = 1, m.end()
        for t in re.finditer(rb"<<|>>", data[pos:]):
            depth += 1 if t.group() == b"<<" else -1
            if depth == 0:
                toks = data[pos : pos + t.start()].decode("latin-1").split()
                found.append(dict(zip(toks[::2], toks[1::2])))
                break
    return found


def check_extgstate(name):
    data = qdf(name)
    # (x)dvipdfmx: the name that follows the operators, /DPX_GS<number>.
    # (The ExtGState that pdf:exgstate sets in front of Q is another
    # one: the values that dvipdfmx takes for the initial ones.)
    names = set()
    n = len(OPERATORS)
    for stream in page_contents(data):
        toks = tokens(stream)
        for start, _ in blocks(toks):
            if toks[start + n + 2 : start + n + 3] == ["gs"]:
                names.add(toks[start + n + 1])
    # pdfTeX, LuaTeX without the PDF management: /GfxPdfGS in a form
    if not names and b"/GfxPdfGS gs" in data:
        names.add("/GfxPdfGS")
    if not names:
        ng("%s: no ExtGState of resetgstate=full is set" % name)
    for key in sorted(names):
        found = dictionaries(data, key.encode("latin-1") + rb"(?![0-9A-Za-z])")
        if not found:
            ng("%s: no ExtGState dictionary %s" % (name, key))
        for d in found:
            for k, v in d.items():
                try:
                    d[k] = float(v)
                except ValueError:
                    pass
            if d != EXTGSTATE:
                ng(
                    "%s: the ExtGState %s is << %s >>"
                    % (name, key, " ".join("%s %s" % kv for kv in sorted(d.items())))
                )


def check_resources(name):
    if not os.path.exists(name):
        ng("no file " + name)
    r = subprocess.run(
        ["qpdf", "--json=2", "--json-stream-data=inline", "--decode-level=generalized", name],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if r.returncode not in (0, 3):
        ng("qpdf failed for %s: %s" % (name, r.stderr.decode("latin-1")))
    objects = json.loads(r.stdout)["qpdf"][1]

    def resolve(value):
        """The dictionary (or other value) that <value> stands for."""
        while isinstance(value, str) and value.endswith(" R"):
            obj = objects.get("obj:" + value, {})
            value = obj["stream"]["dict"] if "stream" in obj else obj.get("value")
        return value

    def data(ref):
        stream = objects.get("obj:" + ref, {}).get("stream", {})
        return base64.b64decode(stream.get("data", ""))

    def check(where, content, resources):
        toks = tokens(content)
        used = {toks[i - 1] for i, t in enumerate(toks) if t == "gs" and i}
        known = resolve((resolve(resources) or {}).get("/ExtGState")) or {}
        for key in sorted(used - set(known)):
            ng("%s, %s: %s gs, but no such ExtGState in its resources" % (name, where, key))
        return len(used)

    total = 0
    for key, obj in objects.items():
        if "stream" in obj:
            d = obj["stream"]["dict"]
            if d.get("/Subtype") == "/Form":
                total += check("form " + key[4:], data(key[4:]), d.get("/Resources"))
        elif isinstance(obj.get("value"), dict) and obj["value"].get("/Type") == "/Page":
            d = obj["value"]
            contents = d.get("/Contents", [])
            if isinstance(contents, str):
                contents = resolve(contents) if "stream" not in objects.get("obj:" + contents, {}) else [contents]
            node, resources = d, None
            while node is not None and resources is None:
                resources = node.get("/Resources")
                node = resolve(node.get("/Parent"))
            total += check("page " + key[4:], b" ".join(data(c) for c in contents), resources)
    if not total:
        ng("%s: no ExtGState is set with gs" % name)


def main(argv):
    check, args = argv[1], argv[2:]
    if check == "wrapped":
        check_wrapped(
            int(args[0]),
            args[1],
            full=args[2:] == ["full"],
            page_level=args[2:] == ["page"],
        )
    elif check == "tagged":
        check_wrapped(None, args[0], tagged=True)
    elif check == "same":
        check_same(args[0], args[1])
    elif check == "differ":
        check_differ(args[0], args[1])
    elif check == "content":
        check_content(args[0], args[1])
    elif check == "cases":
        check_cases(*args)
    elif check == "extgstate":
        check_extgstate(args[0])
    elif check == "resources":
        check_resources(args[0])
    else:
        ng("unknown check " + check)


if __name__ == "__main__":
    main(sys.argv)
