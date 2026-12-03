"""Original botanical artwork, drawn as SVG so the project needs no image files."""
import base64
import math
import random


def _data_uri(svg: str) -> str:
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")


def _leaf(x, y, angle, length, width, light, dark, ident):
    """One leaf with a midrib and side veins, grown from (x, y) at the given angle."""
    half = width / 2
    outline = (f"M0 0 C {length * .12} {-half * 1.15}, {length * .62} {-half * 1.1}, {length} 0 "
               f"C {length * .66} {half * .95}, {length * .16} {half * 1.2}, 0 0 Z")
    veins = []
    for step in range(1, 7):
        start = length * step / 8
        reach = half * .72 * math.sin(math.pi * (step + .6) / 8.4)
        for side in (-1, 1):
            veins.append(f"M{start:.0f} 0 Q {start + length * .09:.0f} {side * reach * .55:.0f} "
                         f"{start + length * .17:.0f} {side * reach:.0f}")
    return (
        f'<g transform="translate({x} {y}) rotate({angle})">'
        f'<linearGradient id="{ident}" x1="0" y1="-1" x2="0.35" y2="1">'
        f'<stop offset="0" stop-color="{light}"/><stop offset="1" stop-color="{dark}"/></linearGradient>'
        f'<path d="{outline}" fill="url(#{ident})"/>'
        f'<path d="M0 0 C {length * .35} {-half * .08}, {length * .7} {half * .05}, {length * .97} 0" '
        f'stroke="#d5ec9f" stroke-width="3" fill="none" stroke-linecap="round"/>'
        f'<path d="{" ".join(veins)}" stroke="#cfe89a" stroke-opacity=".45" stroke-width="1.4" fill="none"/>'
        "</g>")


def plant() -> str:
    stems = ('<path d="M235 560 C 232 440, 225 330, 200 215" stroke="#79a83e" stroke-width="11"/>'
             '<path d="M240 560 C 236 470, 190 400, 150 365" stroke="#6b9a38" stroke-width="9"/>'
             '<path d="M246 560 C 252 470, 262 400, 282 335" stroke="#8ab548" stroke-width="9"/>')
    leaves = (_leaf(202, 225, -112, 215, 150, "#9cc456", "#2f5f22", "a")
              + _leaf(155, 370, 128, 215, 170, "#86b04a", "#1f4a1c", "b")
              + _leaf(280, 338, 8, 185, 138, "#b7d878", "#3d6e27", "c"))
    return _data_uri('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 480 560" fill="none">'
                     f"{stems}{leaves}</svg>")


def canopy(width: int = 900, height: int = 640, seed: int = 7) -> str:
    """A dense field of overlapping leaves, used behind cards."""
    rng = random.Random(seed)
    greens = [("#6f9c3c", "#183d19"), ("#8cb64a", "#27551f"), ("#4f7f35", "#0f2c14"),
              ("#a9c865", "#3a6425")]
    leaves = []
    for index in range(90):
        light, dark = greens[index % len(greens)]
        leaves.append(_leaf(rng.randint(-80, width), rng.randint(-40, height + 80),
                            rng.randint(-170, 10), rng.randint(140, 290), rng.randint(60, 130),
                            light, dark, f"k{index}"))
    return _data_uri(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
                     f'preserveAspectRatio="xMidYMid slice"><rect width="100%" height="100%" '
                     f'fill="#10291a"/>{"".join(leaves)}</svg>')


def _tree(x, y, size, crown, shade, trunk="#6b4a32"):
    """A rounded, storybook tree standing on (x, y)."""
    return (f'<g transform="translate({x} {y}) scale({size})">'
            f'<path d="M-4 0 L-2.5 -34 L2.5 -34 L4 0 Z" fill="{trunk}"/>'
            f'<ellipse cx="0" cy="-56" rx="23" ry="30" fill="{crown}"/>'
            f'<path d="M0 -86 C 20 -78 26 -50 18 -38 C 12 -28 2 -26 0 -26 Z" fill="{shade}"/>'
            f'<path d="M0 -26 V -62 M0 -42 L 9 -52 M0 -50 L -8 -59" stroke="{trunk}" stroke-width="1.6" fill="none"/>'
            "</g>")


def _stump(x, y, size):
    return (f'<g transform="translate({x} {y}) scale({size})">'
            '<path d="M-15 0 L-11 -17 H11 L15 0 Z" fill="#8a6242"/>'
            '<ellipse cx="0" cy="-17" rx="11" ry="4.5" fill="#dcbd8e"/>'
            '<ellipse cx="0" cy="-17" rx="5" ry="2" fill="none" stroke="#a97f55"/></g>')


def landscape(width: int = 1200, height: int = 520, seed: int = 11) -> str:
    """Evening hills with a village-edge forest: standing trees and a clearing of stumps."""
    rng = random.Random(seed)
    parts = ['<defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">'
             '<stop offset="0" stop-color="#24432f"/><stop offset=".55" stop-color="#55744a"/>'
             '<stop offset="1" stop-color="#d9bd7c"/></linearGradient>'
             '<radialGradient id="sun"><stop offset="0" stop-color="#ffe6a8"/>'
             '<stop offset=".45" stop-color="#f2c46a" stop-opacity=".75"/>'
             '<stop offset="1" stop-color="#f2c46a" stop-opacity="0"/></radialGradient></defs>',
             f'<rect width="{width}" height="{height}" fill="url(#sky)"/>',
             '<circle cx="860" cy="300" r="170" fill="url(#sun)"/><circle cx="860" cy="300" r="46" fill="#ffe3a1"/>',
             '<path d="M0 330 C 170 250 330 340 520 300 C 700 262 880 360 1200 270 V520 H0 Z" fill="#6f8a55"/>']
    for x in range(10, width, 34):
        parts.append(_tree(x + rng.randint(-9, 9), 322 + rng.randint(-12, 26), rng.uniform(.35, .55),
                           "#5d7a47", "#4c683b", "#4a5a38"))
    parts.append('<path d="M0 390 C 220 330 400 430 640 385 C 870 345 1040 420 1200 372 V520 H0 Z" fill="#456238"/>')
    for x in list(range(0, 470, 46)) + list(range(930, width + 40, 48)):
        parts.append(_tree(x + rng.randint(-12, 12), 420 + rng.randint(-14, 30), rng.uniform(.75, 1.25),
                           rng.choice(["#4f7a43", "#628c4b", "#3f6838"]), "#2f5230"))
    parts.append('<path d="M0 458 C 260 420 520 490 760 452 C 940 424 1080 470 1200 450 V520 H0 Z" fill="#2c4327"/>')
    for x in (520, 590, 650, 735, 800, 870):
        parts.append(_stump(x, 421 + rng.randint(-8, 12), rng.uniform(1.0, 1.35)))
    for x, y, s in ((40, 515, 1.7), (170, 530, 1.35), (1150, 520, 1.75), (1035, 535, 1.3), (330, 528, 1.0)):
        parts.append(_tree(x, y, s, "#35592f", "#254322", "#51372a"))
    for _ in range(26):
        parts.append(f'<circle cx="{rng.randint(0, width)}" cy="{rng.randint(230, 470)}" '
                     f'r="{rng.uniform(1, 2.4):.1f}" fill="#ffe9a8" opacity="{rng.uniform(.35, .85):.2f}"/>')
    return _data_uri(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
                     f'preserveAspectRatio="xMidYMax slice">{"".join(parts)}</svg>')


def tree_icon(standing: bool) -> str:
    body = _tree(30, 90, 1.0, "#6c9a4f", "#4c7a3c") if standing else _stump(30, 90, 1.35)
    return _data_uri(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 60 94">{body}</svg>')
