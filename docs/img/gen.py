"""Generate the explainer's SVG diagrams. Usage: python3 gen.py <outdir>"""
import sys, os

OUT = sys.argv[1]
W = 840
INK, MUTED, GRID, LINE, PANEL = "#24354c", "#5b6b80", "#dbe2ea", "#9aa8ba", "#f4f6f9"
TEAL, BROWN, PURPLE, BLUE, RED = "#00967a", "#994414", "#7441ae", "#257de0", "#dc3c3d"
TEAL_T, BROWN_T, PURPLE_T, BLUE_T = "#dff3ee", "#f6e6dc", "#ece4f6", "#dfecfb"
SANS = "-apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class Svg:
    def __init__(self, h, title):
        self.h, self.title, self.el = h, title, []

    def add(self, s):
        self.el.append(s)

    def rect(self, x, y, w, h, fill=PANEL, stroke=None, rx=4, sw=1.5, dash=None):
        a = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}"'
        if stroke:
            a += f' stroke="{stroke}" stroke-width="{sw}"'
        if dash:
            a += f' stroke-dasharray="{dash}"'
        self.add(a + "/>")

    def text(self, x, y, s, size=14, fill=INK, anchor="start", bold=False, mono=False):
        a = f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}"'
        if anchor != "start":
            a += f' text-anchor="{anchor}"'
        if bold:
            a += ' font-weight="bold"'
        if mono:
            a += f' font-family="{MONO}"'
        self.add(a + f">{esc(s)}</text>")

    def line(self, x1, y1, x2, y2, stroke=LINE, sw=1.5, dash=None, arrow=False):
        a = f'<path d="M{x1} {y1}L{x2} {y2}" stroke="{stroke}" stroke-width="{sw}" fill="none"'
        if dash:
            a += f' stroke-dasharray="{dash}"'
        if arrow:
            a += ' marker-end="url(#arr)"'
        self.add(a + "/>")

    def path(self, d, stroke=LINE, sw=1.5, fill="none", arrow=False, dash=None):
        a = f'<path d="{d}" stroke="{stroke}" stroke-width="{sw}" fill="{fill}"'
        if arrow:
            a += ' marker-end="url(#arr)"'
        if dash:
            a += f' stroke-dasharray="{dash}"'
        self.add(a + "/>")

    def circle(self, x, y, r, fill="white", stroke=None, sw=1.5, dash=None):
        a = f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}"'
        if stroke:
            a += f' stroke="{stroke}" stroke-width="{sw}"'
        if dash:
            a += f' stroke-dasharray="{dash}"'
        self.add(a + "/>")

    def save(self, name):
        head = (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {self.h}" role="img">\n'
            f"<title>{esc(self.title)}</title>\n"
            f'<defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
            f'markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="{MUTED}"/></marker></defs>\n'
            f'<rect width="{W}" height="{self.h}" fill="white"/>\n'
            f'<g font-family="{SANS}">\n'
        )
        with open(os.path.join(OUT, name), "w") as f:
            f.write(head + "\n".join(self.el) + "\n</g>\n</svg>\n")


# ---------------------------------------------------------------- D1 hash chains
def chains():
    s = Svg(500, "A one-time signature from hash chains, and what breaks when a key signs twice")
    s.text(24, 30, "A one-time signature: reveal one value on each of 32 hash chains", 16, bold=True)
    x0, step = 172, 33
    xs = [x0 + step * p for p in range(16)]
    s.text(xs[0], 62, "secret", 12, MUTED, "middle")
    s.text(xs[15], 62, "public end", 12, MUTED, "middle")
    s.line(xs[1] + 14, 58, xs[14] - 30, 58, MUTED, 1.2, arrow=True)
    s.text((xs[1] + xs[14]) / 2, 50, "hash, hash, hash … 15 steps", 12, MUTED, "middle")
    for p in (0, 5, 10, 15):
        s.text(xs[p], 82, str(p), 11, MUTED, "middle")
    digits = [9, 3, 12, 6]
    for r, d in enumerate(digits):
        y = 106 + r * 40
        s.text(24, y + 5, f"chain {r + 1}", 14)
        s.line(xs[0], y, xs[15], y, GRID, 2)
        for p in range(16):
            if p == d:
                s.circle(xs[p], y, 11, TEAL, "white", 2)
            elif p == 0:
                s.circle(xs[p], y, 8, INK)
            elif p < d:
                s.circle(xs[p], y, 7, "white", LINE, 1.5, "3 2")
            else:
                s.circle(xs[p], y, 7, TEAL_T, TEAL, 1.5)
        s.text(xs[15] + 30, y + 5, f"message digit {d}", 14)
    s.text((xs[0] + xs[15]) / 2, 270, "… 28 more chains, one per hex digit of the message hash", 13, MUTED, "middle")
    # legend
    ly = 300
    items = [
        (lambda x: s.circle(x, ly - 4, 7, INK), "secret start"),
        (lambda x: s.circle(x, ly - 4, 7, "white", LINE, 1.5, "3 2"), "only the signer can compute"),
        (lambda x: s.circle(x, ly - 4, 8, TEAL, "white", 2), "revealed in the signature"),
        (lambda x: s.circle(x, ly - 4, 7, TEAL_T, TEAL, 1.5), "anyone can hash forward"),
    ]
    lx = [24, 150, 372, 580]
    for (draw, label), x in zip(items, lx):
        draw(x + 8)
        s.text(x + 22, ly, label, 13, MUTED)
    # second panel
    s.line(24, 330, W - 24, 330, GRID, 1)
    s.text(24, 362, "Sign two messages with one key and the chain leaks", 16, bold=True)
    y = 420
    s.text(24, y + 5, "chain 1", 14)
    s.line(xs[0], y, xs[15], y, GRID, 2)
    for p in range(16):
        if p == 9:
            s.circle(xs[p], y, 11, TEAL, "white", 2)
        elif p == 4:
            s.circle(xs[p], y, 11, RED, "white", 2)
        elif p == 0:
            s.circle(xs[p], y, 8, INK)
        elif p < 4:
            s.circle(xs[p], y, 7, "white", LINE, 1.5, "3 2")
        else:
            s.circle(xs[p], y, 7, "#fbe3e3", RED, 1.5)
    s.text(xs[9], y - 20, "first signature: 9", 12, MUTED, "middle")
    s.text(xs[4], y - 20, "second signature: 4", 12, INK, "middle")
    s.path(f"M{xs[4]} {y + 22}v8H{xs[15]}v-8", RED, 1.5)
    s.text((xs[4] + xs[15]) / 2, y + 50, "a forger can now produce every position from 4 up", 13, INK, "middle")
    s.save("hash-chains.svg")


# ---------------------------------------------------------------- D2 lopsided tree
def tree():
    s = Svg(408, "A lopsided Merkle tree over four one-time keys. The root is the public key")
    s.text(24, 30, "Four one-time keys under one 16-byte root", 16, bold=True)
    root, n1, n2 = (250, 84), (350, 164), (450, 244)
    l0, l1, l2, l3 = (140, 164), (240, 244), (340, 324), (560, 324)
    for a, b in ((root, l0), (root, n1), (n1, l1), (n1, n2), (n2, l2), (n2, l3)):
        s.line(a[0], a[1], b[0], b[1], LINE, 1.5)
    # first signature highlight: l0 -> root, with n1 as the sibling sent along
    s.line(root[0], root[1], l0[0], l0[1], TEAL, 3)

    def box(c, w, h, label, sub=None, fill=PANEL, stroke=LINE, fg=INK, bold=False, dash=None, sw=1.5):
        s.rect(c[0] - w / 2, c[1] - h / 2, w, h, fill, stroke, 6, sw, dash)
        if sub:
            s.text(c[0], c[1] - 2, label, 13, fg, "middle", bold)
            s.text(c[0], c[1] + 14, sub, 11, fg if fg != INK else MUTED, "middle")
        else:
            s.text(c[0], c[1] + 5, label, 13, fg, "middle", bold)

    box(root, 150, 40, "root = public key", "16 bytes", "white", INK, INK, True, sw=2)
    box(n1, 76, 34, "hash", None, BLUE_T, BLUE, INK, sw=2)
    box(n2, 76, 34, "hash")
    box(l0, 124, 42, "one-time key 1", "used first", TEAL, TEAL, "white", True)
    box(l1, 124, 42, "one-time key 2", None)
    box(l2, 124, 42, "one-time key 3", None)
    box(l3, 124, 42, "one-time key 4", None)
    s.text(n1[0] + 48, n1[1] - 4, "sent with the", 12, INK)
    s.text(n1[0] + 48, n1[1] + 12, "first signature", 12, INK)
    # size table
    tx = 648
    s.rect(tx - 16, 60, 192, 176, "white", GRID, 8)
    s.text(tx, 86, "Signature", 13, MUTED)
    s.text(tx + 160, 86, "Bytes", 13, MUTED, "end")
    s.line(tx, 96, tx + 160, 96, GRID, 1)
    for i, (n, b) in enumerate((("1st", "548"), ("2nd", "564"), ("3rd", "580"), ("4th", "580"))):
        y = 122 + i * 30
        s.text(tx, y, n, 14, INK, bold=(i == 0))
        s.text(tx + 160, y, b, 14, INK, "end", bold=(i == 0))
    s.text(24, 368, "A signature is one chain signature plus the hashes on the path to the root.", 13, MUTED)
    s.text(24, 388, "The first key sits right under the root, so its path is one hash.", 13, MUTED)
    s.save("merkle-tree.svg")


# ---------------------------------------------------------------- D3 SHRINCS key
def key():
    s = Svg(350, "A SHRINCS public key has a stateful root and a stateless root")
    s.text(24, 30, "A SHRINCS public key: 48 bytes, two ways to sign", 16, bold=True)
    bx, by, bw, bh = 180, 66, 160, 46
    segs = [("public seed", PANEL, LINE), ("stateless root", BROWN_T, BROWN), ("stateful root", TEAL_T, TEAL)]
    for i, (label, fill, stroke) in enumerate(segs):
        s.rect(bx + i * bw, by, bw, bh, fill, stroke, 0, 1.5)
        s.text(bx + i * bw + bw / 2, by + 28, label, 14, INK, "middle", True)
        s.text(bx + i * bw + bw / 2, by - 8, "16 bytes", 12, MUTED, "middle")
    # boxes
    def panel(x, colour, tint, head, lines, sig):
        s.rect(x, 176, 372, 150, "white", colour, 8, 1.5)
        s.rect(x, 176, 372, 34, tint, colour, 8, 1.5)
        s.text(x + 16, 199, head, 14, INK, bold=True)
        for i, l in enumerate(lines):
            s.text(x + 16, 234 + i * 22, l, 13, INK)
        s.text(x + 356, 308, sig, 22, INK, "end", True)
        s.text(x + 356, 284, "signature", 12, MUTED, "end")

    panel(24, BROWN, BROWN_T, "Stateless path: the backup",
          ["Huge tree, leaf picked at random", "No counter to keep", "Works after a restore from seed"], "5,777 B")
    panel(444, TEAL, TEAL_T, "Stateful path: everyday spends",
          ["Small tree of one-time keys", "Signer must store a counter", "Never reuse a one-time key"], "548 B")
    s.path(f"M{bx + bw * 1.5} {by + bh}V144H210V172", BROWN, 1.5, arrow=True)
    s.path(f"M{bx + bw * 2.5} {by + bh}V144H630V172", TEAL, 1.5, arrow=True)
    s.save("shrincs-key.svg")


# ---------------------------------------------------------------- D4 view key
def viewkey():
    s = Svg(380, "The signer exports a 1,125-byte view key to the watch-only wallet")
    s.text(24, 30, "Sent once: the view key, 1,125 bytes", 16, bold=True)
    # signer
    s.rect(24, 52, 330, 304, "white", LINE, 8)
    s.text(40, 78, "Signer", 15, bold=True)
    s.text(338, 78, "keeps the secrets", 12, MUTED, "end")
    s.text(40, 106, "64 anchors: small stateful trees", 13)
    for i in range(64):
        x, y = 44 + (i % 16) * 18.6, 118 + (i // 16) * 20
        s.path(f"M{x:.1f} {y + 14}l6 -12l6 12z", TEAL, 1, TEAL_T)
    s.text(40, 226, "4 stateless keys", 13)
    for i in range(4):
        x = 44 + i * 44
        s.path(f"M{x} {272}l16 -32l16 32z", BROWN, 1.2, BROWN_T)
    s.text(40, 302, "Seed, one-time secret keys, counters", 13)
    s.text(40, 322, "Needed only to spend", 13, MUTED)
    # arrow
    s.line(362, 204, 446, 204, MUTED, 2, arrow=True)
    s.text(404, 190, "roots only", 12, MUTED, "middle")
    # wallet
    s.rect(454, 52, 362, 304, "white", LINE, 8)
    s.text(470, 78, "Watch-only wallet", 15, bold=True)
    s.text(800, 78, "holds the view key", 12, MUTED, "end")
    rows = [
        ("Chain code", "32 B"),
        ("64 anchor roots, 16 B each", "1,024 B"),
        ("4 stateless roots, 16 B each", "64 B"),
        ("Parameters K, N, M", "5 B"),
    ]
    s.rect(470, 94, 330, 26, PANEL, LINE, 4, 1)
    s.text(480, 112, rows[0][0], 13)
    s.text(790, 112, rows[0][1], 13, INK, "end", True)
    s.text(470, 144, rows[1][0], 13)
    s.text(800, 144, rows[1][1], 13, INK, "end", True)
    for i in range(64):
        x, y = 470 + (i % 16) * 20.6, 154 + (i // 16) * 18
        s.rect(round(x, 1), y, 14, 12, TEAL_T, TEAL, 2, 1)
    s.text(470, 250, rows[2][0], 13)
    s.text(800, 250, rows[2][1], 13, INK, "end", True)
    for i in range(4):
        s.rect(470 + i * 20.6, 260, 14, 12, BROWN_T, BROWN, 2, 1)
    s.text(470, 300, rows[3][0], 13)
    s.text(800, 300, rows[3][1], 13, INK, "end", True)
    s.line(470, 314, 800, 314, GRID, 1)
    s.text(470, 338, "Derives every address. Cannot sign.", 13, MUTED)
    s.text(800, 338, "1,125 B", 14, INK, "end", True)
    s.save("view-key.svg")


# ---------------------------------------------------------------- D5 address tree
def address():
    s = Svg(590, "An HD-SHRINCS address is a P2MR script tree with eight candidate leaves and one fallback leaf")
    s.text(24, 30, "Address 7: one script tree, 8 candidate keys, 1 fallback key", 16, bold=True)
    picks = [12, 48, 32, 37, 51, 43, 28, 18]
    lw, lh, gap, lx0, ly = 66, 64, 12, 40, 316
    cx = [lx0 + i * (lw + gap) + lw / 2 for i in range(8)]
    pair = [((cx[2 * i] + cx[2 * i + 1]) / 2, 262) for i in range(4)]
    quad = [((pair[2 * i][0] + pair[2 * i + 1][0]) / 2, 210) for i in range(2)]
    sub = ((quad[0][0] + quad[1][0]) / 2, 158)
    fb = (744, ly + lh / 2)
    root = (520, 104)
    # edges
    for i in range(8):
        s.line(cx[i], ly, pair[i // 2][0], pair[i // 2][1])
    for i in range(4):
        s.line(pair[i][0], pair[i][1], quad[i // 2][0], quad[i // 2][1])
    for q in quad:
        s.line(q[0], q[1], sub[0], sub[1])
    s.line(sub[0], sub[1], root[0], root[1])
    s.line(root[0], root[1], fb[0], ly)
    for n in pair + quad + [sub]:
        s.circle(n[0], n[1], 6, "white", MUTED, 1.5)
    s.text(sub[0] - 14, sub[1] - 8, "hash of the 8 candidate leaves", 12, MUTED, "end")
    # root / output
    s.rect(root[0] - 150, 54, 300, 28, PANEL, LINE, 6)
    s.text(root[0], 73, "P2MR output:  OP_2 <32-byte root>", 13, INK, "middle", mono=True)
    s.line(root[0], 82, root[0], 96, MUTED, 1.5)
    s.circle(root[0], root[1], 8, INK)
    s.text(root[0] + 16, root[1] + 5, "root", 13, INK, bold=True)
    # leaves
    for i, a in enumerate(picks):
        x = lx0 + i * (lw + gap)
        s.rect(x, ly, lw, lh, TEAL_T, TEAL, 6)
        s.add(f'<path d="M{x} {ly + 20}V{ly + 6}a6 6 0 0 1 6 -6H{x + lw - 6}a6 6 0 0 1 6 6V{ly + 20}z" '
              f'fill="{BLUE_T}" stroke="{BLUE}" stroke-width="1.5"/>')
        s.text(x + lw / 2, ly + 15, "blind", 11, INK, "middle")
        s.text(x + lw / 2, ly + 38, "anchor", 11, MUTED, "middle")
        s.text(x + lw / 2, ly + 56, str(a), 15, INK, "middle", True)
    fx, fw = fb[0] - 50, 100
    s.rect(fx, ly, fw, lh, BROWN_T, BROWN, 6)
    s.add(f'<path d="M{fx} {ly + 20}V{ly + 6}a6 6 0 0 1 6 -6H{fx + fw - 6}a6 6 0 0 1 6 6V{ly + 20}z" '
          f'fill="{BLUE_T}" stroke="{BLUE}" stroke-width="1.5"/>')
    s.text(fb[0], ly + 15, "blind", 11, INK, "middle")
    s.text(fb[0], ly + 38, "stateless key", 11, MUTED, "middle")
    s.text(fb[0], ly + 56, "2", 15, INK, "middle", True)
    # braces
    bl, br = lx0, lx0 + 8 * lw + 7 * gap
    s.path(f"M{bl} {ly + lh + 8}v8H{br}v-8", MUTED, 1.2)
    s.text((bl + br) / 2, ly + lh + 36, "8 candidate leaves: the 8 anchors the chain code picks for index 7, out of 64", 13, INK, "middle")
    s.path(f"M{fx} {ly + lh + 8}v8H{fx + fw}v-8", MUTED, 1.2)
    s.text(fb[0], ly + lh + 36, "fallback leaf", 13, INK, "middle")
    # exploded script
    s.line(24, 440, W - 24, 440, GRID, 1)
    s.text(24, 468, "Inside one candidate leaf: a 69-byte script", 14, INK, bold=True)
    chips = [
        ("<blind>", "16 B, per address", 118, BLUE_T, BLUE),
        ("OP_DROP", "", 86, PANEL, LINE),
        ("flag", "1 B", 52, PANEL, LINE),
        ("public seed", "16 B", 110, PANEL, LINE),
        ("zeros", "16 B, unused slot", 126, PANEL, LINE),
        ("anchor root", "16 B", 110, TEAL_T, TEAL),
        ("OP_CHECKSIG", "", 122, PANEL, LINE),
    ]
    x, y = 24, 486
    spans = {}
    for i, (label, subl, w, fill, stroke) in enumerate(chips):
        s.rect(x, y, w, 34, fill, stroke, 5)
        s.text(x + w / 2, y + 22, label, 13, INK, "middle", mono=True)
        if subl:
            s.text(x + w / 2, y + 52, subl, 11, MUTED, "middle")
        spans[i] = (x, x + w)
        x += w + (0 if i in (2, 3, 4) else 10)
    s.path(f"M{spans[2][0]} {y + 62}v8H{spans[5][1]}v-8", MUTED, 1.2)
    s.text((spans[2][0] + spans[5][1]) / 2, y + 88, "one 49-byte push: the SHRINCS key for this leaf", 12, MUTED, "middle")
    s.save("address-tree.svg")


# ---------------------------------------------------------------- D6 two addresses
def pool():
    s = Svg(480, "Two addresses share three candidate anchors and each claims a different one")
    s.text(24, 30, "Two addresses, one pool of 64 anchors", 16, bold=True)
    a7 = [12, 48, 32, 37, 51, 43, 28, 18]
    a14 = [32, 18, 12, 49, 16, 15, 62, 36]
    cell, gap, gx, gy = 38, 4, 254, 60
    for n in range(64):
        x, y = gx + (n % 8) * (cell + gap), gy + (n // 8) * (cell + gap)
        in7, in14 = n in a7, n in a14
        fg, bold = MUTED, False
        if n == 12:
            s.rect(x, y, cell, cell, TEAL, TEAL, 5)
            fg, bold = "white", True
        elif n == 32:
            s.rect(x, y, cell, cell, PURPLE, PURPLE, 5)
            fg, bold = "white", True
        elif in7 and in14:
            s.rect(x, y, cell, cell, TEAL_T, INK, 5)
            s.add(f'<path d="M{x + cell} {y + 5}V{y + cell - 5}a5 5 0 0 1 -5 5H{x + 5}z" fill="{PURPLE_T}"/>')
            s.rect(x, y, cell, cell, "none", INK, 5)
            fg, bold = INK, True
        elif in7:
            s.rect(x, y, cell, cell, TEAL_T, TEAL, 5)
            fg, bold = INK, True
        elif in14:
            s.rect(x, y, cell, cell, PURPLE_T, PURPLE, 5)
            fg, bold = INK, True
        else:
            s.rect(x, y, cell, cell, PANEL, GRID, 5, 1)
        s.text(x + cell / 2, y + cell / 2 + 5, str(n), 13, fg, "middle", bold)

    def side(x, colour, tint, name, picks, order, lines):
        s.rect(x, 60, 206, 332, "white", colour, 8)
        s.rect(x, 60, 206, 36, tint, colour, 8)
        s.text(x + 14, 84, name, 15, INK, bold=True)
        s.text(x + 14, 122, "Candidates", 12, MUTED)
        s.text(x + 14, 144, "  ".join(map(str, picks[:4])), 14, INK, mono=True)
        s.text(x + 14, 166, "  ".join(map(str, picks[4:])), 14, INK, mono=True)
        s.line(x + 14, 184, x + 192, 184, GRID, 1)
        s.text(x + 14, 210, order, 13, INK, bold=True)
        for i, l in enumerate(lines):
            s.text(x + 14, 234 + i * 22, l, 13, INK)

    side(24, TEAL, TEAL_T, "Address 7", a7, "Spends first",
         ["All 8 candidates are free.", "The signer picks one", "at random: anchor 12.", "", "12 now belongs to", "address 7 for good."])
    side(610, PURPLE, PURPLE_T, "Address 14", a14, "Spends second",
         ["12 is taken.", "7 candidates are free.", "The signer picks one", "at random: anchor 32.", "", "18 stays free."])
    # legend
    ly = 422
    lx = 110
    s.rect(lx, ly - 12, 16, 16, TEAL_T, TEAL, 3)
    s.text(lx + 24, ly + 1, "candidate of 7", 13, MUTED)
    s.rect(lx + 150, ly - 12, 16, 16, PURPLE_T, PURPLE, 3)
    s.text(lx + 174, ly + 1, "candidate of 14", 13, MUTED)
    bx = lx + 310
    s.rect(bx, ly - 12, 16, 16, TEAL_T, INK, 3)
    s.add(f'<path d="M{bx + 16} {ly - 9}V{ly + 1}a3 3 0 0 1 -3 3H{bx + 3}z" fill="{PURPLE_T}"/>')
    s.rect(bx, ly - 12, 16, 16, "none", INK, 3)
    s.text(bx + 24, ly + 1, "candidate of both", 13, MUTED)
    cxx = lx + 480
    s.rect(cxx, ly - 12, 16, 16, TEAL, TEAL, 3)
    s.rect(cxx + 20, ly - 12, 16, 16, PURPLE, PURPLE, 3)
    s.text(cxx + 44, ly + 1, "claimed", 13, MUTED)
    s.text(W / 2, 460, "On chain, address 7 shows anchor 12 and address 14 shows anchor 32. They have nothing in common.", 13, INK, "middle")
    s.save("two-addresses.svg")


# ---------------------------------------------------------------- D7 witness cost
def cost():
    s = Svg(420, "Witness bytes per input for a plain SHRINCS key, an HD-SHRINCS fast spend and a fallback")
    s.text(24, 30, "Witness bytes per input", 16, bold=True)
    bx, bw = 250, 500

    def axis(y0, y1, top, ticks):
        for t in ticks:
            x = bx + bw * t / top
            s.line(x, y0, x, y1, GRID, 1)
            s.text(x, y1 + 16, f"{t:,}", 12, MUTED, "middle")

    axis(48, 170, 6000, (0, 2000, 4000, 6000))
    rows = [("Plain SHRINCS key (estimate)", 607, TEAL), ("HD-SHRINCS, fast spend", 753, TEAL),
            ("HD-SHRINCS, fallback", 5886, BROWN)]
    for i, (label, v, c) in enumerate(rows):
        y = 58 + i * 38
        s.text(bx - 12, y + 17, label, 14, INK, "end")
        w = bw * v / 6000
        s.add(f'<path d="M{bx} {y}h{w - 4:.1f}a4 4 0 0 1 4 4v16a4 4 0 0 1 -4 4h-{w - 4:.1f}z" fill="{c}"/>')
        s.text(bx + w + 8, y + 17, f"{v:,}", 14, INK, bold=True)
    s.rect(bx, 198, 12, 12, TEAL, None, 2)
    s.text(bx + 18, 209, "stateful signature", 13, MUTED)
    s.rect(bx + 170, 198, 12, 12, BROWN, None, 2)
    s.text(bx + 188, 209, "stateless signature", 13, MUTED)

    s.line(24, 232, W - 24, 232, GRID, 1)
    s.text(24, 262, "Where the 146 extra bytes of a fast spend go", 16, bold=True)
    axis(280, 356, 800, (0, 200, 400, 600, 800))
    sc = bw / 800
    y = 290
    s.text(bx - 12, y + 17, "Plain SHRINCS key", 14, INK, "end")
    w = 607 * sc
    s.add(f'<path d="M{bx} {y}h{w - 4:.1f}a4 4 0 0 1 4 4v16a4 4 0 0 1 -4 4h-{w - 4:.1f}z" fill="{TEAL}"/>')
    s.text(bx + w + 8, y + 17, "607", 14, INK, bold=True)
    y = 324
    s.text(bx - 12, y + 17, "HD-SHRINCS, fast spend", 14, INK, "end")
    s.rect(bx, y, round(w - 1, 1), 24, TEAL, None, 0)
    x2 = bx + w + 1
    w2 = 128 * sc - 2
    s.rect(round(x2, 1), y, round(w2, 1), 24, PURPLE, None, 0)
    x3 = x2 + w2 + 2
    w3 = 18 * sc
    s.add(f'<path d="M{x3:.1f} {y}h{w3 - 4:.1f}a4 4 0 0 1 4 4v16a4 4 0 0 1 -4 4h-{w3 - 4:.1f}z" fill="{BLUE}"/>')
    s.text(x3 + w3 + 8, y + 17, "753", 14, INK, bold=True)
    ly = 398
    s.rect(24, ly - 11, 12, 12, TEAL, None, 2)
    s.text(42, ly, "same as a plain key, 607 B", 13, MUTED)
    s.rect(270, ly - 11, 12, 12, PURPLE, None, 2)
    s.text(288, ly, "4 more Merkle path hashes, 128 B", 13, MUTED)
    s.rect(560, ly - 11, 12, 12, BLUE, None, 2)
    s.text(578, ly, "blind in the script, 18 B", 13, MUTED)
    s.save("witness-bytes.svg")


for f in (chains, tree, key, viewkey, address, pool, cost):
    f()
print("ok", sorted(os.listdir(OUT)))
