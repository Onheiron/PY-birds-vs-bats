# Privacy

Birds vs Bats sends data over the network only if you answer **PLAY ONLINE** to the
question at the first start (or turn on SETTINGS > ONLINE later). With PLAY OFFLINE,
or with ONLINE off, nothing is sent at all: no leaderboards, no statistics.

## What is sent, and why

**Finished games, for the online leaderboards.** When a game ends, its recording is
sent: the game's seed, settings and difficulty, the upgrades you had, and every key
you pressed with its timing. A server replays it to check the score before putting it
on the leaderboards, with the name you typed at the game over (any name you like).
The recording is linked to an anonymous account made for this computer
(a random id, Firebase anonymous authentication): no email, no password.
Verified recordings may be published with the leaderboards' archive.

**Play statistics, to make the game better.** What happens in a run: it started
(difficulty), each level reached and a summary of it (swaps, eggs dropped, taken and
lost, birds added and lost, bats killed, the hits a bat took and how long it lived, the
bats' abilities, powers, cards, gear, seconds, lives), the birds added, the cards and
pacts taken, the bosses reached (and how many bats were left before them) and beaten, the top gear, how the
run ended (level, score, minutes), the tutorial skipped. Each carries a random id made on this computer (not the
leaderboards' account), the game's version and the kind of build (Windows, macOS,
Linux, Steam Deck, pip). They go to Google Analytics 4, which also sees the address
they come from, as any website does.

Nothing else is sent: no name, no email, no files, no information about your
computer beyond the build kind.

## Where it is kept

- Recordings and leaderboards: Google Firebase (Firestore), and the verified
  recordings as files on the game's GitHub releases.
- Statistics: Google Analytics 4, kept for the period its settings allow (at most
  14 months).

## Turning it off, deleting it

- Turn it off at any time: SETTINGS > ONLINE.
- The ids live in `~/.bvb/account.json` (leaderboards) and `~/.bvb/analytics.json`
  (statistics): delete them and the game makes new ones, with no link to the old.
- To have your leaderboard entries and recordings removed, open an issue on the
  game's GitHub page with your player name and the dates of your games.
