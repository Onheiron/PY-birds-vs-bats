#!/usr/bin/env python3
"""Make the reference recordings of tests/test_replays.py (tests/data/replays).

    python3 tools/replay_goldens.py

The perfect bot plays a few minutes from several levels (one per world and a boss), with
the code at hand; each recording keeps how the game ended. The tests replay them at every
change: when one ends otherwise, the code changed what a game does. Then raise
REPLAY_VERSION in src/engine/replays.py (with the app version it starts from) and run
this again: older recordings can no longer be watched in REPLAYS.
"""

import copy
import gzip
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
OUT = ROOT / 'tests' / 'data' / 'replays'
# (start level, seconds of play)
SEGMENTS = ((1, 150), (3, 150), (5, 120), (8, 120), (11, 120), (14, 120), (17, 120))


def record(start_level, seconds, seed):
    import time

    from src.core import state
    from src.engine import input_handler, meta, recorder, replays
    from src.sim import runner
    from src.sim.bot import PROFILES

    runner._quiet_services()
    virtual = runner._VirtualTime(1_800_000_000.0)
    real = time.time
    time.time = virtual
    try:
        config = runner.RunConfig(seed=seed, difficulty=1, skill=PROFILES['perfect'], start_level=start_level)
        init_time = virtual.now
        bot, session = runner.start_game(config, virtual.now)
        profile = copy.deepcopy(meta.new_profile())
        rec = recorder.Recorder(init_time, state.game.start_time, profile)
        for _ in range(int(seconds * 60)):
            keys = list(bot.press())
            rec.frame(virtual.now, keys)
            for key in keys:
                input_handler.process_input(key)
            session.step()
            if state.game.game_over:
                break
            virtual.now += runner.FRAME_DT
        data = dict(rec.header, times=rec.times, keys=rec.keys)
        data['replay'] = replays.REPLAY_VERSION
        data['commit'] = None
        data['date'] = None
        data['result'] = {
            'level': state.game.level,
            'score': int(state.game.score),
            'miles': state.game.miles,
            'lives': state.game.lives,
            'birds': [bool(x) for x in state.birds.lost],
        }
        return data
    finally:
        time.time = real


def main():
    os.environ['HOME'] = os.environ['USERPROFILE'] = tempfile.mkdtemp(prefix='bvb-goldens-')
    os.environ['BVB_OFFLINE'] = '1'
    from src.engine import replays

    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob('*.json.gz'):
        old.unlink()
    for n, (level, seconds) in enumerate(SEGMENTS):
        data = record(level, seconds, seed=40 + n)
        path = OUT / f'v{replays.REPLAY_VERSION}-level{level:02d}.json.gz'
        raw = json.dumps(data, separators=(',', ':')).encode()
        path.write_bytes(gzip.compress(raw, mtime=0))
        print(
            f'{path.name}: level {data["result"]["level"]}, score {data["result"]["score"]}, '
            f'{len(data["times"])} frames, {path.stat().st_size // 1024} KB'
        )


if __name__ == '__main__':
    main()
