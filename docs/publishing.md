# Publishing BVB

All the work is on `main` (trunk based); a release is a git tag on a commit of it, never a
branch. Three channels (`src/core/channel.py`), each an app of its own: its icon
(`tools/make_channel_icons.py`), its name (BVB Canary, BVB Beta, BVB), its folder of saves
(`~/.bvb-canary`, `~/.bvb-beta`, `~/.bvb`), its leaderboards (prefixed `canary-`, `beta-`) and
its updates. Canary and beta builds show their channel next to the version on the title.

| Channel | Version (tag) | Made | Kept |
|---|---|---|---|
| canary | `v2.7.6.dev<N>`, N the commits of main | by the Canary workflow (`canary.yml`) after every green CI run on main | the newest |
| beta | `v2.7.6b1`, `b2`... | push the tag on a commit of main | the newest (and the rollout's) |
| release | `v2.7.6` | push the tag on the beta's commit | the 3 newest (and the rollout's) |

```bash
git tag v2.7.6b1 <commit> && git push origin v2.7.6b1
```

The version comes from the tag, never from the code: the build writes it into
`src/__init__.py` (`tools/set_version.py`), and the verifier does the same in the checkout of
the tag it replays a game with. The code on main carries the next release as a canary
(`__version__ = "2.7.7.dev0"`): after a release, raise it to the next one (`2.7.8.dev0`).
`.github/workflows/release.yml` can also be run by hand with a version (and "publish").
Old releases are deleted by its job `prune`; their git tags stay (the verifier needs them).

Every release builds the game and publishes it:

| Where | What | How |
|---|---|---|
| GitHub release | binaries for Linux, macOS, Windows, the Steam Linux build, the pip package | always (canary and beta: a pre-release, never "latest") |
| PyPI | `pip install birds-vs-bats`, the `bvb` command | release only, when its rollout reaches 100%; trusted publishing (no token) |
| itch.io | channels `linux` (also the Steam Deck), `mac` (Apple Silicon), `mac-intel`, `windows` | release only, when its rollout reaches 100%; butler, with an API key |

The release notes are the version's section of CHANGELOG.md, else its release's: every canary
and beta of 2.7.6 adds its lines under `## 2.7.6`.

## Feature flags

Every new feature ships behind a flag (`src/core/features.py`): `features.on('name')` in the
code, and its value per channel in the `features` section of config.yml:

```yaml
features:
  new_thing: {canary: true, beta: false, release: false}
```

Code behind a flag that is off changes nothing, so the flags are not part of the rules:
REPLAY_VERSION is the game with every flag off, and adding a flag never raises it. A flag with
numbers of its own keeps them in the config section named after it (`FLAG_SECTIONS` in
`src/engine/replays.py`, e.g. `christmas`), also outside the rules. What a flag that is on
changes goes into the season of that channel instead (`tools/set_flags.py`, `season_key`: the
rules version, the flags on and their sections): turning a flag on in the canary opens a canary
season, and beta and release keep theirs. A recording keeps the flags resolved for the channel it was played in
(`src/engine/recorder.py`), so a replay and the verifier play it as it was played, in any
channel. Before every beta or release the flags' states and the rollout plan are listed and
agreed first.

A build takes its flags from the site only (`tools/set_flags.py`), never from config.yml: a new
flag is added on the site (tab Feature) before the commit that should build with it, or that
build ships with it off (and its version keeps those flags: a new commit is needed).

## Seasons

The leaderboards are per season, mode and difficulty: `boards/<channel prefix>s<N>-[<mode>-]<difficulty>`
(no more week, month, all time). A season is a set of rules (REPLAY_VERSION) and of flags on:
every build gets its number when it is made (`tools/set_flags.py`):

1. the flags: those planned for its version on the site (`versions/<version>.flags`), else each
   feature's default for its channel (`features/<name>`);
2. the season: the channel's latest season when the rules and the flags on are the same, else
   the next one (`seasons/<channel>-<N>`);
3. both go into the build as `src/build_info.py` (never in the repository), and into
   `versions/<version>` when it is published: the verifier replays a game with its version's
   flags and puts it on its season's leaderboard.

Games of builds without a season (up to 2.7.6, the sources) go on the old leaderboards. The pip
source package (sdist) has no `src/build_info.py`: only the wheel plays its season.

## The site

`web/` on GitHub Pages (workflow Site): the leaderboards of every season for everyone; with
Google sign-in, for the admins (`admins/<uid>`, set by the workflow Online, action admins, from
the secret `ADMIN_EMAILS`), the features and their flags, the versions (plan one: which flags
on; publish a beta or a release) and the rollouts (percent, really installed, give to all,
forced revert). The Roadmap tab is a kanban of what comes next (`roadmap/<id>`): Idee,
Proposte, Approvate, In sviluppo, In beta, Rilasciate, Da pulire. A card in "In sviluppo" with a flag
name can create that feature; a card with a target version moves to "In beta" when a beta of it is
published and to "Rilasciate" when its release reaches 100%; the version planner lists the cards of
the version and turns their flags on. Installed for real: each build from 2.7.7 with ONLINE on writes, at every start,
`installs/<its anonymous uid>` = its version and channel. The buttons that start workflows go
through the Cloudflare Worker (`cloudflare/verifier-worker.js`, POST /admin/dispatch), which
lets through only an admin's token.

Once: Pages on (Settings > Pages > Source: GitHub Actions); the repository variable
`WORKER_URL` (the Worker's address); the Worker redeployed with this code; in Firebase
Authentication, the Google provider on and `onheiron.github.io` among the authorized domains;
the secret `ADMIN_EMAILS`, then (after signing in once on the site) the workflow Online with
action admins.

## Gradual rollout, A/B tests, rollback

A beta or a release reaches its players by the Firestore document `rollout/<channel>`
(`{version, percent, previous}`; anyone reads it, only the service account writes it). At the
title every beta or release build reads it (`src/services/updater.py`): its bucket (0-99,
from its random client id, the same for every rollout of the channel) below `percent` → it
updates to `version`, else to `previous`, older or newer.

- Release workflow: a beta or a release is published with "percent" (0 by default: nobody
  gets it yet). A release is never made GitHub's "latest" at once.
- Rollout workflow (`rollout.yml`, by hand: channel, version, percent, previous): raise it,
  10 → 50 → 100. A release at 100% becomes GitHub's "latest" and goes to PyPI and itch.io
  (the Release workflow with "promote": it uploads the files of the GitHub release, it builds
  nothing).
- A/B test: two versions live at once, split by `percent`; analytics records each player's
  version.
- Rollback: the Rollout workflow with the old version at 100.
- `python tools/rollout.py show beta` prints the document.

Limits: canary builds take the newest canary, without rollout. Builds older than 2.7.7 do not
read the document (a release follows GitHub's "latest", a beta the newest beta), and no build
is ever sent back below 2.7.7. The prune job keeps the versions a rollout document names.

## The cycle of a release

1. 2.8.8 is the baseline: on itch.io and PyPI, its flags as they are.
2. 2.8.9 is published with its new flags on for `release` in config.yml, at 0%; the Rollout
   workflow raises it (10 → 50 → 100): the players inside the percent have 2.8.9, the others
   stay on 2.8.8.
3. At 100% everyone has 2.8.9 by the in-game updater, and 2.8.9 goes to itch.io and PyPI.
4. In a later version the flags of 2.8.9 are taken out of the code (the feature simply is
   there). A published tag cannot change: the cleanup is always a new version. Taking a flag
   out of config.yml changes the rules (REPLAY_VERSION, new leaderboards): do it with a version
   that changes the rules anyway.

## PyPI, once

The project `birds-vs-bats` on pypi.org must trust this workflow:

1. pypi.org → your projects → **birds-vs-bats** → **Manage** → **Publishing**
   → **Add a new publisher** (GitHub):
   - owner `Onheiron`, repository `PY-birds-vs-bats`,
   - workflow `release.yml`, environment `pypi`.
2. On GitHub: repository → Settings → **Environments** → **New environment**
   `pypi` (no secret needed; you may require your approval before it runs).

No token is stored anywhere: PyPI checks that the upload comes from that
workflow. Instead, a PyPI API token scoped to the project can be saved as the
repository secret `PYPI_API_TOKEN` (Settings → Secrets and variables →
Actions); the release uses it when it is there.

The pip package (`pyproject.toml`) installs one package, `birds_vs_bats`:
a launcher (`packaging/pip/birds_vs_bats/`) and the game laid out as in the
repository (`src/`, `game.py`, the configuration files, `media/music` and
`media/fonts`). `bvb` runs it. To try it locally:

```bash
python3 -m build
```

```bash
pip install dist/birds_vs_bats-*.whl
```

## itch.io, once

1. Create the game on itch.io (Dashboard → **Create new project**): kind
   *Downloadable*, pricing *No payments* or *Donate* ("pay what you want",
   0 € minimum). Its address is `https://<user>.itch.io/<game>`.
2. Make a butler API key: itch.io → Settings → **API keys** → *Generate new
   API key*.
3. On GitHub: repository → Settings → **Secrets and variables** → Actions:
   - secret `BUTLER_API_KEY`: the key;
   - variable `ITCH_GAME`: `<user>/<game>` (for example `onheiron/birds-vs-bats`).

To push the builds of a release already published (the first time, or again),
run the workflow **itch.io** (Actions → itch.io → Run workflow). From the next
release on, the builds are pushed to the channels `linux`, `mac`
and `windows`; itch.io tags them by platform from the channel name. The itch
app installs them and updates them by itself; on the Steam Deck, add the
installed `BVB` to Steam as a non-Steam game once.

Without `ITCH_GAME` the itch.io step is skipped.

## Updates of the downloaded builds

The desktop builds and the Steam Linux build update themselves
(`src/services/updater.py`): at the title they ask GitHub for the newest build of their
channel (a release build: the latest release; a canary or beta: the newest pre-release of its
channel; an alpha build, before the canary: the canary); when it is newer, UPDATE in the title menu downloads the build of the
same kind (the `BUILD` file the specs write into the bundle), checks it against
the release's `SHA256SUMS.txt`, swaps it in and RESTART starts it. So the asset
names of the release (`BVB-<version>-<kind>.tar.gz` / `.zip`) must not change.
It is off from the sources and pip, when Steam installed the game, and with
`BVB_NO_UPDATE` set.
