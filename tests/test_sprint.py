"""Checks for the sprint model (routechoice/sprint.py)."""
import numpy as np
import pytest

from routechoice.costs import MOVES
from routechoice.sprint import Sprint, directions


def test_directions():
    assert set(directions(2)) == set(MOVES)          # 16: the terrain moves
    assert len(directions(1)) == 8
    assert len(directions(4)) == 48


@pytest.fixture(scope="module")
def sp():
    return Sprint(cell=1.0)                            # coarser grid keeps the test quick


def test_route_avoids_barriers(sp):
    nodes, secs = sp.route("8", "9")
    assert not sp.blocked.ravel()[nodes].any()
    assert np.all(np.diff(secs) > 0)
    straight = sp.straight_line(nodes[0], nodes[-1])
    assert secs[-1] >= straight                        # never faster than the straight line
    assert 120 < secs[-1] < 180                        # about 2:20 at 5 min/km


def test_via_is_no_faster(sp):
    _, best = sp.route("8", "9")
    _, via = sp.route("8", "9", via=[(688, 263)])
    assert via[-1] >= best[-1] - 1e-6
