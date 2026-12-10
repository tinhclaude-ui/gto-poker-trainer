"""The web trainer's JavaScript CFR+ (cfrSolve in web/index.html) must agree with the Python solver."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from gtotrainer.cards import CLASS_SIZE
from gtotrainer.equity import load_tables
from gtotrainer.solver import POSITION_NAMES, PRIOR, solve

HTML = Path(__file__).resolve().parents[1] / "web" / "index.html"


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node.js")
def test_js_solver_matches_python(tmp_path):
    html = HTML.read_text()
    src = re.search(r"(function cfrSolve\(job, progress\) \{.*?\n\})\n", html, re.S).group(1)
    E, W = load_tables()
    stacks = [12.0, 4.0, 9.0, 6.0]
    job = {"players": 4, "stacks": stacks, "ante": 0, "iterations": 1000, "E": E.ravel().tolist(),
           "W": W.ravel().tolist(), "PRIOR": PRIOR.tolist(), "SIZE": CLASS_SIZE.tolist(), "positions": POSITION_NAMES[4]}
    (tmp_path / "job.json").write_text(json.dumps(job))
    (tmp_path / "run.js").write_text(src + """
const fs = require('fs'); const job = JSON.parse(fs.readFileSync(process.argv[2]));
job.E = Float64Array.from(job.E); job.W = Float64Array.from(job.W);
process.stdout.write(JSON.stringify(cfrSolve(job)));""")
    out = subprocess.run(["node", str(tmp_path / "run.js"), str(tmp_path / "job.json")],
                         capture_output=True, text=True, check=True, timeout=120).stdout
    js = json.loads(out)
    py = solve(4, 10.0, 0.0, 1000, use_disk_cache=False, stacks=tuple(stacks))
    assert js["exploitability"] < 1e-3
    for p, sg in py.subgames.items():
        name = POSITION_NAMES[4][p]
        assert np.allclose(js["subgames"][name]["ev_shove"], sg.ev_shove, atol=0.01)
        for q, c in sg.call.items():
            assert np.allclose(js["subgames"][name]["callers"][POSITION_NAMES[4][q]]["ev_call"], sg.ev_call[q], atol=0.01)
