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
