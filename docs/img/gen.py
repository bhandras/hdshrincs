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


def plain_shrincs():
    """Trace both signing choices back to a single public key."""
    s = Svg(481, "Ordinary SHRINCS verifies either signature with the same public key")
    s.text(300, 40, "One SHRINCS key pair", 26, INK, "middle", True)
    s.text(300, 80, "Can the signer safely use a one-time key?", 22, INK, "middle")
    for x, color, tint, answer, mode, size in (
        (156, TEAL, TEAL_T, "Yes", "Stateful", "From 548 B"),
        (444, BROWN, BROWN_T, "No", "Stateless", "5,777 B"),
    ):
        s.path(f"M300 96V112H{x}V136", MUTED, 2, arrow=True)
        s.rect(x - 132, 143, 264, 133, tint, color, 12, 2)
        s.text(x, 178, answer, 21, color, "middle", True)
        s.text(x, 218, mode, 26, INK, "middle", True)
        s.text(x, 254, size, 22, INK, "middle")
        s.path(f"M{x} 276V301H300", color, 2.5)
    s.line(300, 301, 300, 329, MUTED, 2, arrow=True)
    s.text(300, 362, "Both verify with the same 48-byte public key", 22, INK, "middle", True)
    key_fields(s, 385, "Stateless root", "Stateful root")
    s.text(300, 466, "16 bytes per field", 20, MUTED, "middle")
    s.save("plain-shrincs.svg")


def key_fields(s, y, stateless, stateful, seed="Public seed", size=21):
    """Draw the three fields in wire order, shading only active roots."""
    for i, (label, fill, stroke) in enumerate((
        (seed, PANEL, LINE),
        (stateless, BROWN_T, BROWN),
        (stateful, TEAL_T, TEAL),
    )):
        if not label:
            label, fill, stroke = "16 zero bytes", "white", LINE
        x = 24 + i * 184
        s.rect(x, y, 184, 50, fill, stroke, 0)
        s.text(x + 92, y + 32, label, size, INK, "middle", True)


def key():
    """Compare the public key in each script with the draft key format."""
    s = Svg(365, "Ordinary SHRINCS and the two key formats in address 7")
    # Each key in the pool has its own public seed, so name its owner.
    for y, title, seed, sl, sf in (
        (36, "Ordinary SHRINCS key", "Public seed", "Stateless root", "Stateful root"),
        (150, "Address 7 · anchor 12", "Anchor 12 seed", None, "Stateful root"),
        (264, "Address 7 · fallback key 2", "Key 2 seed", "Stateless root", None),
    ):
        s.text(24, y, title, 23, bold=True)
        key_fields(s, y + 16, sl, sf, seed, 19)
    s.save("shrincs-key.svg")


def two_trees():
    """The selected script contains the anchor root, not an extra branch."""
    s = Svg(598, "The script for anchor 12 connects two distinct Merkle trees")
    s.text(24, 37, "Address 7", 25, bold=True)
    s.text(576, 37, "32-byte output root", 21, BLUE, "end", True)
    # Eight script leaves form a balanced subtree beside a single fallback.
    nodes = [(45 + 58 * i, 222) for i in range(8)]
    levels = [nodes]
    for y in (176, 134, 92):
        prev = levels[-1]
        levels.append([((a[0] + b[0]) // 2, y) for a, b in zip(prev[::2], prev[1::2])])
    levels[-1].append((530, 222))
    levels.append([(389, 54)])
    for layer, parents in zip(levels, levels[1:]):
        for i, (x, y) in enumerate(layer):
            px, py = parents[i // 2]
            s.line(x, y, px, py, TEAL if i == 0 else LINE, 4 if i == 0 else 2)
    for layer in levels[1:]:
        for i, (x, y) in enumerate(layer):
            if (x, y) == levels[-1][0]:
                s.circle(x, y, 8, BLUE)
            elif i == 0:
                s.circle(x, y, 8, TEAL)
            elif (x, y) != levels[-2][1]:
                s.circle(x, y, 8, "white", LINE, 2)
    for (x, y), number in zip(nodes, A7):
        s.rect(x - 24, y - 10, 48, 42, TEAL if number == 12 else TEAL_T, TEAL, 6)
        s.text(x, y + 18, number, 21, "white" if number == 12 else INK, "middle", True)
    s.rect(483, 212, 94, 42, BROWN_T, BROWN, 6)
    s.text(530, 240, "Key 2", 21, INK, "middle", True)
    s.text(278, 284, "Anchor scripts", 20, TEAL, "middle", True)
    s.text(530, 284, "Fallback", 20, BROWN, "middle", True)

    s.path("M45 254V314H96V388", TEAL, 2.5, arrow=True)
    s.text(113, 327, "The script for anchor 12 contains", 22, TEAL, bold=True)
    s.text(113, 356, "the 16-byte root of this tree.", 22, TEAL, bold=True)
    s.text(575, 413, "Anchor 12", 25, INK, "end", True)
    # The first one-time key is one level below the root. The last two
    # are siblings, as in the primer's depth-three tree.
    for i in range(3):
        x, y = 96 + 136 * i, 405 + 40 * i
        s.line(x, y, x + 136, y + 40, LINE, 2)
        s.line(x, y, x, 523, TEAL if i == 0 else LINE, 4 if i == 0 else 2)
        s.circle(x, y, 9, TEAL if i == 0 else "white", TEAL if i == 0 else LINE, 2)
    for i in range(4):
        x = 96 + 136 * i
        s.rect(x - 57, 518, 114, 42, TEAL if i == 0 else PANEL, TEAL if i == 0 else LINE, 6)
        s.text(x, 546, f"Key {i + 1}", 21, "white" if i == 0 else INK, "middle", True)
    s.text(300, 589, "Four one-time keys", 21, INK, "middle", True)
    s.save("two-trees.svg")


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
        s.line(x, y, x + 138, y + (60 if col == 2 else 66), LINE, 3)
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
    s = Svg(390, "The signer sends a 1,125-byte view key and keeps its secrets and counters")
    s.text(24, 43, "Signer", 25, bold=True)
    s.line(136, 35, 296, 35, MUTED, 2.5, arrow=True)
    s.text(576, 43, "Watch-only wallet", 25, INK, "end", True)
    s.rect(24, 76, 552, 286, "white", GRID, 12, 2)
    # The view key lists no public seeds: the wallet derives them from the chain code.
    y = 115
    for label, value, color, note in (
        ("64 anchor roots", "1,024 B", TEAL, None),
        ("4 fallback roots", "64 B", BROWN, None),
        ("Chain code", "32 B", INK, "Gives every key its own public seed"),
        ("Pool parameters", "5 B", INK, None),
    ):
        s.text(48, y, label, 22, color)
        s.text(552, y, value, 22, color, "end", True)
        if note:
            y += 26
            s.text(48, y, note, 18, MUTED)
        y += 43
    s.line(48, 295, 552, 295, GRID, 2)
    s.text(48, 338, "View key", 25, bold=True)
    s.text(552, 338, "1,125 B", 25, INK, "end", True)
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
    for draw in (plain_shrincs, pool, key, chains, tree, viewkey, address, two_trees, cost):
        draw()
