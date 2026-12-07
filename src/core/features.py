"""Feature flags: new code that ships switched off, then on channel by channel.

A flag is a key of the ``features`` section of config.yml, on or off for each channel
(src/core/channel.py):

    features:
      new_boss_ai: {canary: true, beta: false, release: false}

or one value for all of them (``new_boss_ai: true``). A flag missing from the section is off.
The section is part of the rules (src/engine/replays.py): turning a flag on or off in a channel
changes what a game does, so it raises REPLAY_VERSION, and every recording keeps the
configuration it was played with. A flag is removed, with the code it guarded, once it is on
everywhere.
"""

from src.core import channel, constants


def on(name, version=None):
    """Is the flag ``name`` on for this build's channel (or the channel of ``version``)?"""
    value = getattr(constants.features, name, False)
    if isinstance(value, dict):
        return bool(value.get(_channel(version), False))
    if hasattr(value, '__dict__'):  # a mapping read as a namespace
        return bool(getattr(value, _channel(version), False))
    return bool(value)


def resolved(version=None):
    """{flag: on} for this build's channel: what a recording keeps (src/engine/recorder.py), so
    that a replay or the verifier plays it with the flags it was played with, whatever the
    channel of the build replaying it."""
    return {name: on(name, version) for name in vars(constants.features)}


def table(config):
    """{flag: {channel: on}} of a configuration mapping (the release notes list it)."""
    out = {}
    for name, value in (config.get('features') or {}).items():
        if isinstance(value, dict):
            out[name] = {ch: bool(value.get(ch, False)) for ch in (channel.CANARY, channel.BETA, channel.RELEASE)}
        else:
            out[name] = dict.fromkeys((channel.CANARY, channel.BETA, channel.RELEASE), bool(value))
    return out


def _channel(version):
    name = channel.of(version) if version else channel.of()
    return channel.CANARY if name == channel.ALPHA else name
