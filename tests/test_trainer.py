import itertools

from gtotrainer.trainer import load_history, run, summarise


def test_scripted_session(tmp_path):
    answers = itertools.cycle(["s", "f"])
    h = tmp_path / "h.jsonl"
    out = []
    session = run(8, 10.0, 0.0, hands=12, seed=7, input_fn=lambda p: next(answers), out=out.append, history=h)
    assert len(session) == 12
    assert len(load_history(h)) == 12
    for e in session:
        assert e["ev_loss"] >= -1e-9
        assert (e["ev_loss"] < 1e-9) == (e["action"] == e["best"]) or e["gto_freq"] > 0
    assert "decisions" in summarise(session)


def test_focus_modes(tmp_path):
    h = tmp_path / "h.jsonl"
    answers = itertools.cycle(["s"])
    s1 = run(8, 10.0, 0.0, hands=8, seed=1, input_fn=lambda p: next(answers), out=lambda *a: None, history=h, focus="call")
    assert all(e["spot"] == "call" for e in s1)
    s2 = run(8, 10.0, 0.0, hands=8, seed=2, input_fn=lambda p: next(answers), out=lambda *a: None, history=h, focus="open")
    assert all(e["spot"] == "open" for e in s2)
    s3 = run(8, 10.0, 0.0, hands=10, seed=3, input_fn=lambda p: next(answers), out=lambda *a: None, history=h, focus="leaks")
    assert len(s3) == 10
