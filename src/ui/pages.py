"""Text pages of the Birdpedia: guide, discovered birds and bats, biomes."""

from src import i18n
from src.core import state
from src.i18n import tr


def _right(text, cells):
    """``text`` right-aligned in ``cells`` cells."""
    text = i18n.clip(text, cells)
    return ' ' * (cells - i18n.width(text)) + text


def page(content_type):
    """Title and lines of a text page; undiscovered entries are hidden."""
    discovered_birds = state.discovery.birds
    discovered_bats = state.discovery.bats
    discovered_obstacles = state.discovery.obstacles

    # Bird entries with discovery check
    BIRD_ENTRIES = [
        ('YELLOW', "\x1b[93m", 'YELLOW', 'Bounces falling neighbours'),
        ('RED', "\x1b[91m", 'RED', 'Fires a shot up its lane'),
        ('BLUE', "\x1b[94m", 'BLUE', 'Sprints: faster, harder hits'),
        ('PURPLE', "\x1b[95m", 'PURPLE', 'Hold to charge a big shot'),
        ('PATCHWORK', "\x1b[38;5;213m", 'PATCHWORK', 'Best stats of its neighbours'),
        ('CLOCKWORK', "\x1b[38;5;130m", 'CLOCKWORK', 'Wind it up: bounces by itself'),
        ('COOKIE', "\x1b[38;5;215m", 'COOKIE', 'Drops XP crumbs for others'),
        ('STEALTH', "\x1b[90m", 'STEALTH', 'Passes through; solid on cue'),
        ('TWISTER', "\x1b[96m", 'TWISTER', 'Tailwind on three lanes'),
        ('FROSTY', "\x1b[38;5;153m", 'FROSTY', 'Freezes what it hits'),
        ('POISON', "\x1b[38;5;112m", 'POISON', 'Poisons what it hits'),
        ('BERSERK', "\x1b[38;5;160m", 'BERSERK', 'Makes what it hits bleed'),
        ('ROCK', "\x1b[38;5;245m", 'ROCK', 'Loads inertia, falls in steps'),
        ('DINOSAUR', "\x1b[32m", 'DINOSAUR', 'Many presses to bounce'),
        ('GLITCH', "\x1b[38;5;51m", 'GLITCH', 'Unpredictable'),
        ('RAINBOW', "\x1b[38;5;201m", 'RAINBOW', 'Wraps from floor to ceiling'),
        ('WHITE', "\x1b[97m", 'WHITE', 'Blue evolved: powers 5 lanes'),
        ('ORANGE', "\x1b[38;5;208m", 'PHOENIX', 'Red evolved: one-hit kills'),
        ('GOLD', "\x1b[33m", 'GOLD', 'Yellow evolved: score, prestige'),
        ('ZOMBIE', "\x1b[38;5;65m", 'ZOMBIE', 'Bitten: scores nothing'),
    ]

    # Bat entries with discovery check
    BAT_ENTRIES = [
        ('BASIC', ["BASIC BAT", "  Standard flying enemy.", "  Scares birds on contact.", ""]),
        ('FAST', ["FAST BAT", "  Moves quickly across lanes.", "  Harder to avoid.", ""]),
        ('DIVE', ["DIVE BAT", "  Dives down at birds.", "  Very dangerous!", ""]),
        ('BOSS', ["BOSS BAT", "  Huge and powerful!", "  Requires many hits.", ""]),
    ]

    # Build dynamic bird list
    def get_bird_lines():
        lines = []
        discovered_count = 0
        for name, color, label, text in BIRD_ENTRIES:
            if name in discovered_birds:
                lines.append(f"{color}{tr(label)}\x1b[0m - {tr(text)}")
                discovered_count += 1
            else:
                lines.append("\x1b[90m??? - ???\x1b[0m")
        lines.append("")
        lines.append(f"Discovered: {discovered_count}/{len(BIRD_ENTRIES)}")
        return lines

    # Build dynamic bat list
    def get_bat_lines():
        lines = []
        discovered_count = 0
        for name, entry_lines in BAT_ENTRIES:
            if name in discovered_bats:
                lines.extend(entry_lines)
                discovered_count += 1
            else:
                lines.extend(["\x1b[90m??? BAT\x1b[0m", "  ???", "  ???", ""])
        lines.append(f"Discovered: {discovered_count}/{len(BAT_ENTRIES)}")
        return lines

    # Content definitions
    CONTENT = {
        'howto': {
            'title': 'HOW TO PLAY',
            'lines': [
                "Guide your birds to the finish line at the top of the screen!",
                "",
                "Birds bounce between the start and finish lines automatically.",
                "",
                "Press {bounce} when a bird is falling to bounce it back up.",
                "",
                "Press {bounce} when a bird is rising to activate its special power!",
                "",
                "Collect loot for score & XP.",
                "Avoid obstacles and enemies.",
                "",
                "Don't let birds fall off the bottom - you'll lose a life!",
            ],
        },
        'commands': {
            'title': 'COMMANDS',
            'lines': [
                "MOVEMENT:",
                "  {move} - Move cursor",
                "  {bounce} - Bounce / Power",
                "",
                "SELECTION:",
                "  {swap} - Start/Execute swap",
                "  {formation} - Back in formation",
                "    (PAUSE > FORMATION)",
                "",
                "GAME:",
                "  {pause} - Pause game",
                "  {xp} - Toggle XP overlay",
                "Music and sounds: SETTINGS > SOUND.",
                "",
                "Keys can be rebound, and the button labels chosen, in SETTINGS > CONTROLS.",
            ],
        },
        'obstacles': {
            'title': 'OBSTACLES',
            'lines': [
                "TREE - Blocks bird movement." if 'TREE' in discovered_obstacles else "\x1b[90m??? - ???\x1b[0m",
                "  Birds bounce off trees." if 'TREE' in discovered_obstacles else "",
                "",
                "ROCK - Stuns birds on contact." if 'ROCK' in discovered_obstacles else "\x1b[90m??? - ???\x1b[0m",
                "  Stunned birds can't bounce." if 'ROCK' in discovered_obstacles else "",
                "",
                "CLOUD - Slows bird speed." if 'CLOUD' in discovered_obstacles else "\x1b[90m??? - ???\x1b[0m",
                "  Temporary speed reduction." if 'CLOUD' in discovered_obstacles else "",
                "",
                "BARRIER - Right panel hazard." if 'BARRIER' in discovered_obstacles else "\x1b[90m??? - ???\x1b[0m",
                "  Destroys loot on contact." if 'BARRIER' in discovered_obstacles else "",
                "",
                f"Discovered: {len(discovered_obstacles)}/4",
            ],
        },
        'enemies': {
            'title': 'ENEMIES',
            'lines': [
                "BAT - Flying enemy.",
                "  Scares birds on contact!",
                "  Scared birds fall faster and cannot be bounced.",
                "",
                "RED projectiles can destroy bats for bonus points.",
                "",
                "BLUE birds near YELLOW birds can be cured of fear when the yellow bird bounces.",
                "",
                "More enemies appear at higher speed levels.",
            ],
        },
        'birds': {'title': 'BIRD-DEX', 'lines': get_bird_lines()},
        'bats': {'title': 'BAT-DEX', 'lines': get_bat_lines()},
        'biomes': {
            'title': 'BIOMES',
            'lines': [
                "WINDY WOODS (1-1 to 1-3)",
                "  Dense conifer forest.",
                "  Gentle start, basic obstacles.",
                "",
                "THE BORDERS (2-1 to 2-3)",
                "  Open plains, deciduous trees.",
                "  More space, faster foes.",
                "",
                "ROTTEN MARSHES (3-1 to 3-3)",
                "  Swampy wetlands, reeds.",
                "  Watch for murky waters!",
                "",
                "THE DARK SWAMP (4-1 to 4-3)",
                "  Deep dark swamp, twisted trees.",
                "  Visibility reduced, danger rises.",
                "",
                "THE VOID CAVE (5-1 to 5-3)",
                "  Underground cavern, stalactites.",
                "  No light, maximum peril!",
                "",
                "MOUNTAIN RANGE (6-1 to 6-3)",
                "  High peaks, thin air.",
                "  Cloud banks obscure vision!",
            ],
        },
    }

    if content_type.startswith('achievements_'):
        return achievement_page(content_type)
    if content_type == 'feathers':
        return feathers_page()
    if content_type == 'flock_birds':
        return flock_birds_page()
    if content_type == 'flock_mastery':
        return flock_mastery_page()
    if content_type == 'flock_cursors':
        return flock_cursors_page()
    if content_type == 'board_challenge':
        return challenge_board_page()
    if content_type == 'board_season_challenge':
        return challenge_board_page('season')
    if content_type == 'board_season':
        return leaderboard_page()
    if content_type.startswith('flock_'):
        from src.ui import flock_pages

        if content_type == 'flock_stats':
            return flock_pages.flock_page()
        return flock_pages.bird_page(int(content_type.rsplit('_', 1)[1]))
    return CONTENT.get(content_type, {'title': 'UNKNOWN', 'lines': []})


# Achievements shown per page
ACHIEVEMENTS_PER_PAGE = 11


def _achievement_groups():
    """group -> [(id, entry)] of the global achievements, in the config's order."""
    from src.engine import meta

    groups = {}
    for aid, entry in meta.global_achievements().items():
        entry = entry if isinstance(entry, dict) else vars(entry)
        groups.setdefault(str(entry.get('group', 'Other')), []).append((aid, entry))
    return groups


def achievement_pages():
    """Content ids of the achievement pages: achievements_<group index>_<page>."""
    out = []
    for index, entries in enumerate(_achievement_groups().values()):
        count = (len(entries) + ACHIEVEMENTS_PER_PAGE - 1) // ACHIEVEMENTS_PER_PAGE
        out += [f'achievements_{index}_{n}' for n in range(count)]
    return out


def achievement_page_label(content_type):
    """The menu label of a page: the group's name (and its page number when it has more)."""
    _prefix, index, number = content_type.split('_')
    name, entries = list(_achievement_groups().items())[int(index)]
    done = set((state.meta.profile or {}).get('achievements', []))
    got = sum(aid in done for aid, _entry in entries)
    pages = (len(entries) + ACHIEVEMENTS_PER_PAGE - 1) // ACHIEVEMENTS_PER_PAGE
    suffix = f' {int(number) + 1}' if pages > 1 else ''
    return f'{name.upper()}{suffix}', f'{got}/{len(entries)}'


def achievement_page(content_type):
    """One page of a group: ✓ for the ones already reached, the gold of each (paid once)."""
    _prefix, index, number = content_type.split('_')
    name, entries = list(_achievement_groups().items())[int(index)]
    page = entries[int(number) * ACHIEVEMENTS_PER_PAGE :][:ACHIEVEMENTS_PER_PAGE]
    done = set((state.meta.profile or {}).get('achievements', []))
    lines = ['Paid once, the first time.', '']
    for aid, entry in page:
        mark = '✓' if aid in done else ' '
        gold = f"{entry.get('gold', 0)}❖"
        lines.append(i18n.clip(f"{mark}{gold:>5} {tr(str(entry.get('desc', aid)))}", 36))
    pages = (len(entries) + ACHIEVEMENTS_PER_PAGE - 1) // ACHIEVEMENTS_PER_PAGE
    more = f' {int(number) + 1}/{pages}' if pages > 1 else ''
    return {'title': f'{name.upper()}{more}', 'lines': lines}


def leaderboard_page():
    """This season's online leaderboard of the difficulty chosen at NEW GAME (src/services/online.py)."""
    from src.core import season
    from src.engine import menus
    from src.engine.menus import DIFFICULTY_NAMES
    from src.services import online

    difficulty = DIFFICULTY_NAMES[state.settings.difficulty]
    mode = menus.board_mode()
    title = f'{season.label()} · {difficulty}' + (f' · {mode.upper()}' if mode != 'normal' else '')
    entries = online.board(mode=mode)
    if entries == 'offline':
        lines = ['Offline: the leaderboards could not', 'be read.', '', 'SETTINGS > ONLINE turns them on.']
    elif entries is None:
        lines = ['Loading...']
    elif not entries:
        lines = ['Nobody yet: be the first!', '', 'Finished games appear here once', 'verified (a few minutes).']
    else:
        mine = (online.account() or {}).get('uid')
        lines = [f"{'#':>3} {i18n.pad(tr('NAME'), 14)}{_right(tr('SCORE'), 10)} {tr('LV')}"]
        for rank, entry in enumerate(entries[:15], 1):
            mark = '>' if entry.get('uid') == mine else ' '
            name = str(entry.get('name', '?'))[:13]
            lines.append(f"{mark}{rank:>2} {name:<14}{int(entry.get('score', 0)):>10,} {entry.get('level', '')}")
    return {'title': title, 'lines': lines}


def challenge_board_page(which='current'):
    """The leaderboard of the weekly challenge (``which='season'``: of the seasonal one)."""
    from src.engine import challenge
    from src.services import online

    current = challenge.current(which)
    if not isinstance(current, dict):
        title = 'WEEKLY CHALLENGE' if which == 'current' else "SANTA'S FLOCK"
        return {'title': title, 'lines': ['No challenge now (SETTINGS > ONLINE).']}
    entries = online.challenge_board(current['id'])
    title = f"{str(current.get('title', '')).upper()} · {current['id']}"
    return {'title': title, 'lines': _board_lines(entries)}


def _board_lines(entries):
    from src.services import online

    if entries == 'offline':
        return ['Offline: the leaderboards could not', 'be read.', '', 'SETTINGS > ONLINE turns them on.']
    if entries is None:
        return ['Loading...']
    if not entries:
        return ['Nobody yet: be the first!', '', 'Finished games appear here once', 'verified (a few minutes).']
    mine = (online.account() or {}).get('uid')
    lines = [f"{'#':>3} {i18n.pad(tr('NAME'), 14)}{_right(tr('SCORE'), 10)} {tr('LV')}"]
    for rank, entry in enumerate(entries[:15], 1):
        mark = '>' if entry.get('uid') == mine else ' '
        name = str(entry.get('name', '?'))[:13]
        lines.append(f"{mark}{rank:>2} {name:<14}{int(entry.get('score', 0)):>10,} {entry.get('level', '')}")
    return lines


def feathers_page():
    """TITLE > FLOCK > FEATHERS: what there is to spend, what the last run paid and why."""
    from src.engine import meta

    prof = state.meta.profile or meta.new_profile()
    cfg = meta._as_dict(meta._cfg('run_reward'))
    lines = [f"{prof.get('gold', 0)} ❖ to spend", f"{prof.get('gold_earned', 0)} ❖ earned in all", '']
    last = prof.get('last_run')
    if last:
        lines += [
            f"{i18n.pad(tr('LAST RUN'), 22)}+{last['reward']} ❖",
            f"  level {last['level']} × {cfg.get('per_level', 1)}",
            f"  {last['bosses']} boss{'es' if last['bosses'] != 1 else ''} × {cfg.get('per_boss', 4)}",
            f"  {last['bats']} bats ÷ {cfg.get('bats_per_gold', 25)}",
            f"  difficulty ×{last['difficulty']:g}  digger ×{last['digger']:g}",
        ]
        if last.get('spent'):
            lines.append(f"  merchant −{last['spent']}")
    else:
        lines.append('No run finished yet.')
    total = sum(meta._as_dict(e).get('gold', 0) for e in meta.global_achievements().values())
    done = set(prof.get('achievements', []))
    got = sum(meta._as_dict(e).get('gold', 0) for aid, e in meta.global_achievements().items() if aid in done)
    lines += ['', f'Achievements: {got} of {total} ❖']
    return {'title': 'FEATHERS ❖', 'lines': lines}


def flock_birds_page():
    """TITLE > FLOCK > BIRDS: the bird types discovered."""
    from src.entities.bird_types import BirdType

    names = sorted(n for n in dir(BirdType) if n.isupper())
    known = set(state.discovery.birds)
    found = [n for n in names if getattr(BirdType, n) in known]
    lines = [f'{len(found)}/{len(names)} discovered', '']
    for i in range(0, len(names), 3):
        row = names[i : i + 3]
        lines.append('  '.join(i18n.pad(tr(n.title()) if n in found else '???', 10) for n in row).rstrip())
    return {'title': 'BIRDS', 'lines': lines}


def flock_mastery_page():
    """TITLE > FLOCK > MASTERY: the goal of every special bird, to start a run with it."""
    from src.engine import mastery, meta

    lim = mastery.limits()
    lines = [
        'Mastered birds may be starting birds (FORMATIONS > START):',
        f"any common or uncommon, {lim['rare']} rare at most, one epic or rarer.",
    ]
    prof = meta.profile() or {}
    counters = meta.lifetime_with_run() if meta.profile() is not None else {}
    for name, goal in mastery.goals().items():
        have, need = mastery.progress(name, counters)
        if goal.get('in_a_run'):  # the best run so far
            key = mastery.counter(name)
            have = max(prof.get('lifetime', {}).get(key, 0), (state.meta.run or {}).get(key, 0))
        status = tr('mastered') if mastery.mastered(name) else f'{min(have, need)}/{need}'
        lines += ['', f"{tr(name.title())} ({tr(str(goal.get('rarity', '')))}): {status}", mastery.describe(name)]
    return {'title': 'MASTERY', 'lines': lines}


def flock_cursors_page():
    """TITLE > FLOCK > CURSOR (ENTER): every special cursor, what it does, what it bans, its unlock."""
    from src.engine import cursors

    lines = [
        'LEFT / RIGHT on CURSOR picks the cursor of your next runs.',
        'Not in co-op or weekly challenges. Same leaderboards for all.',
    ]
    for name, entry in cursors.catalog().items():
        status = tr('unlocked') if cursors.unlocked(name) else tr('locked')
        lines += ['', f'{i18n.tr(name.title())}: {status}', str(entry.get('desc', ''))]
        bans = cursors.bans_of(name)
        banned = [cursors.card_name(c) for c in bans.get('cards', []) or []]
        banned += [str(b).title() for b in bans.get('birds', []) or []]
        if bans.get('phoenix'):
            banned.append('Phoenix')
        if banned:
            lines.append('Not with: ' + ', '.join(i18n.tr(b) for b in banned))
        mult = float(entry.get('score_mult', 1.0))
        if mult != 1.0:
            lines.append(f'Score x{mult:g}')
        if not cursors.unlocked(name):
            lines.append('Unlock: ' + i18n.tr(str(entry.get('unlock_desc', ''))))
    return {'title': 'CURSOR', 'lines': lines}
