# Online leaderboards

Free, with no server of our own: Firebase on the free plan (Auth and Firestore,
no Cloud Functions) and a GitHub Actions workflow that verifies the games.

## How it works

1. **Account** (`src/services/online.py`): the first time, the game signs in
   to Firebase Auth anonymously with the project's public web key (`online`
   in config.yml) and keeps the refresh token in `~/.bvb/account.json`. No
   password, no e-mail; the identity belongs to that computer.
2. **Sending a game**: at game over, the game's recording (seed, version,
   settings, every key; `src/engine/recorder.py`) is sent to Firestore as a
   *submission*, its bytes in `parts` of at most 700 KB, with the score and
   level the player reached and the name typed at game over.
3. **Verification** (`tools/verify_runs.py`, `.github/workflows/online.yml`,
   within two minutes, started by a Cloudflare Worker): each new submission is replayed with the code of its
   version (the git tag `v<version>`) and the official configuration. Only
   when the replay ends with the same level and score does the game enter the
   leaderboards; the submission is marked verified or rejected (with why).
4. **Leaderboards**: `boards/r<rules>-<period>-<difficulty>` documents (`all`,
   `month-YYYY-MM`, `week-YYYY-Www`), each with the best run of each player,
   the best 100. `<rules>` is the rules version of the game (`REPLAY_VERSION` in
   src/engine/replays.py, saved in each recording): games played with other rules never
   share a leaderboard, and a player's game goes to the new one once played with new rules.
   The rules version rises when the code changes what a game does, and when the rules in
   the configuration change (config.yml and the difficulty files, all but the sections in
   `NOT_RULES`; tests/test_replays.py checks their fingerprint). TITLE > LEADERBOARDS shows them for the difficulty chosen.

The Firestore rules (`firestore.rules`) let a player only add their own
submissions and parts and set their own name; the leaderboards are read-only
for everyone and written by the verifier with the service account (the
secret `FIREBASE_SERVICE_ACCOUNT`, never in the game).

SETTINGS > ONLINE turns it off: nothing is sent or read. Bot games, the
simulator and the tests never go online (`BVB_OFFLINE`).

## The verified games, and the 'top' bot

Every verified game is kept: the verifier uploads its recording to the
GitHub pre-release `recordings-YYYY-Www` of its week (public, never the
"latest" release the updater looks at), named
`<difficulty>-<score>-<id>.json.gz`. A recording holds the seed, the version,
the settings, the upgrades and every key with its time: no personal data
besides the name typed at game over.

Every Monday `.github/workflows/community-bot.yml` runs
`tools/fit_community.py`: it downloads the best 12 ADVENTURE games of the last
4 weeks, measures them with the code of their version (`tools/fit_bot.py`) and
commits `src/sim/top_profile.json`. The bot profile **top** plays like them:

```bash
python3 game.py --bot top
```

```bash
python3 tools/simulate.py --bot top
```

## Maintenance

Actions → Online → Run workflow (Actions → Community bot → Run workflow fits
the top bot now):

- `verify`: verify now (a Cloudflare Worker starts it when a game waits, see below; also hourly);
- `rules`: deploy `firestore.rules`;
- `wipe`: delete every document (a fresh start).

## Limits

- The upgrades a game was played with come from the player's profile, which
  is on their computer: a forged profile is not caught (the game itself is).
- Games played with a custom configuration (`--config`) replay differently
  and are rejected.
- Steam (when the game is on the store): its own leaderboards and
  achievements through the Steam API, and the Steam identity checked by the
  verifier with the Publisher Web API key.


## The Cloudflare Worker (starts the verifier)

`cloudflare/verifier-worker.js`, on Cloudflare's free plan, with a Cron Trigger every
2 minutes. It asks Firestore whether a submission is pending (the only query the rules
allow on `submissions`) and, if one is and no verifier run is queued or running, starts
`online.yml`. Its one secret is `GITHUB_TOKEN`: a fine-grained GitHub token for this
repository only, with *Actions: Read and write* (it expires: renew it on GitHub and paste
it in the Worker again). Opening the Worker's URL only says whether a game is waiting.

## Modes, the channels, the weekly challenge

- **ENDLESS** games (src/engine/endless.py) and **weekly challenge** games
  (src/engine/challenge.py) say so in their recordings (`mode`, `challenge`): the verifier
  puts them on leaderboards of their own, `<period>-endless-<difficulty>` and
  `challenge-<week>` (a challenge game only if it was played with that week's seed and
  difficulty).
- **Canary and beta builds** (versions like `2.7.6.dev12` and `2.7.6b1`, src/core/channel.py,
  docs/publishing.md) are published as GitHub pre-releases only (not PyPI, not itch.io; never
  "latest", so release builds never update to them); their games go to leaderboards of their
  own, prefixed `canary-` / `beta-` (before the rules: `canary-r28-week-...`). The alpha builds
  before them (`2.7.5a2`) have `alpha-`.
- **The weekly challenge** is a file a week in `challenges/` (see its README), published to
  `challenges/<week>` and `challenges/current` every Monday by the Challenge workflow.

## REPLAYS: a player's own games

TITLE > REPLAYS lists the games this player sent (a query on `submissions` with their uid:
the rules let a player list only their own) and plays one again on screen
(src/engine/replay_view.py). The recording comes from this computer when it is there
(`~/.bvb/recordings/sent.json` names the file of each game sent), else from the verified
games' archive on GitHub (the pre-release `recordings-YYYY-Www`).

A replay runs the game again with today's code and the configuration it was played with:
balance changes in config.yml do not spoil it, a code change that makes the same keys give
another game does. `REPLAY_VERSION` (src/engine/replays.py) counts those changes; the tests
replay the reference recordings in tests/data/replays at every change and fail when one
ends otherwise: then raise REPLAY_VERSION (with the app version it starts from) and run
`tools/replay_goldens.py`. Games of an older replay version are listed but cannot be watched.

## Consent and play statistics

At the first start the game asks: PLAY ONLINE or PLAY OFFLINE (src/engine/menus.py,
the `consent` screen). Without a yes nothing is sent, leaderboards included;
SETTINGS > ONLINE changes the answer (`settings.data_consent`). With it, a few
anonymous events also go to Google Analytics 4 through the Measurement Protocol
(src/services/analytics.py): app_start, game_start, level_reached, game_end,
tutorial_skipped. The Measurement ID is in config.yml; the API secret is the GitHub
secret GA_API_SECRET, written into the release builds as src/services/build_secrets.py
(ignored by git, never in the source package). What players are told: docs/privacy.md.
