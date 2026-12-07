#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["matplotlib>=3.9"]
# ///
"""Draw the README's reflexion example: three components and how each edge is classified.

Usage: scripts/readme-diagram.py light|dark OUTPUT  (format from the extension)

The README embeds both: scripts/readme-diagram.py light reflexion-light.svg
                        scripts/readme-diagram.py dark reflexion-dark.svg
"""

import logging
import sys
from dataclasses import dataclass

import matplotlib

matplotlib.use('Agg')
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Polygon

# One data unit is drawn as this many pixels; sizes below are in data units
PX = 80
BOX_W = 1.7
BOX_H = 0.62
LINE = 0.27
LABEL_GAP = 0.15
PAD = 32 / PX
TIP_GAP = 5 / PX


@dataclass
class Kind:
    name: str
    meaning: str
    width: float
    dashes: tuple[float, float] | None


@dataclass
class Theme:
    background: str
    card_border: str
    box_fill: str
    box_border: str
    ink: str
    muted: str
    convergence: str
    divergence: str
    absence_line: str
    absence_text: str


THEMES = {
    'light': Theme(
        background='#ffffff',
        card_border='#d0d7de',
        box_fill='#f6f8fa',
        box_border='#1f2328',
        ink='#1f2328',
        muted='#59636e',
        convergence='#116329',
        divergence='#d1242f',
        absence_line='#8c959f',
        absence_text='#6e7781',
    ),
    'dark': Theme(
        background='#0d1117',
        card_border='#30363d',
        box_fill='#161b22',
        box_border='#9198a1',
        ink='#e6edf3',
        muted='#9198a1',
        convergence='#3fb950',
        divergence='#f85149',
        absence_line='#7d8590',
        absence_text='#9198a1',
    ),
}

CONVERGENCE = Kind('convergence', 'allowed, used', 2.0, None)
ABSENCE = Kind('absence', 'allowed, never used', 1.75, (6, 5))
DIVERGENCE = Kind('divergence', 'used, not allowed', 3.5, None)


@dataclass
class Component:
    name: str
    x: float
    y: float = 0.0


@dataclass
class Edge:
    start: tuple[float, float]
    end: tuple[float, float]
    kind: Kind
    color: str
    text_color: str
    rad: float
    label_x: float
    label_y: float
    label_above: bool
    mark: bool = False


def arc_control(e: Edge) -> tuple[float, float]:
    """The control point matplotlib's arc3 connection uses for the edge's curve."""
    (x1, y1), (x2, y2) = e.start, e.end
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    return mx + e.rad * (y2 - y1), my - e.rad * (x2 - x1)


def arc_midpoint(e: Edge) -> tuple[float, float]:
    """The point halfway along the edge's curve."""
    (x1, y1), (x2, y2) = e.start, e.end
    cx, cy = arc_control(e)
    return (x1 + 2 * cx + x2) / 4, (y1 + 2 * cy + y2) / 4


def draw_component(ax: plt.Axes, c: Component, t: Theme) -> None:
    ax.add_patch(
        FancyBboxPatch(
            (c.x - BOX_W / 2, c.y - BOX_H / 2),
            BOX_W,
            BOX_H,
            boxstyle=f'round,pad=0,rounding_size={8 / PX}',
            facecolor=t.box_fill,
            edgecolor=t.box_border,
            linewidth=1.5,
            zorder=3,
        )
    )
    ax.text(c.x, c.y, c.name, ha='center', va='center', fontsize=15, family='monospace', color=t.ink, zorder=4)


def head_size(k: Kind) -> tuple[float, float]:
    """Arrowhead length and width in data units, growing with the edge's line width."""
    return (9 + 2.4 * k.width) / PX, (6 + 2.4 * k.width) / PX


def draw_edge(ax: plt.Axes, e: Edge, t: Theme) -> None:
    k = e.kind
    # Dash lengths in matplotlib scale with the line width; convert from pixels
    style = (0, tuple(d / k.width for d in k.dashes)) if k.dashes else '-'
    # The shaft stops where the head begins; shrink is in points, and one data unit is PX * 0.72 points
    ax.add_patch(
        FancyArrowPatch(
            e.start,
            e.end,
            connectionstyle=f'arc3,rad={e.rad}',
            arrowstyle='-',
            color=e.color,
            linestyle=style,
            linewidth=k.width,
            capstyle='butt',
            shrinkA=TIP_GAP * PX * 0.72,
            shrinkB=(TIP_GAP + head_size(k)[0]) * PX * 0.72,
            zorder=1,
        )
    )
    # A solid head, drawn separately so a dashed edge never breaks it; thicker edges get bigger heads
    head_len, head_w = head_size(k)
    (ex, ey), (cx, cy) = e.end, arc_control(e)
    dx, dy = ex - cx, ey - cy
    norm = (dx * dx + dy * dy) ** 0.5
    ux, uy = dx / norm, dy / norm
    tip = (ex - ux * TIP_GAP, ey - uy * TIP_GAP)
    base = (tip[0] - ux * head_len, tip[1] - uy * head_len)
    half = head_w / 2
    ax.add_patch(
        Polygon(
            [tip, (base[0] - uy * half, base[1] + ux * half), (base[0] + uy * half, base[1] - ux * half)],
            closed=True,
            facecolor=e.color,
            edgecolor='none',
            zorder=1,
        )
    )
    if e.mark:
        # A cross on the edge, so divergence does not rely on colour alone
        x, y = arc_midpoint(e)
        ax.text(
            x,
            y,
            '×',
            ha='center',
            va='center',
            fontsize=18,
            fontweight='bold',
            color=e.color,
            zorder=2,
            path_effects=[pe.withStroke(linewidth=4, foreground=t.background)],
        )
    # Two plain lines beside the edge: the kind, then what it means
    va = 'bottom' if e.label_above else 'top'
    name_y, meaning_y = (e.label_y + LINE, e.label_y) if e.label_above else (e.label_y, e.label_y - LINE)
    ax.text(e.label_x, name_y, k.name, ha='center', va=va, fontsize=11.5, fontweight='semibold', color=e.text_color)
    ax.text(e.label_x, meaning_y, k.meaning, ha='center', va=va, fontsize=11, color=t.muted)


def main() -> None:
    if len(sys.argv) != 3 or sys.argv[1] not in THEMES:
        sys.exit(__doc__)
    t = THEMES[sys.argv[1]]
    out = sys.argv[2]

    logging.getLogger('matplotlib.font_manager').setLevel(logging.ERROR)
    plt.rcParams['font.family'] = 'sans-serif'
    plt.rcParams['font.sans-serif'] = ['Helvetica Neue', 'Helvetica', 'Arial', 'DejaVu Sans']
    plt.rcParams['font.monospace'] = ['Menlo', 'DejaVu Sans Mono']
    plt.rcParams['svg.fonttype'] = 'path'
    plt.rcParams['svg.hashsalt'] = 'turboflex'

    api = Component('api', 0.0)
    core = Component('core', 4.2)
    storage = Component('storage', 8.4)
    half_w, half_h = BOX_W / 2, BOX_H / 2

    # core and storage are joined both ways: allowed one above the centre line, forbidden one below
    offset = 0.12
    pair_rad = -0.16
    pair_bulge = abs(pair_rad) * (storage.x - core.x - BOX_W) / 2
    pair_x = (core.x + storage.x) / 2
    # Green labels share one baseline above the higher green line; the red one mirrors it below
    above_y = offset + pair_bulge + LABEL_GAP
    below_y = -above_y - 0.12

    absence_rad = -0.32
    absence_peak = half_h + abs(absence_rad) * storage.x / 2

    edges = [
        Edge(
            (api.x + half_w, 0.0), (core.x - half_w, 0.0), CONVERGENCE,
            t.convergence, t.convergence, 0.0, (api.x + core.x) / 2, above_y, label_above=True,
        ),
        Edge(
            (core.x + half_w, offset), (storage.x - half_w, offset), CONVERGENCE,
            t.convergence, t.convergence, pair_rad, pair_x, above_y, label_above=True,
        ),
        Edge(
            (storage.x - half_w, -offset), (core.x + half_w, -offset), DIVERGENCE,
            t.divergence, t.divergence, pair_rad, pair_x, below_y, label_above=False, mark=True,
        ),
        Edge(
            (api.x, half_h), (storage.x, half_h), ABSENCE,
            t.absence_line, t.absence_text, absence_rad, (api.x + storage.x) / 2, absence_peak + LABEL_GAP, label_above=True,
        ),
    ]

    # Content extents, then the same padding on every side
    left, right = api.x - half_w - PAD, storage.x + half_w + PAD
    top = absence_peak + LABEL_GAP + 2 * LINE + PAD
    bottom = below_y - 2 * LINE - PAD
    width, height = right - left, top - bottom

    fig = plt.figure(figsize=(width * PX / 100, height * PX / 100), dpi=100)
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(left, right)
    ax.set_ylim(bottom, top)
    ax.set_aspect('equal')
    ax.axis('off')

    # The card: rounded, bordered background, so the image reads as deliberate on any page colour
    inset = 1 / PX
    ax.add_patch(
        FancyBboxPatch(
            (left + inset, bottom + inset),
            width - 2 * inset,
            height - 2 * inset,
            boxstyle=f'round,pad=0,rounding_size={12 / PX}',
            facecolor=t.background,
            edgecolor=t.card_border,
            linewidth=1,
            zorder=0,
        )
    )
    for e in edges:
        draw_edge(ax, e, t)
    for c in (api, core, storage):
        draw_component(ax, c, t)

    # No timestamp in SVGs, so regenerating an unchanged diagram gives identical bytes
    metadata = {'Date': None} if out.endswith('.svg') else None
    fig.savefig(out, transparent=True, metadata=metadata)


if __name__ == '__main__':
    main()
