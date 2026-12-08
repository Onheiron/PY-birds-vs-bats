"""The in-game updater: versions, the download's checksum, unpacking and swapping the build."""

import hashlib
import io
import tarfile
import urllib.error
import zipfile

import pytest

from src.services import updater


def test_versions_and_assets():
    assert updater.newer('2.3.0', '2.2.9') and updater.newer('v2.10.0', '2.9.1')
    assert not updater.newer('2.2.3', '2.2.3') and not updater.newer('2.2.0', '2.2.3')
    assert updater.asset_name('2.3.0', 'macos-arm64') == 'BVB-2.3.0-macos-arm64.tar.gz'
    assert updater.asset_name('2.3.0', 'windows-x86_64') == 'BVB-2.3.0-windows-x86_64.zip'


def test_off_outside_a_build(monkeypatch):
    assert updater.build() is None and not updater.enabled()  # from the sources
    monkeypatch.setattr(updater, 'build', lambda: 'steam-linux')
    monkeypatch.setattr(updater, 'installed_by_steam', lambda: False)
    assert updater.enabled()
    monkeypatch.setenv('BVB_NO_UPDATE', '1')
    assert not updater.enabled()


def _tar(path, files):
    with tarfile.open(path, 'w:gz') as t:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mode = 0o755
            t.addfile(info, io.BytesIO(data))


def test_verify_unpack_and_swap(tmp_path):
    archive = tmp_path / 'BVB-9.0.0-linux-x86_64.tar.gz'
    _tar(archive, {'BVB-9.0.0-linux-x86_64/BVB': b'new', 'BVB-9.0.0-linux-x86_64/_internal/x': b'1'})
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    updater.verify(archive, f'{digest}  {archive.name}\n')
    with pytest.raises(ValueError):
        updater.verify(archive, f'{"0" * 64}  {archive.name}\n')
    with pytest.raises(ValueError):
        updater.verify(archive, 'nothing here')

    new_root = updater.unpack(archive, tmp_path / 'new')
    assert (new_root / 'BVB').read_bytes() == b'new'

    root = tmp_path / 'games' / 'BVB'
    (root / '_internal').mkdir(parents=True)
    (root / 'BVB').write_bytes(b'old')
    stage = updater.stage_next_to(new_root, root)
    old = updater.swap(root, stage)
    assert (root / 'BVB').read_bytes() == b'new' and (old / 'BVB').read_bytes() == b'old'


def test_a_macos_app_and_a_windows_zip(tmp_path):
    archive = tmp_path / 'mac.tar.gz'
    _tar(archive, {'BVB-9-macos-arm64/BVB.app/Contents/MacOS/BVB': b'x', 'BVB-9-macos-arm64/README.md': b''})
    assert updater.unpack(archive, tmp_path / 'm').name == 'BVB.app'
    zipped = tmp_path / 'win.zip'
    with zipfile.ZipFile(zipped, 'w') as z:
        z.writestr('BVB-9-windows-x86_64/BVB.exe', b'x')
    assert updater.unpack(zipped, tmp_path / 'w').name == 'BVB-9-windows-x86_64'


def test_an_archive_cannot_write_outside(tmp_path):
    archive = tmp_path / 'evil.tar.gz'
    _tar(archive, {'../outside': b'x'})
    with pytest.raises(ValueError):
        updater.unpack(archive, tmp_path / 'in')


def test_windows_script_and_menu_lines(monkeypatch):
    script = updater.windows_script('C:\\g\\BVB.new-bvb', 'C:\\g\\BVB', 'C:\\g\\BVB\\BVB.exe', 1234)
    assert 'PID eq 1234' in script and 'robocopy' in script and 'BVB.exe' in script
    monkeypatch.setattr(updater, 'status', dict(updater.status))
    assert updater.menu_label() is None
    updater.status.update(version='9.0.0', state='available')
    assert updater.menu_label() == ('UPDATE TO 9.0.0', '')
    updater.status.update(state='downloading', progress=0.42)
    assert updater.menu_label() == ('UPDATING', '42%')
    updater.status.update(state='ready')
    assert updater.menu_label()[0] == 'RESTART (9.0.0)'


def test_the_title_shows_the_version_and_the_update(monkeypatch):
    from src import __version__
    from src.ui.layers import title

    monkeypatch.setattr(updater, 'status', {'version': None, 'state': None, 'progress': 0.0, 'error': None})
    assert title.version_line()[0] == f'v{__version__}'
    updater.status.update(version='9.0.0', state='downloading', progress=0.5)
    assert title.version_line()[0] == f'v{__version__}  ·  downloading 9.0.0: 50%'


def test_a_steam_install_does_not_update_itself_a_shortcut_does(monkeypatch, tmp_path):
    from pathlib import Path

    monkeypatch.setattr(updater, 'build', lambda: 'steam-linux')
    monkeypatch.setattr(updater, 'install_root', lambda: Path('/home/deck/.local/share/Steam/steamapps/common/BVB'))
    assert not updater.enabled()
    monkeypatch.setattr(updater, 'install_root', lambda: Path('/home/deck/Games/BVB'))
    monkeypatch.setenv('SteamAppId', '123')  # a non-Steam shortcut may carry ids: it still updates itself
    assert updater.enabled()


def test_a_failed_check_is_shown(monkeypatch):
    from src.ui.layers import title

    monkeypatch.setattr(updater, 'status', {'version': None, 'state': None, 'progress': 0.0, 'error': None})

    def broken(*_args, **_kwargs):
        raise OSError('certificate verify failed')

    monkeypatch.setattr(updater, '_get', broken)
    updater._check()
    assert updater.status['state'] == 'check_failed'
    assert 'no update check' in title.version_line()[0]


def test_alpha_versions_come_before_their_release_and_have_their_own_boards():
    from src.services import online, updater

    v = updater.version_tuple
    assert v('2.6.9') < v('2.7.0a1') < v('2.7.0a2') < v('2.7.0b1') < v('2.7.0rc1') < v('2.7.0') < v('2.7.1')
    assert updater.is_prerelease('2.7.0a1') and not updater.is_prerelease('2.7.0')
    assert online.channel_prefix('2.7.0a1') == 'alpha-' and online.channel_prefix('2.7.0') == ''


def test_check_for_updates_asks_again_and_says_what_it_found(monkeypatch):
    import json
    import threading

    monkeypatch.setattr(updater, 'status', {'version': None, 'state': None, 'progress': 0.0, 'error': None})
    monkeypatch.setattr(updater, 'build', lambda: 'linux-x86_64')
    monkeypatch.setattr(updater, 'installed_by_steam', lambda: False)
    monkeypatch.delenv('BVB_NO_UPDATE', raising=False)
    monkeypatch.setattr(updater, 'is_prerelease', lambda version=None: False)
    monkeypatch.setattr(updater, '__version__', '2.7.3')
    release = {'tag_name': 'v2.7.3', 'body': '', 'assets': []}

    def get(url, *_args, **_kwargs):
        if 'firestore' in url:  # no rollout document: GitHub's latest
            raise urllib.error.HTTPError(url, 404, 'Not Found', {}, None)
        return io.BytesIO(json.dumps(release).encode())

    monkeypatch.setattr(updater, '_get', get)
    monkeypatch.setattr(threading, 'Thread', lambda target, daemon: type('T', (), {'start': lambda self: target()})())
    updater.check_now()
    assert updater.check_label() == 'up to date ✓'
    release.update(
        tag_name='v2.7.4',
        assets=[
            {'name': updater.asset_name('2.7.4', 'linux-x86_64'), 'browser_download_url': 'a'},
            {'name': 'SHA256SUMS.txt', 'browser_download_url': 'b'},
        ],
    )
    monkeypatch.setattr(
        updater, 'newer', lambda latest, current='2.7.3': updater.version_tuple(latest) > updater.version_tuple(current)
    )
    updater.check_now()  # asked again: finds the new release
    assert updater.status['state'] == 'available' and '2.7.4 available' in updater.check_label()


def test_check_for_updates_says_why_a_copy_does_not_update_itself(monkeypatch):
    monkeypatch.setattr(updater, 'build', lambda: 'steam-linux')
    monkeypatch.setattr(updater, 'installed_by_steam', lambda: True)
    assert updater.check_label() == 'Steam updates it'
    monkeypatch.setattr(updater, 'build', lambda: None)
    assert 'git pull' in updater.check_label() or 'pip' in updater.check_label()


def test_channels_of_versions():
    from src.core import channel

    assert [channel.of(v) for v in ('2.7.6.dev3', '2.7.5a2', '2.7.6b1', '2.7.6rc1', '2.7.6')] == [
        'canary',
        'alpha',
        'beta',
        'beta',
        'release',
    ]
    v = channel.version_tuple
    assert v('2.7.6.dev9') < v('2.7.6a1') < v('2.7.6b1') < v('2.7.6rc1') < v('2.7.6') < v('2.7.7.dev0')
    assert v('2.7.5a2') < v('2.7.6.dev0')  # the alpha builds update to the canary
    assert [channel.prefix(x) for x in ('2.7.6.dev3', '2.7.6b1', '2.7.6')] == ['canary-', 'beta-', '']
    assert [channel.save_dir_name(x) for x in ('2.7.6.dev3', '2.7.6b1', '2.7.6')] == [
        '.bvb-canary',
        '.bvb-beta',
        '.bvb',
    ]


def test_each_channel_updates_to_its_own_newest_build():
    releases = [
        {'tag_name': 'v2.7.6.dev12'},
        {'tag_name': 'v2.7.6.dev11'},
        {'tag_name': 'v2.7.6b1'},
        {'tag_name': 'v2.7.5'},
        {'tag_name': 'recordings-2026-W49'},
    ]
    assert updater.newest_of_channel(releases, '2.7.6.dev3')['tag_name'] == 'v2.7.6.dev12'
    assert updater.newest_of_channel(releases, '2.7.5a2')['tag_name'] == 'v2.7.6.dev12'  # alpha: the canary
    assert updater.newest_of_channel(releases, '2.7.6b0')['tag_name'] == 'v2.7.6b1'
    assert updater.newest_of_channel(releases, '2.7.4')['tag_name'] == 'v2.7.5'


def test_a_feature_flag_is_on_per_channel():
    from src.core import constants, features

    try:
        constants.configure(1, overrides={'features': {'new': {'canary': True}, 'all': True}})
        assert features.on('new', '2.7.6.dev1') and not features.on('new', '2.7.6b1')
        assert not features.on('new', '2.7.6') and features.on('all', '2.7.6')
        assert not features.on('missing')
    finally:
        constants.configure(1)


def test_changelog_lines_that_wrap_are_kept_whole():
    from src.ui import news

    text = '## 2.7.6\n\n- First line\n  goes on here.\n- Second.\n\n## 2.7.5\n\n- Old.\n'
    assert news.sections(text) == {'2.7.6': ['First line goes on here.', 'Second.'], '2.7.5': ['Old.']}


def test_the_canary_takes_over_the_alpha_folder(tmp_path, monkeypatch):
    from src.services import save_manager

    monkeypatch.setattr(save_manager.Path, 'home', classmethod(lambda cls: tmp_path))
    (tmp_path / '.bvb-alpha' / 'saves').mkdir(parents=True)
    monkeypatch.setattr(save_manager, 'SAVE_DIR_NAME', '.bvb-canary')
    monkeypatch.setattr(save_manager.channel, 'of', lambda version=None: 'canary')
    save_manager._adopt_alpha_folder()
    assert (tmp_path / '.bvb-canary' / 'saves').is_dir() and not (tmp_path / '.bvb-alpha').exists()


def _rollout_check(monkeypatch, version, doc, client='c1'):
    """Run the update check of a build at ``version`` with the rollout document ``doc``."""
    import json
    import threading

    from src.services import analytics

    monkeypatch.setattr(updater, 'status', {'version': None, 'state': None, 'progress': 0.0, 'error': None})
    monkeypatch.setattr(updater, 'build', lambda: 'linux-x86_64')
    monkeypatch.setattr(updater, 'installed_by_steam', lambda: False)
    monkeypatch.delenv('BVB_NO_UPDATE', raising=False)
    monkeypatch.setattr(updater, '__version__', version)
    monkeypatch.setattr(updater, 'is_prerelease', lambda v=None: updater.channel.of(version) != 'release')
    monkeypatch.setattr(
        updater, 'newer', lambda latest, current=version: updater.version_tuple(latest) > updater.version_tuple(current)
    )
    monkeypatch.setattr(analytics, 'client_id', lambda: (client, False))
    asked = []

    def get(url, *_args, **_kwargs):
        asked.append(url)
        if 'firestore' in url:
            if doc is None:
                raise urllib.error.HTTPError(url, 404, 'Not Found', {}, None)
            fields = {
                k: ({'integerValue': str(v)} if isinstance(v, int) else {'stringValue': v}) for k, v in doc.items()
            }
            return io.BytesIO(json.dumps({'fields': fields}).encode())
        tag = url.rsplit('/v', 1)[-1] if '/tags/' in url else '9.9.9'
        assets = [
            {'name': updater.asset_name(tag, 'linux-x86_64'), 'browser_download_url': 'a'},
            {'name': 'SHA256SUMS.txt', 'browser_download_url': 'b'},
        ]
        return io.BytesIO(json.dumps({'tag_name': f'v{tag}', 'body': '', 'assets': assets}).encode())

    monkeypatch.setattr(updater, '_get', get)
    monkeypatch.setattr(threading, 'Thread', lambda target, daemon: type('T', (), {'start': lambda self: target()})())
    updater.check_now()
    return updater.status['state'], updater.status['version'], asked


def test_rollout_buckets_are_stable_and_spread():
    places = [updater.bucket(f'client-{i}', 'release') for i in range(2000)]
    assert all(0 <= p < 100 for p in places)
    assert updater.bucket('client-1', 'release') == places[1]  # the same every time
    share = sum(p < 10 for p in places) / len(places)
    assert 0.07 < share < 0.13  # about 10% below 10


def test_rollout_target_by_bucket():
    doc = {'version': '2.7.8', 'percent': 10, 'previous': '2.7.7'}
    assert updater.rollout_target(doc, 9) == '2.7.8'
    assert updater.rollout_target(doc, 10) == '2.7.7'
    assert updater.rollout_target({**doc, 'percent': 100}, 99) == '2.7.8'
    assert updater.rollout_target({**doc, 'percent': 0}, 0) == '2.7.7'
    assert updater.rollout_target({**doc, 'previous': ''}, 50) is None  # stay
    assert updater.rollout_target({**doc, 'previous': '2.7.6'}, 50) is None  # never below 2.7.7
    assert updater.rollout_target({}, 0) is None


def test_a_release_build_follows_the_rollout_document(monkeypatch):
    doc = {'version': '2.7.8', 'percent': 50, 'previous': '2.7.7'}
    inside = next(c for c in map(str, range(100)) if updater.bucket(c, 'release') < 50)
    outside = next(c for c in map(str, range(100)) if updater.bucket(c, 'release') >= 50)
    state, version, asked = _rollout_check(monkeypatch, '2.7.7', doc, inside)
    assert (state, version) == ('available', '2.7.8') and asked[-1].endswith('/releases/tags/v2.7.8')
    assert _rollout_check(monkeypatch, '2.7.7', doc, outside)[:2] == ('up_to_date', None)


def test_a_rollout_sends_builds_back_a_b_and_rollback(monkeypatch):
    # A/B: a 2.7.8 build outside the 30% goes back to 2.7.7
    doc = {'version': '2.7.8', 'percent': 30, 'previous': '2.7.7'}
    outside = next(c for c in map(str, range(100)) if updater.bucket(c, 'release') >= 30)
    assert _rollout_check(monkeypatch, '2.7.8', doc, outside)[:2] == ('available', '2.7.7')
    # Rollback: the old version at 100%
    back = {'version': '2.7.7', 'percent': 100, 'previous': '2.7.8'}
    assert _rollout_check(monkeypatch, '2.7.8', back)[:2] == ('available', '2.7.7')


def test_a_beta_follows_its_rollout_and_without_one_its_newest(monkeypatch):
    doc = {'version': '2.7.8b2', 'percent': 0, 'previous': '2.7.8b1'}
    assert _rollout_check(monkeypatch, '2.7.8b1', doc)[:2] == ('up_to_date', None)
    state, version, asked = _rollout_check(monkeypatch, '2.7.8b1', None)
    assert 'firestore' in asked[0] and 'releases?per_page' in asked[1]


def test_a_canary_never_reads_the_rollout(monkeypatch):
    asked = _rollout_check(monkeypatch, '2.7.8.dev3', {'version': '2.7.8b1', 'percent': 100})[2]
    assert not any('firestore' in url for url in asked)


def test_the_rollout_document_of_the_workflow():
    import importlib.util
    from pathlib import Path

    spec = importlib.util.spec_from_file_location('rollout', Path(__file__).parents[1] / 'tools' / 'rollout.py')
    rollout = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rollout)
    first = rollout.next_doc(None, 'release', 'v2.7.7', 10, '2.7.6')
    assert first == {'version': '2.7.7', 'percent': 10, 'previous': '2.7.6'}
    assert rollout.next_doc(first, 'release', '2.7.7', 50) == {'version': '2.7.7', 'percent': 50, 'previous': '2.7.6'}
    assert rollout.next_doc(first, 'release', '2.7.8', 0)['previous'] == '2.7.7'
    for bad in (
        ('beta', '2.7.7', 10),
        ('release', '2.7.7b1', 10),
        ('release', '2.7.7', 101),
        ('canary', '2.7.7.dev1', 5),
    ):
        with pytest.raises(ValueError):
            rollout.next_doc(None, *bad)


def test_a_recording_keeps_the_flags_of_its_channel(monkeypatch):
    from src.core import constants, features
    from src.engine import recorder

    try:
        constants.configure(1, overrides={'features': {'new': {'canary': True, 'release': False}}})
        monkeypatch.setattr(features.channel, 'of', lambda version=None: 'canary')
        saved = recorder._config_with_flags()
        assert saved['features']['new'] is True
        assert all(isinstance(on, bool) for on in saved['features'].values())  # resolved: on or off
        constants.configure(1, base=saved)  # replayed by a release build: still on
        monkeypatch.setattr(features.channel, 'of', lambda version=None: 'release')
        assert features.on('new')
    finally:
        constants.configure(1)


def test_the_builds_bundle_every_language():
    """The languages are imported by name (importlib): PyInstaller only bundles them when the
    specs list them (2.7.6 did not: changing language closed the game)."""
    from pathlib import Path

    root = Path(__file__).parents[1]
    languages = [p.stem for p in (root / 'src' / 'i18n').glob('*.py') if p.stem != '__init__']
    assert languages
    for spec in ('packaging/BVB.spec', 'packaging/steam/BVB-Steam.spec'):
        text = (root / spec).read_text()
        for code in languages:
            assert f"'src.i18n.{code}'" in text, f'{spec} does not bundle src.i18n.{code}'
