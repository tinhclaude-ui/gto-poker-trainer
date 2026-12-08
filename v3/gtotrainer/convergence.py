"""Convergence experiment: exploitability vs iterations for CFR and CFR+.

`python -m gtotrainer convergence --svg docs/convergence.svg` reproduces the
plot in docs/ALGORITHM.md. Exploitability is the worst sub-game's
best-response gain, in milli-big-blinds per hand, on a log-log scale.
"""
from __future__ import annotations

import math

import numpy as np

from .equity import load_tables
from .solver import SubgameSolver, TableConfig


def run(players=8, stack=10.0, ante=0.0, iterations=3000, points=30):
    E, W = load_tables()
    cfg = TableConfig(players, stack, ante)
    checkpoints = sorted(set(np.unique(np.logspace(0, math.log10(iterations), points).astype(int)).tolist()))
    curves = {}
    for variant in ("cfr", "cfr+"):
        worst = {}
        for p in range(players - 1):
            sol = SubgameSolver(cfg, p, E, W).solve(iterations, variant, checkpoints)
            for t, e in sol.trace:
                worst[t] = max(worst.get(t, 0.0), e)
        curves[variant] = sorted(worst.items())
    return curves


def to_svg(curves, title="Exploitability vs iterations (8-handed, 10 bb)") -> str:
    Wd, H, ml, mr, mt, mb = 720, 420, 70, 20, 40, 50
    pts = [(t, max(e * 1000, 1e-4)) for c in curves.values() for t, e in c]
    x0, x1 = 1, max(t for t, _ in pts)
    y0 = 10 ** math.floor(math.log10(min(e for _, e in pts)))
    y1 = 10 ** math.ceil(math.log10(max(e for _, e in pts)))
    X = lambda t: ml + (Wd - ml - mr) * math.log10(t / x0) / math.log10(x1 / x0)
    Y = lambda e: mt + (H - mt - mb) * (1 - math.log10(max(e, y0) / y0) / math.log10(y1 / y0))
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {Wd} {H}" font-family="Helvetica,Arial,sans-serif" font-size="13">',
           f'<rect width="{Wd}" height="{H}" fill="#ffffff"/>',
           f'<text x="{ml}" y="24" font-size="16" font-weight="bold" fill="#14201a">{title}</text>']
    k = int(math.log10(y0))
    while 10 ** k <= y1 * 1.001:
        y = Y(10 ** k)
        out.append(f'<line x1="{ml}" x2="{Wd-mr}" y1="{y:.1f}" y2="{y:.1f}" stroke="#e2e6e3"/>')
        out.append(f'<text x="{ml-8}" y="{y+4:.1f}" text-anchor="end" fill="#5a6b61">{10.0**k:g}</text>')
        k += 1
    for t in [1, 10, 100, 1000, 10000]:
        if t <= x1:
            x = X(t)
            out.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{mt}" y2="{H-mb}" stroke="#e2e6e3"/>')
            out.append(f'<text x="{x:.1f}" y="{H-mb+18}" text-anchor="middle" fill="#5a6b61">{t}</text>')
    out.append(f'<text x="{(Wd+ml)/2}" y="{H-10}" text-anchor="middle" fill="#14201a">iterations (log scale)</text>')
    out.append(f'<text x="18" y="{(H)/2}" text-anchor="middle" fill="#14201a" transform="rotate(-90 18 {H/2})">exploitability, mbb/hand (log scale)</text>')
    colours = {"cfr": "#7a8a80", "cfr+": "#d7263d"}
    labels = {"cfr": "vanilla CFR", "cfr+": "CFR+"}
    for v, c in curves.items():
        d = " ".join(f'{"M" if i == 0 else "L"}{X(t):.1f},{Y(e*1000):.1f}' for i, (t, e) in enumerate(c))
        out.append(f'<path d="{d}" fill="none" stroke="{colours[v]}" stroke-width="3"/>')
        t, e = c[-1]
        out.append(f'<text x="{X(t)-6:.1f}" y="{Y(e*1000)-10:.1f}" text-anchor="end" fill="{colours[v]}" font-weight="bold">{labels[v]}: {e*1000:.3g}</text>')
    out.append("</svg>")
    return "\n".join(out)
