"""Game events: what happened in the world, for whoever wants to react.

The simulation announces facts ("a bat was killed", "a bird was lost") with
``emit``; side effects that are not part of the simulation itself subscribe
with ``on``: achievements, sounds, run statistics (tools/simulate.py).

Dispatch is synchronous and in subscription order, so a seeded game stays
reproducible. Handlers must not change the world: they react to it.

Events and their fields:

  score_changed     score
  swap              swaps
  power_used        power, lane (lane is None for power-up pickups)
  power_fired       bird, kind, use (1 = first use this ascent, 2 = second...)
  shot_fired        bird, kind ('RED' bonus = rising shooter neighbours, 'PURPLE' bonus = charge tier)
  shot_hit          bird, kind, damage
  power_effect      bird, kind, effect, count (what a power did: 'bounced', 'relayed', 'sprint hits'...)
  damage_dealt      bird, kind, source ('contact', 'shot', 'dot'), target ('enemy', 'boss'), amount
  bat_killed        bat, tier, killer
  mini_bat_killed   bat, killer
  loot_dropped      loot, source
  loot_collected    loot, bird
  loot_expired      loot (gone untaken: timed out, or an egg off the top)
  gear_changed      gear
  bird_lost         bird, color, cause
  bird_hatched      bird, egg, loot (the collected egg)
  level_up          level
  boss_spawned      boss_type
  boss_defeated     boss_type
  choice_offered    offer (an egg's cards or a boss's pacts; the game stops)
  choice_made       offer, card
  card_picked       card
  pact_made         pact
  clockwork_charged bird, before, after (a Clockwork's charge went up)
  dinosaur_bounced  bird
  floor_saved       bird (a bird reaching the floor bounced back: floor_save)
  rainbow_wrapped   bird (a Rainbow went from the floor to the ceiling)
  bird_mastered     bird (its mastery goal met: it may be a starting bird)
"""

from collections import defaultdict

_handlers = defaultdict(list)


def on(event, handler):
    """Call ``handler(**fields)`` every time ``event`` is emitted."""
    if handler not in _handlers[event]:
        _handlers[event].append(handler)


def off(event, handler):
    """Stop calling ``handler`` for ``event``."""
    if handler in _handlers[event]:
        _handlers[event].remove(handler)


def emit(event, **fields):
    """Announce ``event`` to its subscribers."""
    for handler in tuple(_handlers.get(event, ())):
        handler(**fields)
