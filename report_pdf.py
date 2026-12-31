"""Writes a report as a PDF styled like the project website. Standard library only.

The same file is used by paloalto_audit and paloalto_redteam. Keep the two copies identical.
"""
import math
import os
import zlib

WIDTH, HEIGHT, MARGIN = 612, 792, 44
TOP, BOTTOM = 44, 54
BRAND = "fa582d"
THEMES = {
    "dark": {"bg": "0f0f0f", "surface": "1a1a1a", "line": "343434", "ink": "f4f4f3", "ink2": "bdbdbb", "ink3": "8e8e8c",
             "red": "dc3c3d", "orange": "f18a59", "yellow": "fbb315", "gray": "9aa3ad", "dim": "5d636b", "green": "53c556", "brand": BRAND},
    "light": {"bg": "ffffff", "surface": "f3f2ee", "line": "d5d4cf", "ink": "141414", "ink2": "4b4b4b", "ink3": "656565",
              "red": "dc3c3d", "orange": "f18a59", "yellow": "fbb315", "gray": "8a93a0", "dim": "c2c7ce", "green": "006c10", "brand": BRAND},
}


def ring(x, y, radius):
    return [(x + radius * math.cos(math.pi * i / 24), y + radius * math.sin(math.pi * i / 24)) for i in range(49)]


ICONS = {  # (line width, points) on the website icons' 32 x 32 grid
    "audit": [(2.4, ring(14.8, 14.8, 6)), (2.4, [(19.2, 19.2), (23.4, 23.4)]), (2, [(12.2, 15), (14.1, 16.9), (17.5, 13.1)])],
    "redteam": [(2.4, ring(16, 16, 5)), (2.4, [(16, 8.5), (16, 12.5)]), (2.4, [(16, 19.5), (16, 23.5)]),
                (2.4, [(8.5, 16), (12.5, 16)]), (2.4, [(19.5, 16), (23.5, 16)])],
}
# Character widths of the built-in PDF fonts for ASCII 32 to 126, in 1/1000 of the font size.
REGULAR = [278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278] + [556] * 10 + [
    278, 278, 584, 584, 584, 556, 1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778, 667,
    778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556, 333, 556, 556, 500, 556, 556, 278, 556,
    556, 222, 222, 500, 222, 833, 556, 556, 556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584]
BOLD = [278, 333, 474, 556, 556, 889, 722, 238, 333, 333, 389, 584, 278, 333, 278, 278] + [556] * 10 + [
    333, 333, 584, 584, 584, 611, 975, 722, 722, 722, 722, 667, 611, 778, 722, 278, 556, 722, 611, 833, 722, 778, 667,
    778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 333, 278, 333, 584, 556, 333, 556, 611, 556, 611, 556, 333, 611,
    611, 278, 278, 556, 278, 889, 611, 611, 611, 611, 389, 556, 333, 611, 556, 778, 556, 556, 500, 389, 280, 389, 584]


def text_width(text, size, bold=False):
    table = BOLD if bold else REGULAR
    return sum(table[ord(c) - 32] if 32 <= ord(c) <= 126 else 1000 for c in text) * size / 1000


def wrap(text, size, bold, limit):
    """Split text into lines that fit, breaking inside a word only when it is wider than a line."""
    lines, line = [], ""
    for word in str(text).split():
        joined = line + " " + word if line else word
        if text_width(joined, size, bold) <= limit:
            line = joined
            continue
        if line:
            lines.append(line)
        while len(word) > 1 and text_width(word, size, bold) > limit:
            cut, used = 1, text_width(word[0], size, bold)
            while used + text_width(word[cut], size, bold) <= limit:
                used += text_width(word[cut], size, bold)
                cut += 1
            lines.append(word[:cut])
            word = word[cut:]
        line = word
    return lines + [line] if line or not lines else lines


def rgb(color):
    return " ".join("%.3f" % (int(color[i:i + 2], 16) / 255) for i in (0, 2, 4))


class Canvas:
    """Pages of drawing commands. y is measured down from the top of the page."""

    def __init__(self, theme):
        self.colors = THEMES[theme]
        self.pages = []
        self.new_page()

    def new_page(self):
        self.pages.append([])
        self.rect(0, 0, WIDTH, HEIGHT, self.colors["bg"])
        self.y = TOP

    def draw(self, command):
        self.pages[-1].append(command)

    def rect(self, x, y, w, h, fill):
        self.draw("%s rg %.2f %.2f %.2f %.2f re f" % (rgb(fill), x, HEIGHT - y - h, w, h))

    def card(self, x, y, w, h, fill, line=None, r=6):
        b, t, k = HEIGHT - y - h, HEIGHT - y, r * 0.448
        right = x + w
        path = ("%.2f %.2f m %.2f %.2f l %.2f %.2f %.2f %.2f %.2f %.2f c %.2f %.2f l %.2f %.2f %.2f %.2f %.2f %.2f c "
                "%.2f %.2f l %.2f %.2f %.2f %.2f %.2f %.2f c %.2f %.2f l %.2f %.2f %.2f %.2f %.2f %.2f c h") % (
            x + r, b, right - r, b, right - k, b, right, b + k, right, b + r,
            right, t - r, right, t - k, right - k, t, right - r, t,
            x + r, t, x + k, t, x, t - k, x, t - r,
            x, b + r, x, b + k, x + k, b, x + r, b)
        if line:
            self.draw("%s rg %s RG 0.75 w %s B" % (rgb(fill), rgb(line), path))
        else:
            self.draw("%s rg %s f" % (rgb(fill), path))

    def text(self, x, y, value, size, color, bold=False):
        raw = value.encode("cp1252", "replace").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")
        self.draw("BT /%s %.2f Tf %s rg %.2f %.2f Td (%s) Tj ET" % (
            "B" if bold else "R", size, rgb(color), x, HEIGHT - y, raw.decode("latin-1")))

    def icon(self, name, x, y, size):
        s = size / 32
        self.card(x + 3 * s, y + 5 * s, 26 * s, 22 * s, BRAND, r=4 * s)
        for width, stroke in ICONS[name]:
            points = ["%.2f %.2f" % (x + px * s, HEIGHT - y - py * s) for px, py in stroke]
            self.draw("1 1 1 RG %.2f w 1 J 1 j %s m %s S" % (width * s, points[0], " ".join(p + " l" for p in points[1:])))

    def room(self, height):
        if self.y + height > HEIGHT - BOTTOM:
            self.new_page()

    def save(self, title):
        """Return the finished file as bytes."""
        objects = [b"<< /Type /Catalog /Pages 2 0 R >>", None,
                   b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
                   b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
                   b"<< /Title <" + (b"\xfe\xff" + title.encode("utf-16-be", "replace")).hex().encode() + b"> >>"]
        kids = []
        for commands in self.pages:
            stream = zlib.compress("\n".join(commands).encode("latin-1"))
            objects.append(b"<< /Length %d /Filter /FlateDecode >>\nstream\n" % len(stream) + stream + b"\nendstream")
            objects.append(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %d %d] /Resources << /Font << /R 3 0 R /B 4 0 R >> >> "
                           b"/Contents %d 0 R >>" % (WIDTH, HEIGHT, len(objects)))
            kids.append(b"%d 0 R" % len(objects))
        objects[1] = b"<< /Type /Pages /Count %d /Kids [%s] >>" % (len(kids), b" ".join(kids))
        out, offsets = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"), []
        for number, body in enumerate(objects, 1):
            offsets.append(len(out))
            out += b"%d 0 obj\n" % number + body + b"\nendobj\n"
        start = len(out)
        out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
        out += b"".join(b"%010d 00000 n \n" % o for o in offsets)
        out += b"trailer\n<< /Size %d /Root 1 0 R /Info 5 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, start)
        return bytes(out)


def paragraph(c, text, size, color, x=MARGIN, width=WIDTH - 2 * MARGIN):
    for line in wrap(text, size, False, width):
        c.room(size * 1.5)
        c.text(x, c.y + size, line, size, color)
        c.y += size * 1.5


def finding(c, item):
    """Draw one card. It stays on one page unless it is longer than a page."""
    colors, inner = c.colors, WIDTH - 2 * MARGIN - 32
    accent = colors[item["color"]]
    lines = [(14.5, 0, t, 10.5, "ink", True) for t in wrap(item["title"], 10.5, True, inner)]
    for label, value in item["rows"]:
        for i, t in enumerate(wrap(value, 9, False, inner - 44)):
            lines.append((13, 44, t, 9, "ink2", False, label if i == 0 else ""))
    head, pad = 24, 12
    total = head + pad * 2 + sum(l[0] for l in lines)
    if total <= HEIGHT - TOP - BOTTOM:
        c.room(total)
    first = True
    while lines:
        used = pad * 2 + (head if first else 0)
        free = HEIGHT - BOTTOM - c.y - used
        take, height = 0, 0
        while take < len(lines) and height + lines[take][0] <= free:
            height += lines[take][0]
            take += 1
        if not take:
            c.new_page()
            continue
        c.card(MARGIN, c.y, WIDTH - 2 * MARGIN, used + height, colors["surface"], colors["line"])
        c.rect(MARGIN, c.y + 6, 3, used + height - 12, accent)
        x, y = MARGIN + 16, c.y + pad
        if first:
            tag = item["tag"].upper()
            w = text_width(tag, 7.5, True) + 14
            light = sum(int(accent[i:i + 2], 16) * k for i, k in ((0, .299), (2, .587), (4, .114))) > 125
            c.card(x, y, w, 15, accent, r=4)
            c.text(x + 7, y + 10.3, tag, 7.5, "141414" if light else "ffffff", True)
            c.text(x + w + 8, y + 10.5, wrap(item["ref"], 8, False, inner - w - 8)[0], 8, colors["ink3"])
            y += head
        for line in lines[:take]:
            if len(line) > 6 and line[6]:
                c.text(x, y + 9.5, line[6], 9, colors["ink3"], True)
            c.text(x + line[1], y + 9.5, line[2], line[3], colors[line[4]], line[5])
            y += line[0]
        c.y += used + height + 8
        lines, first = lines[take:], False
        if lines:
            c.new_page()


def table(c, columns, rows):
    """Draw a grid. A row is a list of cells, each a list of (text, color, bold) paragraphs, or a dict with title and
    lines for a full-width band. The header repeats on each page."""
    colors, size, step, pad = c.colors, 8, 11, 6
    full = WIDTH - 2 * MARGIN

    def header():
        c.rect(MARGIN, c.y, full, 20, colors["surface"])
        c.rect(MARGIN, c.y + 20, full, 1.5, colors["ink3"])
        x = MARGIN
        for label, width in columns:
            c.text(x + pad, c.y + 13, label, 8, colors["ink"], True)
            x += width
        c.y += 21.5

    header()
    for row in rows:
        if isinstance(row, dict):
            lines = [(t, 9.5, "ink", True) for t in wrap(row["title"], 9.5, True, full - 24)]
            lines += [(t, 8, "ink2", False) for text in row["lines"] for t in wrap(text, 8, False, full - 24)]
            height = len(lines) * 12 + 14
            # Keep the band with at least the first row below it.
            if c.y + height + 70 > HEIGHT - BOTTOM:
                c.new_page()
                header()
            c.rect(MARGIN, c.y, full, height, colors["surface"])
            c.rect(MARGIN, c.y, 3, height, BRAND)
            for i, (line, points, color, bold) in enumerate(lines):
                c.text(MARGIN + 12, c.y + 16 + i * 12, line, points, colors[color], bold)
            c.y += height
            c.rect(MARGIN, c.y, full, 0.5, colors["line"])
            continue
        cells = [[(line, color, bold) for text, color, bold in cell for line in wrap(text, size, bold, width - 2 * pad)]
                 for cell, (_, width) in zip(row, columns)]
        height = max(map(len, cells)) * step + 2 * pad
        if c.y + height > HEIGHT - BOTTOM:
            c.new_page()
            header()
        x = MARGIN
        for cell, (_, width) in zip(cells, columns):
            for i, (line, color, bold) in enumerate(cell):
                c.text(x + pad, c.y + pad + 8 + i * step, line, size, colors[color], bold)
            x += width
            if x < MARGIN + full - 1:
                c.rect(x, c.y, 0.5, height, colors["line"])
        c.y += height
        c.rect(MARGIN, c.y, full, 0.5, colors["line"])
    c.y += 8


def centered(c, y, text, size, color, bold=False):
    c.text((WIDTH - text_width(text, size, bold)) / 2, y, text, size, color, bold)


def cover(c, app, icon, title, facts, tiles, notes, grade=None):
    colors, box = c.colors, 400
    left = (WIDTH - box) / 2
    c.rect(0, 0, WIDTH, 6, BRAND)
    top = 36 if grade else 84  # the grade needs the extra room
    c.icon(icon, WIDTH / 2 - 36, top, 72)
    # Letter-spaced small capitals, then the title between two thin rules.
    label, gap = app.upper(), 2.2
    x = (WIDTH - text_width(label, 10, True) - gap * (len(label) - 1)) / 2
    for char in label:
        c.text(x, top + 94, char, 10, colors["ink3"], True)
        x += text_width(char, 10, True) + gap
    c.rect(left, top + 114, box, 0.75, colors["line"])
    c.y = top + 130
    for line in wrap(title, 32, True, box + 80):
        centered(c, c.y + 30, line, 32, colors["ink"], True)
        c.y += 38
    c.y += 14
    c.rect(left, c.y, box, 0.75, colors["line"])
    c.rect(WIDTH / 2 - 30, c.y - 1, 60, 2.5, BRAND)
    c.y += 34

    if grade:
        letter, color, reason = grade
        c.y -= 14
        centered(c, c.y + 9, "Overall grade", 9, colors["ink3"])
        centered(c, c.y + 62, letter, 60, colors[color], True)
        centered(c, c.y + 82, reason, 10.5, colors["ink2"])
        c.y += 104

    # Close the gaps when a long set of notes would otherwise run into the footer.
    crowded = grade and sum(len(wrap(note, 8.5, False, box)) * 12.5 + 6 for note in notes) > 70
    gap = 5 if crowded else 8
    for label, value in facts:
        lines = wrap(value, 11, True, box - 150)[:3]
        c.text(left, c.y + 12, label, 11, colors["ink3"])
        for line in lines:
            c.text(left + box - text_width(line, 11, True), c.y + 12, line, 11, colors["ink"], True)
            c.y += 15
        c.y += gap
        c.rect(left, c.y, box, 0.5, colors["line"])
        c.y += gap
    c.y += 10 if crowded else 26

    w = box / len(tiles)
    for i, (label, number, color) in enumerate(tiles):
        middle = left + w * (i + 0.5)
        c.text(middle - text_width(str(number), 26, True) / 2, c.y + 26, str(number), 26, colors["ink"], True)
        c.rect(middle - 16, c.y + 36, 32, 2.5, colors[color])
        c.text(middle - text_width(label, 9) / 2, c.y + 53, label, 9, colors["ink2"])
    c.y += 84
    for note in notes:
        for line in wrap(note, 8.5, False, box):
            centered(c, c.y + 9, line, 8.5, colors["ink3"])
            c.y += 12.5
        c.y += 6


def build(app, icon, title, facts, tiles, notes, sections, light=False, grade=None):
    """Each section starts on a new page, unless a fourth value of True lets it share the previous one.
    grade: (letter, color, reason), if there is one. facts: (label, value). tiles: (label, count, color). sections: (heading, intro, entries), where an entry is a
    plain string, a card (dict with tag, color, ref, title, rows) or a table (dict with columns, rows)."""
    c = Canvas("light" if light else "dark")
    colors, full = c.colors, WIDTH - 2 * MARGIN
    cover(c, app, icon, title, facts, tiles, notes, grade)
    c.y = HEIGHT  # the first section starts on a new page
    for name, intro, entries, *share_page in [s for s in sections if s[2]]:
        if share_page and c.y + 130 <= HEIGHT - BOTTOM:
            c.y += 22
        else:
            c.new_page()
        c.text(MARGIN, c.y + 14, name, 17, colors["ink"], True)
        c.rect(MARGIN, c.y + 27, full, 2, BRAND)
        c.y += 42
        if intro:
            paragraph(c, intro, 9, colors["ink2"])
            c.y += 8
        for entry in entries:
            if isinstance(entry, dict):
                if "columns" in entry:
                    table(c, entry["columns"], entry["rows"])
                else:
                    finding(c, entry)
                continue
            c.room(14)
            c.rect(MARGIN + 2, c.y + 5, 4, 4, BRAND)
            paragraph(c, entry, 9.5, colors["ink2"], MARGIN + 16, full - 16)
            c.y += 6

    pages = c.pages
    for number, page in enumerate(pages, 1):
        c.pages = [page]
        c.rect(MARGIN, HEIGHT - 38, full, 0.75, colors["line"])
        c.text(MARGIN, HEIGHT - 23, "Sensitive: describes your network. Not affiliated with Palo Alto Networks.", 7.5, colors["ink3"])
        label = "Page %d of %d" % (number, len(pages))
        c.text(WIDTH - MARGIN - text_width(label, 7.5), HEIGHT - 23, label, 7.5, colors["ink3"])
    c.pages = pages
    return c.save("%s: %s" % (title, facts[0][1]))


def write_private(path, data):
    """Save so that only this user can read the file, including when it replaces an older one."""
    handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(handle, "wb") as out:
        os.chmod(path, 0o600)
        out.write(data)
