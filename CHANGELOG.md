# Changelog

Every release adds a section headed by its version: the game shows the one it
runs (and the one an update brings) on the title screen, and the release on
GitHub uses it as its notes. Keep each line short: they are read in a small box.

## 2.7.10

## 2.7.9

- Christmas: snow on the home, red and green frames, snow on the obstacles (SETTINGS > GRAPHICS > THEME).
- SANTA'S FLOCK, the Christmas challenge with its own leaderboard: snowfalls raise the floor, blizzards
  sweep every lane, Santa's shots that reach the sky come back as gifts, the Elf's sprint brings luck to the flock.
- SANTA'S FLOCK: more snow world after world (up to 3 rows past the start line); a buried lane cannot be
  swapped and buries a Clockwork; a Phoenix melts the snow of its lane. Christmas music and HUD.

## 2.7.8

- Crash reports: when the game crashes, a report is sent so it can be fixed (docs/privacy.md).
- Updates by gradual rollout: a new beta or release reaches a share of the players first.
- Leaderboards by SEASON: each season has its own rules; the old ones stay on the website.
- Italian and Japanese for every text of the game, the HUD and the pages included.
- Changing language no longer closes the game.
- A resumed game keeps the language and the settings set now.

## 2.7.6

- Channels: CANARY (the newest code, built after every change), BETA and the release; each with its own icon,
  saves and leaderboards. The alpha becomes the canary (its saves move with it).
- Leaderboards are kept per rules version: games played with other rules never meet.
- Linux: the download runs on older systems too (it needed the newest glibc, 2.42).
- Main menu: DIFFICULTY is its first entry (ENTER changes it); LEFT / RIGHT always move between
  MAIN MENU, NEWS and LEADERBOARD.

## 2.7.5a2

- Text pages and notification cards wrap long lines instead of cutting them.
- The sixth world has no boss: the game is won at the end of it (ENDLESS or FINISH). Champion:
  finish the last world.
- Lumberjack: +22% damage vs obstacles a level (was +8%) and ignores 3 armor points of obstacles.
- Bat Hunter: +22% damage vs bats a level (was +4%). Giant Slayer: +20% vs elites and bosses (was +6%).
- Obstacles are gone when their bottom row reaches the starting line, whatever their height.
- Obstacles: HP and armor grow level by level (obstacle.level_curve): a world starts a little
  easier than the end of the one before, hardest from its middle. Lower barrier HP.
- World 1 reaches gear 6 (was 5), world 2 gear 8 (was 9): a smaller jump between them.
- tools/crush_check.py: can one bird break an obstacle before it is crushed, level by level.
- MASTERY (FLOCK > MASTERY): every special bird has a goal; once met it may be a starting bird
  (FORMATIONS > START, LEFT / RIGHT on a lane): any common or uncommon, 3 rare at most, one epic or rarer.
- SPECIAL CURSORS (FLOCK > CURSOR): Gust, Bouncy, Wide, Twin, Glitch, Egg. Each is unlocked by a
  hard goal, bends the rules a little and bans a few cards or birds. Same leaderboards for all:
  each cursor's score multiplier (x0.55 to x1, on the page) evens it out with the plain cursor.

## 2.7.5a1

- Home: LEFT / RIGHT move between MAIN MENU, NEWS and LEADERBOARD (on NEW GAME they still change the difficulty).
- NEWS: one page per version; UP / DOWN scroll it, past the end the older versions.
- LEADERBOARD: UP / DOWN pick a game, ENTER watches its replay (verified games, from the archive).
- Languages: SETTINGS > LANGUAGE, English, Italiano, 日本語 (first start: the computer's language).
- Japanese: Noto Sans Mono CJK JP, cut to the characters the game uses.

## 2.7.4

- SETTINGS > CHECK FOR UPDATES (on the title screen): asks GitHub again at once and says what it found; on Steam, pip or the sources it says how that copy updates.

## 2.7.3

- Fix: on a keyboard the name at game over could not be typed with the arrows: after the arrows ENTER now types the key under the cursor (OK confirms).
- The boss's health bar costs less to draw.
- GitHub keeps only the last alpha and the last 3 releases (the older ones are deleted at the end of every release).
- New birds explained: the first time a kind of bird joins your flock (hatched, evolved, bitten), a tip says what it does.
- The Birdpedia now records every bird that joins your flock (it saw only the starting ones); the BIRD-DEX lists all 20.
- FLOCK > FORMATIONS: the first holds the starting birds (their lanes); with the FORMATIONS upgrade up to five more, with any bird seen.
- Auto-formation: ENTER ([Y] on a gamepad) puts the flock back in the chosen formation at once, with the fewest swaps (paid in momentum).
- PAUSE > FORMATION chooses the formation the auto-formation aims at.
- Replays of earlier versions can no longer be watched.

## 2.7.2

- The boss's health bar is bright purple when full and turns darker and darker red as it runs out.
- The boss is announced in the right panel like the waves ("Boss in Ns", then "Boss!" with its name).
- While it is on the field its health bar runs along the top of the playfield.
- FLOCK > UPGRADES: long names (the Veterans) no longer hide the level and the cost.
- Upgrades bought after leaving a game in progress apply from your next new game, not to the one you continue (the menu says so).

## 2.7.1

- Gold: prestige 3 -> 10: hard to keep alive, a lot of score and prestige while it lives.
- Fix: the game over jingle was cut at once (it could land on a music channel): now it plays alone, the other effects stop.
- Fix: the Stealth stays tangible 3 s of game time (it counted frames), and its power no longer resets a speed changed meanwhile.
- Twister: damage 45 -> 10 (about a Blue's impact): its strength is its tailwind.
- Twister: its damage grows more with speed (speed_damage 1.5 -> 2.2).
- Fix: a Twister's tailwind makes the birds it pushes up hit harder too (faster, harder), as the tailwind power-up did.
- Fix: a Cookie hatched where another bird had dropped crumbs counted them: it could die at its first crumb.
- Rock: UP while it rises loads inertia (up to 3: each +8 speed, +25% damage and a row of knockback; none without it); after a hit it hangs, then falls a step at a time, and it takes one UP a step to bounce it back.
- Frosty, Poison, Berserk: weaker bodies (about a Red); their chance follows their luck (20% + 2 × luck: 30% to start).
- Berserk's frenzy also gives +25% crit chance.
- Afflictions stack (up to 5): each stack adds its effect; power cards make them stronger and longer.
- Frozen bats move slowly (30%) and cannot fly away until they thaw.
- Frosty: frost wave over three lanes; freezes obstacles too (their armor). Berserk: frenzy sprint.
- Poison's virulence: its poisons slow the bat (70%) and corrode its armor, 2 a second, for good.
- Shots beside a Frosty / Poison are altered with its chance; a Berserk beside a Blue makes its hits bleed.
- Purple: weaker bounces; its shot grows with the charge and with the Reds beside it (alone up to 50, between two shooters up to 800), ignores half the armor, and a full charge knocks the bat back.
- Purple: charges only while UP is held on its lane, and fires as soon as UP is let go (an UP elsewhere kept it charging).
- Swamp: half the obstacles bloom with a flower, as configured (the setting was ignored: it was 30%).
- Patchwork: takes the best base stats of the two birds beside it (damage and crits from a Red, slow fall and courage from a Yellow...).
- Bats and obstacles lose their defense: it is now part of their armor (same toughness against bounces).
- Armor pierce (cards, Red, Rock, Stealth), freeze and bleed now cut through all of it.
- Shots (Red, Purple) meet armor too, but ignore 30% of it; armor pierce from cards counts 1.5x against it.
- Blue sprint and Yellow slow last 2 s at any gear (they were shorter the faster the game); power duration cards lengthen them.
- One power per ascent for the Blue too: the end of its sprint no longer gives it back.
- Red shot: 30% of the Red's impact damage (cards, crits, gear count), +25% for each Red beside it, rising or not.

## 2.7.0

- ENDLESS: the six worlds over and over, tougher every loop, on their own leaderboards.
- WEEKLY CHALLENGE: the same world for everyone, a new one every Monday.
- CO-OP: two players, one flock. On one machine (a 2nd pad, or J L I K O) or ONLINE with a room code.
- Online co-op: both run the same game in beats that follow the network; nobody misses anything.
- Pause menu: ADD PLAYER 2 or INVITE ONLINE a friend into the game you are playing.
- Leaderboards: solo or co-op from start to end only; a game whose players changed is unranked.
- End of the sixth world: go on in ENDLESS (your result is sent first) or finish, won.
- PEACEFUL and LEGENDARY have their own birds in the eggs (their tables were ignored).
- SETTINGS > NETWORK TEST; the main menu scrolls.

## 2.6.9

- Difficulties differ more: PEACEFUL brings fewer bats, LEGENDARY more.
- SURVIVAL bats are tougher and more often special.
- Birds grade up faster on easier difficulties (PEACEFUL was the slowest).

## 2.6.8

- Momentum grows by world and difficulty: slow in the first world, faster in the last.

## 2.6.7

- Far fewer bats: 2 small waves a level (12 a world in worlds 2 and 3), no pile-up.
- Some waves bring one bat and two weaker ones instead of two.
- Frozen bats stand still while the ice lasts.
- Eggs rise more slowly.

## 2.6.6

- A jumpscare's scream sends the rising birds near it back down, with a shriek.
- Cards and tips ignore keys for a moment: no more skipping them by mistake.
- The ceiling over the cursor is lit: you see where it is from the top too.
- Replays of games before 2.6.6 can no longer be watched.

## 2.6.5

- REPLAYS: watch your finished games again, at any speed.
- CREDITS: who made the game, and its links.

## 2.6.4

- Play statistics: hits to beat a bat, its life, bats left before the boss.

## 2.6.3

- Bat waves: fewer bats, much tougher, more of them healers, bombers, casters.
- They no longer pile up before the boss.

## 2.6.2

- Extra Life is gone from the upgrades: the feathers spent on it come back.
- Safety Net and Mastery no longer need it.

## 2.6.1

- Play statistics (with your consent): a summary of every level, birds, cards, bosses

## 2.6.0

- At the first start: play online (leaderboards) or offline, your choice
- Anonymous play statistics, with your consent, to make the game better
- SETTINGS > ONLINE turns all of it on or off at any time

## 2.5.6

- A boss's eggs stay where they fall (30 s), reachable behind its body

## 2.5.5

- Tutorial: momentum and swaps (your brake) come early; synergies later

## 2.5.4

- Tutorial: the gear tip says how momentum really grows (a flock flying high)

## 2.5.3

- Eggs are a plain ● again, rising slower in the first worlds
- Tutorial: one tip at a time, each when it is due, with pointers at what it means
- Tutorial: a guided swap that pairs two birds, and what their synergy does

## 2.5.2

- Dropped eggs last 14 s and rise slowly (slower in the first worlds, faster when rarer)
- Wide Wings reaches twice as far; new card Patient Nest: eggs last longer
- New upgrade Long Shells (Fortune): eggs last longer

## 2.5.1

- A tutorial: a tip the first time each thing happens (X goes on, B skips)
- SETTINGS > TUTORIAL turns it off, or on again to see every tip once more

## 2.5.0

- Waves add up: every level has its waves, on a timer, dead or not
- The boss of a world waits until every wave of its level is dead
- From world 3 bats and obstacles get more HP and armor, world by world
- Every boss is tougher than the one before; the last one is the hardest

## 2.4.11

- Every music loop plays equally loud: no dips when the flock or the bats change

## 2.4.10

- Fixed: the music of a new game could start too quiet

## 2.4.9

- Achievements pay a fifth of the feathers: upgrades take playing for
- CONTROLS > POWER BUTTON: fire powers with X (DOWN on the keyboard)
- The leaderboards update within a minute or two of a game

## 2.4.8

- Clockwork birds are machines: no poison, bleeding, frost or plague
- Y on a gamepad no longer swaps the grade bars for the XP list
- The game cannot open twice (a second launch closes at once)

## 2.4.7

- The difficulty is chosen at NEW GAME only: a game keeps it to the end
- A lost game can no longer be continued (no CONTINUE after game over)

## 2.4.6

- Fixed: leaving and continuing a game paid its levels again (too many feathers)
- SETTINGS > WIPE SAVE starts the progression over (a backup is kept)

## 2.4.5

- Fixed: swaps took the wrong birds (they now swap the ones you see)
- Fixed: two birds in one lane after an egg; old saves are repaired
- Fixed: a beaten boss came back after loading the game
- No on-screen keyboard at launch on Steam

## 2.4.4

- Fixed: a game ended with EXIT never reached the online leaderboards

## 2.4.3

- Fixed: the music could fall silent for a while (Steam Deck)

## 2.4.2

- Fixed: two birds in one lane after the Exile spell and a swap
- An egg never hatches in a lane a bird already holds

## 2.4.1

- The update check works on the Steam Deck (HTTPS certificates)
- The leaderboards work there too
- A failed update check says why, under the logo
- Crashes are written to ~/.bvb/logs/crash.txt

## 2.4.0

- A new home: news, the leaderboard and your flock at a glance
- FLOCK: set the lane of every starting bird (no upgrade needed)
- Gold is now feathers ❖
- Nothing overflows the menus any more

## 2.3.1

- The version and its update under the logo

## 2.3.0

- Online leaderboards, every game verified by replay
- The merchant brings a brood of birds on ADVENTURE
- The gear climbs from 5 in world 2, no more jump
- A held bounce no longer repeats

## 2.2.4

- Sound effects for every boss
- An app for Intel Macs too

## 2.2.3

- On-screen keyboard for your name at game over
- Cards and pacts are taken with X on a gamepad
- Fixed unlocks: formation, opening card, the merchant
- The game updates itself from the title menu
