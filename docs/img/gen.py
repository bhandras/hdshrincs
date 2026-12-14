"""Generate the explainer's SVG diagrams. Usage: python3 gen.py <outdir>"""
import os
import sys

W = 600
INK, MUTED, GRID, LINE, PANEL = "#24354c", "#5b6b80", "#dbe2ea", "#9aa8ba", "#f4f6f9"
TEAL, BROWN, PURPLE, BLUE, RED = "#00745f", "#994414", "#7441ae", "#205dc2", "#dc3c3d"
TEAL_T, BROWN_T, BLUE_T = "#dff3ee", "#f6e6dc", "#dfecfb"
SANS = "-apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class Svg:
    def __init__(self, h, title):
        self.h, self.title, self.el = h, title, []

    def add(self, s):
        self.el.append(s)

    def rect(self, x, y, w, h, fill=PANEL, stroke=None, rx=4, sw=1.5):
        a = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}"'
        if stroke:
            a += f' stroke="{stroke}" stroke-width="{sw}"'
        self.add(a + "/>")

    def text(self, x, y, s, size=14, fill=INK, anchor="start", bold=False):
        a = f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}"'
        if anchor != "start":
            a += f' text-anchor="{anchor}"'
        if bold:
            a += ' font-weight="bold"'
        self.add(a + f">{esc(s)}</text>")

    def line(self, x1, y1, x2, y2, stroke=LINE, sw=1.5, arrow=False):
        a = f'<path d="M{x1} {y1}L{x2} {y2}" stroke="{stroke}" stroke-width="{sw}" fill="none"'
        if arrow:
            a += ' marker-end="url(#arr)"'
        self.add(a + "/>")

    def path(self, d, stroke=LINE, sw=1.5, fill="none", arrow=False):
        a = f'<path d="{d}" stroke="{stroke}" stroke-width="{sw}" fill="{fill}"'
        if arrow:
            a += ' marker-end="url(#arr)"'
        self.add(a + "/>")

    def circle(self, x, y, r, fill="white", stroke=None, sw=1.5):
        a = f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}"'
        if stroke:
            a += f' stroke="{stroke}" stroke-width="{sw}"'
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


# The two candidate lists come from the public README example, account zero.
A7 = (12, 48, 32, 37, 51, 43, 28, 18)
A14 = (32, 18, 12, 49, 16, 15, 62, 36)


def pool():
    """Follow the same three shared choices through two assignments."""
    s = Svg(434, "Two addresses share three candidates and reserve different anchors")
    shared = set(A7) & set(A14)
    s.text(24, 40, "1. Both addresses receive coins", 25, bold=True)
    for y, label, picks in ((64, "Address 7", A7), (123, "Address 14", A14)):
        s.text(24, y + 31, label, 21, bold=True)
        for j, a in enumerate(picks):
            x = 150 + 54 * j
            overlap = a in shared
            s.rect(x, y, 46, 46, BLUE_T if overlap else PANEL,
                   BLUE if overlap else GRID, 9, 2)
            s.text(x + 23, y + 31, a, 22, INK, "middle", overlap)
    s.text(24, 203, "Three choices overlap", 20, MUTED)
    s.text(574, 203, "12, 18 and 32", 21, BLUE, "end", True)
    for y, step, addr, anchor, color, count in (
        (231, 2, 7, 12, TEAL, "8 free candidates"),
        (329, 3, 14, 32, PURPLE, "7 free candidates"),
    ):
        s.line(24, y, 576, y, GRID, 2)
        s.text(24, y + 40, f"{step}. Address {addr} spends", 23, bold=True)
        s.text(58, y + 73, count, 20, MUTED)
        s.line(308, y + 50, 378, y + 50, MUTED, 2, arrow=True)
        s.rect(398, y + 19, 178, 62, color, rx=10)
        s.text(487, y + 58, f"Anchor {anchor}", 23, "white", "middle", True)
    s.save("two-addresses.svg")


def key():
    """Show the two roots in the order used by a SHRINCS public key."""
    s = Svg(300, "The 48-byte public key and its two signing paths")
    s.text(24, 38, "One public key, three 16-byte fields", 25, bold=True)
    for i, (label, fill, stroke) in enumerate((
        ("Public seed", PANEL, LINE),
        ("Stateless root", BROWN_T, BROWN),
        ("Stateful root", TEAL_T, TEAL),
    )):
        x = 24 + i * 184
        s.rect(x, 65, 184, 60, fill, stroke, 0)
        s.text(x + 92, 102, label, 21, INK, "middle", True)
    for x, root, color, title, size in (
        (154, 300, BROWN, "Stateless signature", "5,777 B"),
        (446, 484, TEAL, "First stateful signature", "548 B"),
    ):
        s.path(f"M{root} 125V149H{x}V180", color, 2, arrow=True)
        s.text(x, 215, title, 21, INK, "middle")
        s.text(x, 265, size, 36, color, "middle", True)
    s.save("shrincs-key.svg")


def chains():
    """Show a single chain before and after the same key signs again."""
    s = Svg(336, "Two signatures reveal different positions on one of the 32 chains")
    xs = [38 + 35 * i for i in range(16)]
    for y, digit, color, title in (
        (114, 9, TEAL, "First signature reveals position 9"),
        (248, 4, RED, "A second signature reveals position 4"),
    ):
        s.text(24, y - 69, title, 25, bold=True)
        s.line(xs[0], y, xs[-1], y, GRID, 4)
        s.line(xs[digit], y, xs[-1], y, color, 4)
        for i, x in enumerate(xs):
            revealed = i in (digit, 9)
            edge = TEAL if i == 9 else color if i >= digit else LINE
            s.circle(x, y, 14 if revealed else 9, edge if revealed else "white", edge, 2)
            if i in (0, 4, 9, 15):
                s.text(x, y - 26, i, 20, INK, "middle", True)
    s.text(300, 309, "Anyone can hash forward from 4 to 15.", 22, INK, "middle")
    s.save("hash-chains.svg")


def tree():
    """An unbalanced tree makes the first signature the smallest."""
    s = Svg(354, "One anchor with four one-time keys at depths one, two, three and three")
    s.text(24, 39, "Inside one anchor", 25, bold=True)
    for col in range(3):
        x, y = 93 + 138 * col, 93 + 66 * col
        s.line(x, y, x + 138, y + 66, LINE, 3)
        s.line(x, y, x, 262, TEAL if col == 0 else LINE, 3)
        s.circle(x, y, 10, INK if col == 0 else "white", INK, 3)
    s.text(117, 90, "16-byte root", 21, INK)
    for i, n in enumerate((548, 564, 580, 580)):
        x = 93 + 138 * i
        s.rect(x - 58, 257, 116, 46, TEAL if i == 0 else PANEL, TEAL if i == 0 else LINE, 8)
        s.text(x, 288, f"Key {i + 1}", 22, "white" if i == 0 else INK, "middle", True)
        s.text(x, 335, f"{n} B", 21, INK, "middle")
    s.save("merkle-tree.svg")


def viewkey():
    """Account for each byte in the watch-only export."""
    s = Svg(364, "The signer sends a 1,125-byte view key and keeps its secrets and counters")
    s.text(24, 43, "Signer", 25, bold=True)
    s.line(136, 35, 296, 35, MUTED, 2.5, arrow=True)
    s.text(576, 43, "Watch-only wallet", 25, INK, "end", True)
    s.rect(24, 76, 552, 260, "white", GRID, 12, 2)
    for i, (label, value, color) in enumerate((
        ("64 anchor roots", "1,024 B", TEAL),
        ("4 fallback roots", "64 B", BROWN),
        ("Chain code", "32 B", INK),
        ("Pool parameters", "5 B", INK),
    )):
        y = 115 + i * 43
        s.text(48, y, label, 22, color)
        s.text(552, y, value, 22, color, "end", True)
    s.line(48, 269, 552, 269, GRID, 2)
    s.text(48, 312, "View key", 25, bold=True)
    s.text(552, 312, "1,125 B", 25, INK, "end", True)
    s.save("view-key.svg")


def address():
    """Highlight the branch for anchor 12 and its four sibling hashes."""
    s = Svg(451, "Spending from address 7 with anchor 12 needs four sibling hashes")
    s.text(24, 40, "Address 7", 25, bold=True)
    s.text(576, 40, "Output root", 21, MUTED, "end")
    leaves = [(45 + 58 * i, 282) for i in range(8)]
    layers = [leaves]
    for y in (222, 162, 102):
        prev = layers[-1]
        layers.append([((a[0] + b[0]) // 2, y) for a, b in zip(prev[::2], prev[1::2])])
    layers[-1].append((530, 102))
    layers.append([(389, 50)])

    # The first node on each level is computed from the opened script.
    # Its sibling is supplied by the witness, including the fallback leaf hash.
    for layer, parents in zip(layers, layers[1:]):
        for i, (x, y) in enumerate(layer):
            px, py = parents[i // 2]
            s.line(x, y, px, py, TEAL if i == 0 else LINE, 5 if i == 0 else 2)
    s.line(530, 102, 530, 313, BROWN, 2)
    for x, _ in leaves:
        s.line(x, 282, x, 313, TEAL if x == 45 else LINE, 2)
    for level, layer in enumerate(layers):
        for i, (x, y) in enumerate(layer):
            if i == 1:
                s.circle(x, y, 18, BLUE)
                s.text(x, y + 7, level + 1, 20, "white", "middle", True)
            elif i == 0:
                s.circle(x, y, 10, INK if level == 4 else TEAL)
            else:
                s.circle(x, y, 7, "white", LINE, 2)
    for (x, _), a in zip(leaves, A7):
        s.rect(x - 24, 313, 48, 42, TEAL if a == 12 else TEAL_T, TEAL, 6)
        s.text(x, 341, a, 21, "white" if a == 12 else INK, "middle", True)
    s.rect(483, 313, 94, 42, BROWN_T, BROWN, 6)
    s.text(530, 341, "Key 2", 21, INK, "middle", True)
    s.text(248, 387, "Eight anchor scripts", 21, TEAL, "middle", True)
    s.text(530, 387, "Fallback", 20, BROWN, "middle", True)
    s.text(300, 430, "1–4   Sibling hashes in the witness", 22, BLUE, "middle", True)
    s.save("address-tree.svg")


def cost():
    """Use a common scale for all three witnesses, then itemize the difference."""
    s = Svg(413, "First-spend witness sizes and the 146 extra bytes on the fast path")
    s.text(24, 39, "Witness size on the first spend", 25, bold=True)
    for i, (label, size, color) in enumerate((
        ("Independent key (estimate)", 607, MUTED),
        ("HD-SHRINCS fast path", 753, TEAL),
        ("HD-SHRINCS fallback", 5886, BROWN),
    )):
        y = 88 + 74 * i
        s.text(24, y, label, 22)
        s.text(576, y, f"{size:,} B", 22, color, "end", True)
        s.rect(24, y + 12, 552, 18, PANEL, rx=4)
        s.rect(24, y + 12, round(552 * size / 5886, 2), 18, color, rx=4)
    s.line(24, 294, 576, 294, GRID, 2)
    for x, label, value, color in (
        (114, "Four hashes", "128 B", BLUE),
        (306, "Blind in script", "18 B", PURPLE),
        (505, "Extra bytes", "146 B", TEAL),
    ):
        s.text(x, 342, value, 26, color, "middle", True)
        s.text(x, 381, label, 20, INK, "middle")
    for x, symbol in ((211, "+"), (405, "=")):
        s.text(x, 342, symbol, 24, MUTED, "middle")
    s.save("witness-bytes.svg")


if __name__ == "__main__":
    OUT = sys.argv[1]
    os.makedirs(OUT, exist_ok=True)
    for draw in (pool, key, chains, tree, viewkey, address, cost):
        draw()
