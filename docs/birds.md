# Birds

What every bird does, read from the code (not from the descriptions in
`bird_types.py`, which are sometimes out of date). Values are those of
`config.yml`; the numbers behind each bird are stats, listed in `docs/stats.md`.

## Rules every bird follows

- **Bounce:** UP on a falling bird sends it back up. A bird reaching the
  floor is lost (one life). Birds only collide with enemies while rising.
- **Power:** UP on a rising bird fires its power, once per ascent; birds at
  grade A1 and above can fire it twice.
- **Damage on contact:** `round(((gear − 3) + damage) × speed/10)`, then scaled
  by the bird's attack stats (crit, bonus against bats / obstacles / elites,
  armor pierce...). Speed and damage are on a ×10 scale, like enemy HP. Every
  bird's full sheet is in `docs/stats.md`.
- **Score:** every time a bird moves it scores `speed points × type multiplier ×
  grade multiplier (1.0 D … 2.0 S)`, then × the flock-height multiplier
  (0.5–2.0), × the level multiplier (1.0 at 1-1 … 2.7 at 6-3), × prestige.
- **Grades:** XP from hits and kills raises the grade D → C1 → C2 → B1 → B2 →
  A1 → A2 → S. From B1 up a scare lasts one second less; from A1 up (S too)
  a bird gets two powers per ascent; S gives +5 prestige and evolves three birds (below).
- **Prestige:** 1 + a bonus per living bird for its kind (column "Prestige")
  + a bonus for its grade (C1 +0.03 … A2 +1, S +5). It multiplies the score
  and pushes loot towards rarer drops.
- **Unique birds:** at most one White, one Orange and one Gold at a time.
- **Damage and speed:** contact damage grows with the bird's speed, boosts
  included (rise bonus, sprint, Blue power, tailwind), never with the gear.
  `speed_damage` says how strongly: 1 for most birds; Twister 2.2, Blue 2, Stealth 1.6,
  Clockwork 1.5, White 1.2, Glitch 1–2 at random.

## The birds

| Bird | Speed | DMG | Power (UP while rising) | Always | Prestige | Card rarity |
|---|:-:|:-:|---|---|:-:|:-:|
| **Yellow** | 21 | 9 | Neighbours (±1 lane) that are falling: Yellow and Patchwork are bounced, any other bird is slowed for 2 s (× power duration) | — | 0 | common |
| **Red** | 30 | 11 | Fires a shot up its lane: 30% of its impact damage, +25% for every neighbour that is a Red, Purple or Patchwork (rising or falling); ignores 30% of armor | +25% damage against obstacles | 0 | common |
| **Blue** | 42 | 10 | Sprint for 2 s (× power duration): +10 speed while rising (and so more damage) | Speed damage ×2: its speed boosts count double in its damage | 0 | common |
| **Patchwork** | 30 | 10 | none of its own | Counts as Yellow for the Yellow chain and as Red for the Red bonus; takes the best base stats of its two neighbours' kinds (damage, crits, speed, fear...; its grade stays its own; never from Phoenix, Gold, Zombie, Glitch, Stealth, Dinosaur); drawn in random colours | 0 | common |
| **Purple** | 28 | 9 | Charged shot: the bird stops and charges while UP is held on its lane, then fires on release (by itself at 3 s). Damage floor(P × S^(T+1)): T seconds charged, P its damage (+ cards) × power potency (≈10), S 1.5 +0.75 per Red / Purple / Patchwork beside it: alone 15 → 50, with two shooters beside it 30 → 800. Ignores 50% of armor; a full charge knocks the bat back 2 rows | Can be bounced while scared | +1 | uncommon |
| **Clockwork** | 20 | 11 | +1 charge (max 3); its speed equals its charge | Bounces by itself at the starting line while charged; starts with 2, loses 1 every 30 s; at 0 it drops at top speed (a bounce gives 1 back) | +2 | epic |
| **White** ("Templar") | 40 | 20 | Within ±2 lanes: bounces falling birds (not scared or stunned ones) and fires the powers of rising Yellow, Red and Blue birds | ×1.5 score; unique | +3 | evolution only (Blue at grade S) |
| **Orange** ("Phoenix") | 50 | 999 | none | Kills any enemy in one hit; crashing into a boss takes 10% of its max HP (at least 320) and turns it back into an egg; at the ceiling it turns into a dormant egg in its lane (and drops an orange egg); UP on its lane has a 10% chance to wake it; a dormant egg not woken within 30 s (the loot time) is gone, and the bird with it; never dies at the floor; ×0.5 score; unique | +3 | evolution only (Red at grade S) |
| **Gold** | 68 | 2 | none | Scores a flat 40 per move instead of the usual formula; damage 2, so it barely hurts enemies; falls a bit faster (+3); cards, pacts, synergies and other birds' powers (Yellow, White, Twister) do not change it (upgrades do); unique | +10 | evolution only (Yellow at grade S) |
| **Cookie** | 29 | 9 | Drops a crumb worth 75% of its XP for another bird to pick up; dies after its 5th crumb | Earns 1.5× XP; cannot pick crumbs up itself | +2 | rare |
| **Stealth** | 31 | 75 | Turns solid for 3 s: speed 60, +40 damage, bats cannot scare it | Otherwise passes through enemies, obstacles and loot (and cannot collect loot); ×1.2 score | +2 | epic |
| **Dinosaur** | 38 | 50 | none | Needs 15 presses to bounce (every 3rd press slows its fall); 3 rows tall, so a bigger target; ×2 score | +4 | legendary |
| **Glitch** | 30 | 10 | none | Random speed 10–60 every tick and damage ×1–8; random prestige 1–7; each tick small chances to flip direction (0.3%), swap lanes with another bird (0.3%), nudge your cursor (0.2%) or copy itself into a random lane (0.2%, replacing that bird or reviving an empty slot); ignores 2% of bounces; survives the floor 10% of the time; ignores 5% of loot and upgrades 10% of what it collects | random | legendary |
| **Rainbow** | 60 | 30 | none | Wraps from the floor to the ceiling instead of dying while it has charge; charge 100, −5 per second; every UP on its lane has a 25% chance of +25; dies at 0 | +5 | mythical |
| **Twister** | 40 | 10 | Tailwind for 2 s on its lane and both neighbours: +20 speed rising, −10 falling | — | +2 | rare |
| **Frosty** | 29 | 10 | Frost wave: every bat and obstacle in its lane and the two beside it, within 2 rows (× power potency), freezes with 75% of its chance | Freezes what it hits (bats, bosses, obstacles: their armor) with its chance (see below) | +1 | uncommon |
| **Poison** | 31 | 10 | Virulence: for 2 s (× power duration) the poisons it puts are virulent: the target moves at 70% (it can still leave) and loses 2 armor a second (× power potency), for good | Poisons what it hits with its chance | +1 | uncommon |
| **Berserk** | 30 | 10 | Frenzy: for 2 s (× power duration) +5 speed while rising (more damage), +25% crit chance and its bleed chance ×1.5 (× power potency) | Makes what it hits bleed with its chance | +1 | uncommon |
| **Rock** | 19 | 12 | Inertia: every UP while it rises (up to 3) adds +8 speed, +25% damage and 1 row of knockback (none without it, 3 at most); its damage counts speed ×2.5 | After a hit (or the ceiling) it hangs 1 s, then falls in steps (speed 10, 20, then 30); an UP takes it one step back: one UP bounces it in the first second, two in the next, three after that; armor pierce 4 | +1 | uncommon |
| **Zombie** | 20 | 1 | none | Not hatched: a necromancer raises it in an empty lane, or its zombies bite one of your birds (2%). Bounces by itself while a necromancer lives; scares falling neighbours and may bite them; no score, prestige or XP; collects nothing. One a necromancer raised costs no life when lost | 0 | – |

"Card rarity": new birds hatch from bird cards, offered by eggs of that
rarity while a lane is free (see `docs/cards.md`).

## Afflictions on enemies

Frosty, Poison and Berserk afflict what they hit by contact (not mini bats;
obstacles only freeze); `src/engine/logic/afflictions.py`. The chance is the
bird's `affliction_chance` (20%) + 2 × its luck (5% to start: 30% in all), at most 60% (a third of it on
bosses); Berserk's power raises it for a while.

The same affliction again adds a stack (up to 5) and restarts it; every stack adds
its effect, × the power potency of the bird that put it, and it lasts × that
bird's power duration. Different afflictions add up.

- **Frozen:** moves at 30% of its speed and cannot leave the field, 20 less armor a stack, for 3 s.
- **Poisoned:** 20 HP per second a stack for 5 s.
- **Bleeding:** 10 HP per second a stack for 10 s, and 10 less armor a stack.

Damage over time is scaled by the enemy's `damage_taken` (Hulking elites take
less) but ignores armor; its XP and the kill go to the bird that
applied it. Marks above the enemy: `*` frozen, `%` poisoned, `~` bleeding.

## Synergies

A synergy is "X next to Y does Z": neighbours are the birds in the lanes right
next to a bird. **Patchwork counts as the partner of every synergy** (passive).
Values are in `config.yml` `synergies` (code: `src/engine/synergies.py`).

- **Yellow next to Yellow:** a Yellow's power bounces the falling Yellow (and
  Patchwork) next to it. Pairs of Yellows at the edges keep the cursor in the
  middle.
- **Red / Purple next to Red:** a Red's shot gains 25% of its impact damage for
  each neighbour (left and right) that is a Red, Purple or Patchwork, whichever
  way it flies: three Reds in a row give the middle one a shot of 80%.
- **Yellow next to Blue:** a scared Blue falling past a rising Yellow (at most
  1 row apart) is no longer scared, so it can be bounced again.
- **Red next to Phoenix:** each Red adds +3% to the chance that UP wakes the
  dormant Phoenix egg (base 10%).
- **Yellow next to Clockwork:** the Yellow power slows the falling Clockwork
  like any other bird and adds 1 to its charge (never above the maximum).
- **Twister next to Blue:** each Twister adds +4 to the Blue's sprint after a
  bounce (faster, and more damage: speed damage counts active boosts).
- **Frosty / Poison next to Red or Purple:** each shot is altered with the
  Frosty's / Poison's own contact chance; an altered shot freezes or poisons
  what it hits every time.
- **Berserk next to Blue:** the Blue's contact hits make bleed with the
  Berserk's chance (the bleed is the Berserk's).
- **Cookie next to Cookie:** each Cookie neighbour adds +25% to the XP a
  Cookie earns, so its crumbs (75% of its XP) carry more.
- **White relay** (its power, not a synergy): a White fires the powers of the
  rising Yellow, Red and Blue birds within two lanes, and bounces the falling
  ones, in one press. Relayed powers cost those birds their own use.
- **Cookie feeding:** Cookie crumbs pass XP to whichever bird flies through
  them: a way to rank up a weak bird.
- **Twister lanes:** its tailwind lifts its neighbours too.
- **Evolutions at grade S:** Yellow → Gold, Red → Orange, Blue → White. Since
  those are unique, a second S bird waits until the first one is lost.
- **Synergy achievements:** two or three different powers fired within a few
  seconds unlock "Get Along" and "Frenship Is Magic" (achievements only).

## Inconsistencies spotted while writing this

- The Yellow power has a Glitch check that can never be true (it only looks
  at Yellow and Patchwork neighbours).
- The in-game Bird-Dex lists 13 birds (no Rainbow, Twister, Frosty, Poison,
  Berserk or Rock) with its own descriptions, separate from `bird_types.py`.

## The Christmas challenge (SANTA'S FLOCK)

In the seasonal challenge SANTA'S FLOCK (flag `christmas`, `src/engine/winter.py`, numbers in the
`christmas` section of config.yml) three birds take a seasonal look and stay the same kind, with
every synergy and card:

- **Santa** (a Red, white wings and beak): a shot that reaches the ceiling comes back as a gift, an
  egg as a bat of the world would drop (tier `santa.gift_tier_by_world`), falling a row every
  `santa.fall_seconds` (0.5 s); at most one every `santa.gift_every` (10 s) per Santa.
- **Reindeer** (a Yellow, all brown): its beak turns bright red while its power is used. Only the look.
- **Elf** (a Blue, green with white wings): its sprint also gives every bird of the flock `elf.luck` (+0.3) luck for
  `elf.seconds` (5 s).

Their music changes too: little bells for Santa, a reed organ for the Elf, a bagpipe for the
Reindeer; the world's theme on tubular bells, with jingle bells on the drums.

The snow (`snow.*_by_world`, worlds 1-6, the last one past world 6):

| World | Rows per lane | Snowfall | A row melts in |
|---|---|---|---|
| 1 | 1-2 | 15 s | 2 s |
| 2 | 1-3 | 18 s | 3 s |
| 3 | 1-4 | 21 s | 4 s |
| 4 | 1-5 | 24 s | 5 s |
| 5 | 1-6 | 27 s | 6 s |
| 6 | 1-6 | 30 s | 6 s |

- 3 rows reach the start line (row 26 of 29), 6 rows bury it 3 rows deep.
- A lane whose snow reaches the start line cannot be swapped (the swap costs nothing).
- A Clockwork falling into such a lane is lost, charged or not.
- No snow lies in the lane of a Phoenix, flying or a dormant egg; swapped into a snowy lane, it
  melts that lane's snow at once (for the rest of the snowfall).
