"""Auto-formation: ENTER ([Y] on a gamepad) puts the flock back in a formation at once.

The formation aimed at is the one chosen in PAUSE > FORMATION (FLOCK > FORMATIONS makes
them). Only what the flock can fill counts: a lane that wants a kind of bird the flock has
not (or has fewer of) takes whatever bird is there. The swaps that get there are as few as
can be, done in one go, each for the momentum
of a swap; with too little momentum only the first ones are done.
"""

from src.core import constants, state
from src.engine import actions, meta
from src.engine.notifications import notify
from src.entities.bird_types import get_bird_type_by_color


def lane_kinds():
    """The kind of bird in each lane (None: an empty lane)."""
    from src.engine.logic.helpers import repair_lanes

    repair_lanes()
    kinds = [None] * constants.layout.num_lanes
    for i, lane in enumerate(state.birds.random_lanes):
        if 0 <= lane < len(kinds) and not state.birds.lost[i]:
            kinds[lane] = get_bird_type_by_color(state.birds.colors[i])
    return kinds


def best_matches(target, kinds):
    """How many lanes can hold the bird ``target`` wants there with the birds of ``kinds``."""
    have, want = {}, {}
    for kind in kinds:
        if kind is not None:
            have[kind] = have.get(kind, 0) + 1
    for kind in target[: len(kinds)]:
        want[kind] = want.get(kind, 0) + 1
    return sum(min(n, have.get(kind, 0)) for kind, n in want.items())


def plan(target, kinds=None):
    """The fewest swaps (pairs of lanes), in order, that give as many lanes as can be the bird
    ``target`` wants there (with too few birds of a kind, whichever of its lanes cost fewer
    swaps). A search over the swaps that settle a lane or two: nine lanes take no time."""
    kinds = list(lane_kinds() if kinds is None else kinds)
    target = list(target[: len(kinds)])
    goal = best_matches(target, kinds)
    lanes = range(len(kinds))

    def matches(k):
        return sum(1 for n in lanes if k[n] == target[n])

    def moves(k):
        """Swaps that settle more lanes than they unsettle, the best first."""
        out = []
        for a in lanes:
            for b in range(a + 1, len(k)):
                if k[a] == k[b]:
                    continue
                gain = (k[b] == target[a]) + (k[a] == target[b]) - (k[a] == target[a]) - (k[b] == target[b])
                if gain > 0:
                    out.append((-gain, a, b))
        return sorted(out)

    tried = {}  # lanes already searched -> with how many swaps left

    def search(k, depth, path):
        missing = goal - matches(k)
        if missing <= 0:
            return list(path)
        if (missing + 1) // 2 > depth:  # a swap settles two lanes at most
            return None
        key = tuple(k)
        if tried.get(key, -1) >= depth:
            return None
        tried[key] = depth
        for _, a, b in moves(k):
            k[a], k[b] = k[b], k[a]
            path.append((a, b))
            found = search(k, depth - 1, path)
            path.pop()
            k[a], k[b] = k[b], k[a]
            if found is not None:
                return found
        return None

    for depth in range(len(kinds)):
        found = search(list(kinds), depth, [])
        if found is not None:
            return found
    return []


def target():
    """The formation aimed at now (its index and its birds)."""
    index = meta.selected_formation()
    return index, list(meta.formations()[index])


def auto():
    """ENTER in play: the flock back in the chosen formation, swaps paid in momentum."""
    if state.game.game_over or state.player.selected_lane is not None:
        return
    index, birds = target()
    swaps = plan(birds)
    name = meta.formation_name(index).title()
    if not swaps:
        notify('Already in formation', title=name)
        return
    done = 0
    for a, b in swaps:
        if not actions.swap_lanes(a, b):
            break
        done += 1
    if done == len(swaps):
        notify(f"{done} swap{'s' if done != 1 else ''}", title=name)
    else:
        notify(f'Not enough momentum: {done} of {len(swaps)} swaps', title=name)
