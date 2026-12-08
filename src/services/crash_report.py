"""Crash reports, sent to Sentry (https://sentry.io, the project birdsvsbats/birds-vs-bats).

Every player's crashes are sent, whatever the ONLINE choice (docs/privacy.md): an error
that reaches the top of the game (or of one of its threads) is sent with its stack trace,
the version, the channel and the operating system. Nothing personal: no computer name,
no user or IP address, no variables of the code, and the home folder is cut out of the
file paths. No play statistics either (those are analytics.py, with the player's consent).

The DSN is written into the downloadable builds by the release workflow (the GitHub
secret SENTRY_DSN, as src/services/build_secrets.py, never in the repository). Without
it, or without the sentry-sdk package, nothing is sent. The simulator, the bot and the
tests never send anything (``online.disabled``).
"""

import os

PROJECT = 'birds-vs-bats'
_started = {'on': False}


def dsn():
    try:
        from src.services import build_secrets
    except ImportError:
        return None
    return getattr(build_secrets, 'SENTRY_DSN', None) or None


def enabled():
    from src.services import online

    return not online.disabled and bool(dsn())


def _home_out(text):
    home = os.path.expanduser('~')
    if isinstance(text, str) and home and home != os.sep:
        return text.replace(home, '~')
    return text


def scrub(event, _hint=None):
    """The home folder (it holds the player's user name) out of every file path."""
    for exception in (event.get('exception') or {}).get('values') or []:
        for frame in (exception.get('stacktrace') or {}).get('frames') or []:
            for key in ('abs_path', 'filename'):
                if key in frame:
                    frame[key] = _home_out(frame[key])
    for thread in (event.get('threads') or {}).get('values') or []:
        for frame in (thread.get('stacktrace') or {}).get('frames') or []:
            for key in ('abs_path', 'filename'):
                if key in frame:
                    frame[key] = _home_out(frame[key])
    event.pop('server_name', None)
    return event


def start():
    """Start sending crash reports (once; quietly nothing when it cannot)."""
    if _started['on'] or not enabled():
        return False
    try:
        import sentry_sdk
    except ImportError:
        return False
    from src import __version__
    from src.core import channel

    sentry_sdk.init(
        dsn=dsn(),
        release=f'{PROJECT}@{__version__}',
        environment=channel.of(),
        server_name='bvb',  # not the computer's name
        data_collection={'user_info': False, 'stack_frame_variables': False},
        auto_session_tracking=False,  # crashes only, no count of games
        ignore_errors=[KeyboardInterrupt],
        before_send=scrub,
    )
    _started['on'] = True
    return True
