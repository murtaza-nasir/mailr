"""A model's confidence of 0 stays 0 (it became 0.5, so a "no" at 0 passed a 0.5 threshold)."""

from mailr.assistant import decide
from mailr.integrations.speakr import orders


def test_a_zero_confidence_is_kept_and_a_missing_one_is_half():
    for f in (decide._confidence, orders._confidence):
        assert f({"confidence": 0}) == 0.0
        assert f({}) == 0.5
        assert f({"confidence": "x"}) == 0.5
        assert f({"confidence": 0.9}) == 0.9
