import numpy as np

from gtotrainer.cards import parse_card
from gtotrainer.evaluator import evaluate, category

def score(*cards):
    return int(evaluate(np.array([[parse_card(c) for c in cards]]))[0])


def test_category_frequencies_match_combinatorics():
    # Known 7-card category probabilities (out of C(52,7) = 133,784,560 hands).
    expected = [0.1741, 0.4383, 0.2350, 0.0483, 0.0462, 0.0303, 0.0260, 0.00168, 0.000311]
    rng = np.random.default_rng(0)
    n = 400_000
    hands = np.argsort(rng.random((n, 52)), axis=1)[:, :7]
    freq = np.bincount(category(evaluate(hands)), minlength=9) / n
    for f, e in zip(freq, expected):
        assert abs(f - e) < 5 * np.sqrt(e * (1 - e) / n) + 1e-4


def test_rankings_and_ties():
    assert score("As", "2d", "3c", "4h", "5s", "9d", "Kc") >> 20 == 4          # wheel straight
    assert score("6s", "2d", "3c", "4h", "5s", "9d", "Kc") > score("As", "2d", "3c", "4h", "5s", "9d", "Kc")
    assert score("Ah", "Kh", "Qh", "Jh", "Th", "2c", "3c") >> 20 == 8          # royal flush
    assert score("Ah", "Ad", "Ac", "Kh", "Kd", "Ks", "3c") == score("Ah", "Ad", "Ac", "Kh", "Kd", "2s", "3c")
    assert score("Ah", "Ad", "Kc", "Kh", "Qd", "Qs", "3c") > score("Ah", "Ad", "Kc", "Kh", "Jd", "Js", "3c")
    assert score("Ah", "Ad", "Kc", "Kh", "Qd", "Qs", "Jc") == score("Ah", "Ad", "Kc", "Kh", "Qd", "2s", "3c")
    assert score("9h", "8h", "7h", "6h", "5h", "Ah", "Kh") >> 20 == 8          # straight flush beats ace-high flush
    assert score("2c", "2d", "2h", "2s", "Ad", "Kd", "Qd") > score("Ac", "Ad", "Ah", "Kc", "Kd", "Qd", "Qs")
