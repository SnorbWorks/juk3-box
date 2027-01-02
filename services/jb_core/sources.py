"""Which source plays a track, and whether it can right now.

The sources are declared, not listed here (shared/sources.py): each source
module's module.json says which item_path prefix it plays ("drive:" is
jb-source-local, "helper:" jb-source-helper, "record:" the 440's records),
whether it plays one song and stops, whether it can pause, and how jb-core
knows it's ready. Whatever no prefix claims is the default source's (the
Bluetooth phone). Pure, for tests.

PHONE and HELPER stay named: jb-core's phone choice (phone_choice.py) is
about those two in particular, not about sources in general.
"""
from shared.sources import Sources, registry

PHONE = "jb-source-phone"
LOCAL = "jb-source-local"
HELPER = "jb-source-helper"


def _sources(sources: Sources | None) -> Sources:
    return sources if sources is not None else registry()


def source_of(track: dict | None, sources: Sources | None = None) -> str:
    return _sources(sources).source_of(track) or PHONE


def playable(track: dict | None, phone_ready: bool, helper_ready: bool = False,
             ready: dict | None = None, sources: Sources | None = None) -> bool:
    """Whether the track's source can play it now, by what that source
    declares: "always" (a drive song is listed only while its drive is in),
    "phone" (the phone connected with its song list read: Queue.phone_ready),
    "helper" (the app reachable: Queue.helper_ready), or "topic" (the source's
    own jukebox/<id>/ready, kept in `ready`; unknown = not ready)."""
    reg = _sources(sources)
    s = reg.get(reg.source_of(track))
    if s is None:
        return phone_ready
    if s.ready == "phone":
        return phone_ready
    if s.ready == "helper":
        return helper_ready
    if s.ready == "topic":
        return bool((ready or {}).get(s.id))
    return True


def one_song(source: str, sources: Sources | None = None) -> bool:
    """Plays one song and stops (reports ended: true): jb-core plays what's
    next itself, with no auto-advance to fight."""
    s = _sources(sources).get(source)
    return bool(s and s.one_song)


def leave_action(source: str, sources: Sources | None = None) -> str:
    """What to send a source when another one takes over: "pause" for the
    phone, "stop" for one-song sources and for sources that can't pause."""
    s = _sources(sources).get(source)
    return s.leave_action if s else "pause"


def cmd_topic(source: str) -> str:
    return f"jukebox/{source}/cmd"
