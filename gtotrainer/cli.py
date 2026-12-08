"""Command-line interface: `python -m gtotrainer <command> --help`."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .cards import CLASS_INDEX, CLASS_NAMES


def _table_args(p, players=8, stack=10.0):
    p.add_argument("--players", type=int, default=players, help="table size 2-9 (default %(default)s)")
    p.add_argument("--stack", type=float, default=stack, help="effective stack in big blinds (default %(default)s)")
    p.add_argument("--ante", type=float, default=0.0, help="ante per player in bb (default 0)")
    p.add_argument("--bunching", action="store_true",
                   help="account for cards held by players who folded (Monte Carlo estimate, slower first solve)")
    p.add_argument("--seat-stacks", type=_stacks, default=(), metavar="10,25,8,...",
                   help="a different stack for each seat, UTG first and BB last (overrides --stack)")
    p.add_argument("--icm", type=_payouts, default=(), metavar="50,30,20",
                   help="tournament payouts (prize %% for 1st, 2nd, ...): score results with ICM instead of chips")


def _stacks(text):
    try:
        vals = tuple(float(x) for x in text.split(",") if x.strip())
    except ValueError:
        raise argparse.ArgumentTypeError(f"bad stacks: {text!r} (use e.g. 10,25,8,12,10,10,15,10)")
    if not vals:
        raise argparse.ArgumentTypeError("give one stack per seat")
    return vals


def _payouts(text):
    from .icm import parse_payouts
    try:
        return parse_payouts(text)
    except ValueError as e:
        raise argparse.ArgumentTypeError(str(e))


def cmd_build_equity(a):
    from .equity import build_equity_table, save_equity_table
    E = build_equity_table(a.samples, a.seed)
    save_equity_table(E, a.samples)
    print("saved equity table")


def cmd_chart(a):
    from .analysis import chart
    from .notation import to_notation
    from .solver import range_percent, solve
    sol = solve(a.players, a.stack, a.ante, bunching=a.bunching, payouts=a.icm, stacks=a.seat_stacks)
    pos = sol.config.positions
    print(f"{a.players}-handed, {a.stack:g} bb, ante {a.ante:g}: exploitability {sol.exploitability*1000:.3f} mbb/hand\n")
    if a.vs:
        o, q = pos.index(a.vs), pos.index(a.position)
        c = sol.subgames[o].call[q]
        print(f"{a.position} calling range vs {a.vs} shove ({range_percent(c):.1f}% of hands):")
        print(chart(c))
        print("Notation:", to_notation(c))
    elif a.position:
        sg = sol.subgames[pos.index(a.position)]
        print(f"{a.position} shoving range when folded to ({range_percent(sg.shove):.1f}% of hands):")
        print(chart(sg.shove))
        print("Notation:", to_notation(sg.shove))
    else:
        print(f"{'Position':8s} {'shove %':>8s}   calling % by position behind")
        for p, sg in sol.subgames.items():
            calls = "  ".join(f"{pos[q]} {range_percent(c):4.1f}" for q, c in sg.call.items())
            print(f"{pos[p]:8s} {range_percent(sg.shove):8.1f}   {calls}")


def cmd_ev(a):
    from .analysis import call_decision, open_decision
    from .solver import solve
    sol = solve(a.players, a.stack, a.ante, bunching=a.bunching, payouts=a.icm, stacks=a.seat_stacks)
    pos = sol.config.positions
    cls = CLASS_INDEX[a.hand]
    if a.vs:
        d = call_decision(sol, pos.index(a.vs), pos.index(a.position), cls)
    else:
        d = open_decision(sol, pos.index(a.position), cls)
    print(d.explanation)


def cmd_table(a):
    """Print EV of every hand for one spot, sorted."""
    from .solver import solve
    sol = solve(a.players, a.stack, a.ante, bunching=a.bunching, payouts=a.icm, stacks=a.seat_stacks)
    pos = sol.config.positions
    p = pos.index(a.position)
    if a.vs:
        sg = sol.subgames[pos.index(a.vs)]
        ev, fold, freq, act = sg.ev_call[p], sg.ev_fold_caller[p], sg.call[p], "call"
    else:
        sg = sol.subgames[p]
        ev, fold, freq, act = sg.ev_shove, sg.ev_fold, sg.shove, "shove"
    order = sorted(range(len(CLASS_NAMES)), key=lambda i: -ev[i])
    print(f"{'hand':5s} {'EV(' + act + ')':>10s} {'EV(fold)':>9s} {'gain':>7s} {'GTO ' + act + ' %':>11s}")
    for i in order:
        print(f"{CLASS_NAMES[i]:5s} {ev[i]:10.3f} {fold:9.3f} {ev[i]-fold:7.3f} {100*freq[i]:11.0f}")


def cmd_play(a):
    from .trainer import run
    run(a.players, a.stack, a.ante, a.hands, a.position, a.seed, explain=a.explain, focus=a.focus, bunching=a.bunching, payouts=a.icm,
        hand=a.hand, vs=a.vs, stacks=a.seat_stacks)


def cmd_simulate(a):
    import numpy as np
    from .solver import TableConfig
    from .strategies import profiles
    from .table import simulate
    prof = profiles()
    cfg = TableConfig(a.players, a.stack, a.ante, bunching=a.bunching, payouts=a.icm, stacks=a.seat_stacks)
    note = ("\nbb/100 = big blinds won per 100 hands. ±95% CI = 1.96 × standard deviation ÷ √hands: if the CI "
            "excludes 0 the result is statistically significant at the 5% level. 'EV' columns replace each "
            "all-in's actual outcome by equity × pot (same expected value, far less luck).")
    if a.seats:
        names = a.seats.split(",")
        if len(names) != a.players:
            sys.exit(f"--seats needs {a.players} comma-separated profiles from {sorted(prof)}")
        print(f"Simulating {a.hands} hands, {a.players}-handed, {a.stack:g} bb (button rotates every hand)...")
        print(simulate(cfg, [prof[n] for n in names], a.hands, a.seed).table())
        print(note)
        return
    others = [k for k in prof if k != "gto"]
    print(f"{a.players}-handed, {a.stack:g} bb, {a.hands} hands per experiment (button rotates every hand).\n")
    print("Experiment 1 - one player deviates from GTO, everyone else plays GTO.")
    print("Nash equilibrium means no single player can gain by deviating, so every leak should lose.\n")
    print(f"{'Deviating player':48s} {'EV bb/100':>10s} {'±95% CI':>9s} {'realised':>9s}")
    for k in ["gto"] + others:
        r = simulate(cfg, [prof[k]] + [prof["gto"]] * (a.players - 1), a.hands, a.seed)
        ci = 1.96 * r.sd_ev[0] / np.sqrt(r.hands) * 100
        print(f"{prof[k].name:48s} {100*r.mean_ev[0]:10.2f} {ci:9.2f} {100*r.mean[0]:9.2f}")
    print("\nExperiment 2 - one GTO player against a table full of the same leaky player.\n")
    print(f"{'Opponents':48s} {'GTO EV bb/100':>14s} {'±95% CI':>9s}")
    for k in others:
        r = simulate(cfg, [prof["gto"]] + [prof[k]] * (a.players - 1), a.hands, a.seed)
        ci = 1.96 * r.sd_ev[0] / np.sqrt(r.hands) * 100
        print(f"{prof[k].name:48s} {100*r.mean_ev[0]:14.2f} {ci:9.2f}")
    print(note)


def cmd_exploit(a):
    from .exploit import report
    from .solver import TableConfig
    from .strategies import profiles
    print(report(TableConfig(a.players, a.stack, a.ante, bunching=a.bunching, payouts=a.icm, stacks=a.seat_stacks), profiles()[a.vs]))


def cmd_convergence(a):
    from .convergence import run, to_svg
    curves = run(a.players, a.stack, a.ante, a.iterations)
    print(f"{'iteration':>9s} {'CFR mbb/hand':>14s} {'CFR+ mbb/hand':>14s}")
    plus = dict(curves["cfr+"])
    for t, e in curves["cfr"]:
        print(f"{t:9d} {e*1000:14.4f} {plus[t]*1000:14.4f}")
    if a.svg:
        Path(a.svg).write_text(to_svg(curves, f"Exploitability vs iterations ({a.players}-handed, {a.stack:g} bb)"))
        print(f"wrote {a.svg}")


def cmd_equity(a):
    from .montecarlo import equity
    print(equity(a.players, a.board, a.samples, a.seed).table())


def cmd_sessions(a):
    from .montecarlo import sessions
    from .solver import TableConfig
    from .strategies import profiles
    prof = profiles()
    r = sessions(TableConfig(a.players, a.stack, a.ante, bunching=a.bunching, payouts=a.icm, stacks=a.seat_stacks), prof[a.hero], prof[a.vs], a.session_hands,
                 a.sessions, a.base_hands, a.seed)
    print(r.text())


def cmd_verify(a):
    from .montecarlo import verify_spot
    from .solver import TableConfig
    r = verify_spot(TableConfig(a.players, a.stack, a.ante, bunching=a.bunching, payouts=a.icm, stacks=a.seat_stacks), a.position, a.hand, a.vs, a.samples, a.seed)
    print(r.line())
    print(f"EV(fold) = {r.fold_ev:+.3f}. Simulated deals include card removal from players who folded earlier "
          "(the 'bunching' effect). " + ("The solver here models it too (--bunching)." if a.bunching else
          "The plain solver ignores it, so 'diff' measures it; add --bunching to model it."))


def cmd_stats(a):
    from .trainer import HISTORY, load_history, summarise
    print(summarise(load_history(Path(a.history) if a.history else HISTORY)))


def cmd_export(a):
    """Write one JSON file per table size and stack to web/solutions/ (loaded on demand by the web trainer).

    Each file maps setup keys (e.g. 8max_10, 8max_10_a0.125, 8max_10_b, 8max_10_i) to solutions.
    """
    from .solver import as_dict, solve
    out_dir = Path(a.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    n_files = 0
    for players in a.players:
        for st in a.stacks:
            bundle = {}
            for ante in a.antes:
                key = f"{players}max_{st:g}" + (f"_a{ante:g}" if ante else "")
                bundle[key] = as_dict(solve(players, st, ante))
                if players > 2 and not a.no_bunching:  # heads-up has no folded players
                    bundle[key + "_b"] = as_dict(solve(players, st, ante, bunching=True))
                if players > 2 and a.icm_variants:  # heads-up ICM with two payouts equals chip EV
                    bundle[key + "_i"] = as_dict(solve(players, st, ante, payouts=(0.5, 0.3, 0.2)))
                print(f"solved {players}-max {st:g} bb ante {ante:g}", file=sys.stderr)
            (out_dir / f"{players}max_{st:g}.json").write_text(json.dumps(bundle, separators=(",", ":")))
            n_files += 1
    if not a.no_equity:
        from .equity import load_tables
        E, _ = load_tables()
        eq_path = out_dir.parent / "equity.json"
        eq_path.write_text(json.dumps({"classes": CLASS_NAMES, "equity": [[round(float(x), 4) for x in row] for row in E]},
                                      separators=(",", ":")))
    print(f"wrote {n_files} files to {out_dir}")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="gtotrainer", description="GTO push/fold solver and trainer")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("build-equity", help="(re)compute the 169x169 preflop equity table")
    p.add_argument("--samples", type=int, default=100000)
    p.add_argument("--seed", type=int, default=7)
    p.set_defaults(fn=cmd_build_equity)

    p = sub.add_parser("chart", help="show equilibrium ranges")
    _table_args(p)
    p.add_argument("--position", help="e.g. UTG, CO, BTN, SB, BB")
    p.add_argument("--vs", help="opener position, to show a calling range")
    p.set_defaults(fn=cmd_chart)

    p = sub.add_parser("ev", help="explain the EV math for one hand in one spot")
    _table_args(p)
    p.add_argument("--position", required=True)
    p.add_argument("--hand", required=True, help="hand class, e.g. AJo, 77, KTs")
    p.add_argument("--vs", help="opener position if you are facing a shove")
    p.set_defaults(fn=cmd_ev)

    p = sub.add_parser("table", help="EV of every hand for one spot")
    _table_args(p)
    p.add_argument("--position", required=True)
    p.add_argument("--vs")
    p.set_defaults(fn=cmd_table)

    p = sub.add_parser("play", help="interactive trainer vs GTO bots")
    _table_args(p)
    p.add_argument("--hands", type=int, default=20)
    p.add_argument("--position", help="always play this position")
    p.add_argument("--seed", type=int)
    p.add_argument("--explain", choices=["always", "mistakes", "never"], default="always")
    p.add_argument("--focus", choices=["open", "call", "leaks"],
                   help="drill only opening decisions, only calling decisions, or the seats/spots where you lose most EV")
    p.add_argument("--hand", help="scenario: always deal you this hand or range (AhKd, AKs, 77, QQ+); default random")
    p.add_argument("--vs", help="scenario: you face a shove from this position (e.g. SB); default random")
    p.set_defaults(fn=cmd_play)

    p = sub.add_parser("simulate", help="bot-vs-bot simulation with confidence intervals")
    _table_args(p)
    p.add_argument("--seats", help="custom line-up, one profile per seat, comma-separated: "
                   "gto, nit, maniac, station, scared, random (default: run the two standard experiments)")
    p.add_argument("--hands", type=int, default=40000)
    p.add_argument("--seed", type=int, default=0)
    p.set_defaults(fn=cmd_simulate)

    p = sub.add_parser("exploit", help="best response (max-EV adjustments) vs a leaky player type")
    _table_args(p)
    p.add_argument("--vs", required=True, choices=["nit", "maniac", "station", "scared", "random"])
    p.set_defaults(fn=cmd_exploit)

    p = sub.add_parser("convergence", help="exploitability vs iterations, CFR vs CFR+")
    _table_args(p)
    p.add_argument("--iterations", type=int, default=3000)
    p.add_argument("--svg", help="also write an SVG plot to this path")
    p.set_defaults(fn=cmd_convergence)

    p = sub.add_parser("equity", help="Monte Carlo / exact equity: hands or ranges, any board")
    p.add_argument("players", nargs="+", help='hands or ranges, e.g. AhKh "QQ+,AJs+" any')
    p.add_argument("--board", help="0-5 board cards, e.g. Th9h2c")
    p.add_argument("--samples", type=int, default=100000)
    p.add_argument("--seed", type=int, default=0)
    p.set_defaults(fn=cmd_equity)

    p = sub.add_parser("sessions", help="Monte Carlo session results: variance, losing streaks, sample size")
    _table_args(p)
    p.add_argument("--hero", default="gto", choices=["gto", "nit", "maniac", "station", "scared", "random"])
    p.add_argument("--vs", default="station", choices=["gto", "nit", "maniac", "station", "scared", "random"],
                   help="profile for every other seat (default: station)")
    p.add_argument("--session-hands", type=int, default=1000)
    p.add_argument("--sessions", type=int, default=5000)
    p.add_argument("--base-hands", type=int, default=40000, help="real hands simulated before resampling")
    p.add_argument("--seed", type=int, default=0)
    p.set_defaults(fn=cmd_sessions)

    p = sub.add_parser("verify", help="check a solver EV by simulating real deals (measures card bunching)")
    _table_args(p)
    p.add_argument("--position", required=True)
    p.add_argument("--hand", required=True)
    p.add_argument("--vs", help="opener position, for a calling decision")
    p.add_argument("--samples", type=int, default=20000)
    p.add_argument("--seed", type=int, default=0)
    p.set_defaults(fn=cmd_verify)

    p = sub.add_parser("stats", help="your progress across trainer sessions")
    p.add_argument("--history", help="path to history.jsonl")
    p.set_defaults(fn=cmd_stats)

    p = sub.add_parser("export", help="export solutions as JSON (for the web trainer)")
    p.add_argument("--players", type=int, nargs="+", default=[8, 2])
    p.add_argument("--stacks", type=float, nargs="+", default=list(range(3, 26)), help="stacks in bb (default 3..25)")
    p.add_argument("--antes", type=float, nargs="+", default=[0.0, 0.125], help="antes in bb (default 0 and 0.125)")
    p.add_argument("--out-dir", default="web/solutions", help="folder for the per-setup JSON files")
    p.add_argument("--no-equity", action="store_true", help="don't rewrite web/equity.json")
    p.add_argument("--no-bunching", action="store_true", help="skip the card-bunching variants")
    p.add_argument("--icm-variants", action="store_true", help="also export ICM (50/30/20 payout) variants")
    p.set_defaults(fn=cmd_export)

    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
