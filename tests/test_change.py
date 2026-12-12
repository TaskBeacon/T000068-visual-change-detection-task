from collections import Counter
from hashlib import sha256
import json

import pytest

from src.utils import POSITIONS, generate_trial_plans, summarize_trials


def plans(reps=20, practice=False):
    return generate_trial_plans(repetitions_per_cell=reps, seed=68068, is_practice=practice)


def test_design():
    assert Counter(plans()) == {f"set_{n}_{status}": 20
                                for n in (2, 4, 6, 8) for status in ("same", "change")}
    assert [p.trial_index_in_block for p in plans()] == list(range(160))


def test_arrays():
    for p in plans(1, True) + plans():
        assert len(set(p.positions)) == len(set(p.memory_colors)) == len(set(p.test_colors)) == p.set_size
        changes = [i for i, color in enumerate(p.test_colors) if color != p.memory_colors[i]]
        if p.change_status == "change":
            assert changes == [p.changed_index]
            assert p.test_colors[p.changed_index] not in p.memory_colors
            assert p.to_dict()["correct_key"] == "j"
        else:
            assert changes == [] and p.changed_index is None
            assert p.to_dict()["correct_key"] == "f"


def test_full_cross_platform_schedule():
    signature = [[str(p), p.memory_colors, p.test_colors, [POSITIONS.index(x) for x in p.positions], p.changed_index]
                 for p in plans(1, True) + plans()]
    payload = json.dumps(signature, separators=(",", ":")).encode()
    assert sha256(payload).hexdigest() == "27206d83752199f234471eaa99f02461c9df5d1cbf9ff1b8235406eec0906d15"


@pytest.mark.parametrize("reps", [0, -1, 1.5])
def test_reject_invalid_counts(reps):
    with pytest.raises(ValueError):
        plans(reps)


def row(status, outcome, practice=False):
    return dict(set_size=6, change_status=status, outcome=outcome, is_practice=practice,
                correct=outcome in {"hit", "correct_rejection"})


def test_omissions_are_not_decisions():
    s = summarize_trials([row("change", "hit"), row("change", "timeout"),
                          row("same", "correct_rejection"), row("same", "false_alarm"),
                          row("same", "timeout"), row("change", "miss", True)])
    assert s["accuracy"] == .4 and s["timeouts"] == 2
    assert s["set_6_hit_rate"] == 1 and s["set_6_false_alarm_rate"] == .5
    assert s["set_6_k"] == s["max_k"] == 3


def test_missing_cells_cannot_inflate_maximum():
    rows = [row("change", "miss"), row("same", "timeout")]
    assert summarize_trials(rows)["max_k"] is None
    assert summarize_trials(rows + [row("same", "false_alarm")])["max_k"] == -6
