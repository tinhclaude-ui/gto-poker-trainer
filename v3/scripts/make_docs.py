"""Regenerate docs/RESULTS.md and the range tables in docs/STUDY_GUIDE.md.

Run from the repository root:  python scripts/make_docs.py
(simulations take a few minutes).
"""
import io
import re
import sys
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from gtotrainer.cli import main  # noqa: E402
from gtotrainer.notation import to_notation  # noqa: E402
from gtotrainer.solver import range_percent, solve  # noqa: E402


def run(*args) -> str:
    buf = io.StringIO()
    with redirect_stdout(buf):
        main(list(args))
    return buf.getvalue().rstrip("\n")


def block(text: str) -> str:
    return "```\n" + text + "\n```\n"


def results_md() -> str:
    out = ["# Results\n",
           "All numbers below were produced by `python scripts/make_docs.py` with the equity table shipped in",
           "`gtotrainer/data/`. Simulations use fixed seeds and are reproducible.\n",
           "## Equilibrium ranges, 8-handed, no ante\n",
           "Share of all 1,326 starting combos played when the action is folded to that seat (shove %)",
           "and when facing that seat's shove (call % for each player behind).",
           "Command: `python -m gtotrainer chart --stack <S>`.\n"]
    for st in (5, 10, 15, 20):
        out += [f"### {st} bb\n", block("\n".join(run("chart", "--stack", str(st)).splitlines()[2:]))]
    hu = solve(2, 10.0, 0.0).subgames[0]
    out += ["### Heads-up, 10 bb\n", block("\n".join(run("chart", "--players", "2").splitlines()[2:])),
            f"At 10 bb heads-up the SB shoves {range_percent(hu.shove):.1f}% and the BB calls "
            f"{range_percent(hu.call[1]):.1f}%, consistent with widely published heads-up push/fold charts.\n",
            "### Example chart: button shoving range at 10 bb\n",
            "`python -m gtotrainer chart --position BTN`\n",
            block("\n".join(run("chart", "--position", "BTN").splitlines()[2:]))]
    sim = run("simulate", "--hands", "40000")
    out += ["## Simulation: does GTO win?\n",
            "`python -m gtotrainer simulate --hands 40000` (8-handed, 10 bb, button rotates every hand)\n",
            block(sim)]
    rows = {m.group(1).strip(): float(m.group(2)) for m in re.finditer(r"^(.{48}) +(-?\d+\.\d+) +\d", sim.split("Experiment 2")[0], re.M)}
    get = lambda prefix: next(v for k, v in rows.items() if k.startswith(prefix))
    out += ["How to read this:\n",
            "* **Experiment 1 tests the definition of equilibrium by simulation.** With seven GTO players at",
            "  the table, every deviating strategy loses. The GTO row itself is statistically zero (its",
            "  interval contains 0), as it must be when everyone plays the same strategy in a symmetric game.",
            f"  The most expensive leaks are calling too wide ({get('Calling station'):+.0f} bb/100) and shoving",
            f"  too wide ({get('Maniac'):+.0f} bb/100). Playing too tight costs less, but it still clearly loses.",
            "* **Experiment 2: GTO against a whole table of one leak.** GTO wins clearly against nits,",
            "  calling stations, scared callers and random players. Against seven maniacs it is about",
            "  break-even. This is the honest multiplayer caveat: with three or more players an equilibrium",
            "  guarantees that no *single* deviation gains, not that you beat every line-up. Maniacs mostly",
            "  collide with each other, and an exploitative strategy (`exploit --vs maniac`) would earn more.",
            "* **All-in adjustment.** The EV columns replace each all-in's result by its equity share of the",
            "  pot. They agree with the realised results within error but have much narrower intervals (see",
            "  the mixed table below), so far fewer hands are needed to reach a conclusion.\n"]
    mixed = run("simulate", "--seats", "gto,nit,maniac,station,scared,random,gto,gto", "--hands", "20000")
    out += ["## Mixed table (shows the effect of all-in adjustment)\n",
            "`python -m gtotrainer simulate --seats gto,nit,maniac,station,scared,random,gto,gto --hands 20000`\n",
            block(mixed),
            "The realised confidence intervals are about twice as wide as the all-in-adjusted ones. At a mixed",
            "table the Random player gives chips away, and the loose Maniac collects a large share of them because",
            "it gets involved most often. Who profits in a multiplayer game depends on the line-up.",
            "Experiment 1 above is the clean test of the equilibrium property.\n",
            "## Exploiting leaky opponents\n",
            "GTO is the baseline. Once you know an opponent's leak, the best response earns more.",
            "`python -m gtotrainer exploit --vs <profile>` lists the spots where the max-EV range differs from GTO:\n"]
    for v in ("station", "nit"):
        out.append(block("\n".join(run("exploit", "--vs", v).splitlines()[:14])))
    return "\n".join(out)


def study_tables() -> tuple[str, str]:
    opens, calls = [], []
    for st in (5, 10, 15):
        s = solve(8, float(st), 0.0); P = s.config.positions
        opens += [f"#### {st} bb, folded to you: shove these\n", "| Seat | % of hands | Range |", "|---|---|---|"]
        opens += [f"| {P[p]} | {range_percent(sg.shove):.1f}% | {to_notation(sg.shove)} |" for p, sg in s.subgames.items()]
        opens.append("")
    s = solve(8, 10.0, 0.0); P = s.config.positions
    for seat, label in ((7, "big blind"), (6, "small blind")):
        calls += [f"#### 10 bb, {label} facing a shove: call these\n", f"| Shover | % of hands | {P[seat]} calls with |", "|---|---|---|"]
        calls += [f"| {P[p]} | {range_percent(sg.call[seat]):.1f}% | {to_notation(sg.call[seat])} |"
                  for p, sg in s.subgames.items() if seat in sg.call]
        calls.append("")
    return "\n".join(opens), "\n".join(calls)


def replace_between(text: str, tag: str, body: str) -> str:
    start = text.index(f"<!-- {tag} -->") + len(f"<!-- {tag} -->")
    end = text.index(f"<!-- /{tag} -->")
    return text[:start] + "\n" + body + "\n" + text[end:]


if __name__ == "__main__":
    (ROOT / "docs" / "RESULTS.md").write_text(results_md() + "\n")
    guide = ROOT / "docs" / "STUDY_GUIDE.md"
    opens, calls = study_tables()
    text = replace_between(guide.read_text(), "open-tables", opens)
    guide.write_text(replace_between(text, "call-tables", calls))
    print("wrote docs/RESULTS.md and docs/STUDY_GUIDE.md tables")
