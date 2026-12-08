# Weekly challenges

One file a week, named after its ISO week (`2026-W49.yml`). Every Monday the workflow
`.github/workflows/challenge.yml` publishes the week's file to Firebase
(`challenges/<week>` and `challenges/current`): the game's CHALLENGE screen reads it.

```yaml
title: Frozen Start          # a few words
theme: >-                    # what it is about (a few lines on the CHALLENGE screen)
  The same icy world for everyone. How far does your flock fly?
seed: 49001                  # the world everyone plays (any whole number)
difficulty: 1                # 0 PEACEFUL, 1 ADVENTURE, 2 SURVIVAL, 3 LEGENDARY
# Optional rules:
birds: {FROSTY: 3, BLUE: 2}  # only these birds hatch from eggs, with these weights
                             # (each at its usual rarity: a rarity with none of them hatches none)
flock: [BLUE, FROSTY, BLUE, FROSTY, YELLOW, FROSTY, BLUE, FROSTY, BLUE]   # the starting flock (9)
```

Bird kinds: YELLOW RED BLUE PATCHWORK PURPLE CLOCKWORK WHITE ORANGE GOLD COOKIE STEALTH
DINOSAUR GLITCH RAINBOW TWISTER FROSTY POISON BERSERK ROCK.

The week runs from Monday 00:00 to the next Monday 00:00 (UTC). A week without a file
keeps last week's challenge, ended.

## Seasonal challenges

A seasonal challenge lasts a whole season instead of a week: one file in `challenges/seasons/`
(`santas-flock-2026.yml`) with the same fields plus `season` (the mechanics it plays with) and
its own `starts` and `ends`. The workflow Challenge publishes it by hand (input `season`:
the file's name) to `challenges/<id>` and `challenges/season`; the game shows it on the home
while its flag is on, with a leaderboard of its own (`challenge-<id>`).

```yaml
title: Santa's Flock
theme: >-
  Snow piles up and raises the floor...
seed: 122526
difficulty: 1
season: christmas            # src/engine/winter.py, flag christmas, config.yml section christmas
starts: "2026-12-08T00:00:00+00:00"
ends: "2027-01-07T00:00:00+00:00"
```

The verifier puts a game on the challenge's leaderboard only if it was played with that
challenge's seed, difficulty and rules (eggs, flock, season).
