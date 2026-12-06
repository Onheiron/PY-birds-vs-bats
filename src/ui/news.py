"""What's new: the sections of CHANGELOG.md, one per version (shown on the title screen)."""

from src.core import paths


def sections(text):
    """{version: [lines]} of a changelog: '## <version>' headings, '- ' lines under them (an
    indented line goes on with the line above it)."""
    out, current = {}, None
    for line in text.splitlines():
        if line.startswith('## '):
            current = line[3:].strip().lstrip('vV')
            out[current] = []
        elif current and line.strip().startswith('- '):
            out[current].append(line.strip()[2:].strip())
        elif current and out[current] and line.startswith(' ') and line.strip():
            out[current][-1] += ' ' + line.strip()
    return out


def all_sections():
    """{version: [lines]} of CHANGELOG.md, in its order (the newest first)."""
    path = paths.find('CHANGELOG.md')
    if not path:
        return {}
    try:
        with open(path, encoding='utf-8') as f:
            return sections(f.read())
    except OSError:
        return {}


def section_of(version):
    """The changelog section of a version: its own, else its release's (2.7.6.dev12 and 2.7.6b1
    are told under ## 2.7.6, where every canary and beta of 2.7.6 adds its lines)."""
    from src.core.channel import version_tuple

    version = str(version).lstrip('vV')
    return version if version in all_sections() else '.'.join(str(n) for n in version_tuple(version)[:3])


def notes(version):
    """The changelog lines of ``version`` (empty when there are none)."""
    path = paths.find('CHANGELOG.md')
    if not path:
        return []
    try:
        with open(path, encoding='utf-8') as f:
            return sections(f.read()).get(section_of(version), [])
    except OSError:
        return []
