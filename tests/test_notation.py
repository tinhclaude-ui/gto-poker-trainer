import numpy as np

from gtotrainer.cards import CLASS_INDEX
from gtotrainer.notation import to_notation


def test_notation_blocks():
    s = np.zeros(169)
    for h in ["AA", "KK", "QQ", "77", "66", "AKs", "AQs", "AJs", "A5s", "A4s", "KQo"]:
        s[CLASS_INDEX[h]] = 1
    assert to_notation(s) == "QQ+, 77-66, AJs+, A5s-A4s, KQo"
    assert to_notation(np.zeros(169)) == "(nothing)"
