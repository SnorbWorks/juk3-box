"""Declared sources: which modules play music, and how (docs/contracts/modules.md, Sources).

A source module says so in its module.json: "roles": ["source"] and a
"source" object:

    "source": {
      "prefix": "drive:",     # the item_path prefix it plays (or "default": true for the rest)
      "one_song": true,       # plays one song and stops, with ended: true in now-playing
      "pause": true,          # false: it can't pause, so leaving it is "stop" (records)
      "ready": "always",      # "always", "topic" (it publishes <id>/ready {ready}), or "phone" / "helper"
      "library": "own",       # "whole": jb-library stores its <id>/library {tracks} as they are
      "kind": "usb", "label": "USB drives"
    }

Every module that follows songs (jb-core, jb-library, jb-audio, the analyzer,
the display, the screen) builds this view from the manifests, so a new source
plugs in by being installed: nobody else names it in code.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

# The built-in modules (this repo's services/, /opt/juk3-box/services on a
# cabinet), then the owner's installed ones.
BUILT_IN = Path(__file__).resolve().parents[1] / "services"
INSTALLED = Path("/var/lib/juk3-box/modules")
READY = ("always", "topic", "phone", "helper")
LIBRARY = ("own", "whole")

# What the reference sources are, if a manifest can't be read: the jukebox
# must still play phone songs with a broken file on disk.
FALLBACK = {
    "jb-source-phone": {"default": True, "one_song": False, "pause": True, "ready": "phone",
                        "library": "own", "kind": "phone", "label": "Bluetooth"},
    "jb-source-local": {"prefix": "drive:", "one_song": True, "pause": True, "ready": "always",
                        "library": "own", "kind": "usb", "label": "USB drives"},
    "jb-source-helper": {"prefix": "helper:", "one_song": True, "pause": True, "ready": "helper",
                         "library": "own", "kind": "app", "label": "App"},
}


@dataclass(frozen=True)
class Source:
    id: str
    prefix: str | None = None
    default: bool = False
    one_song: bool = False
    pause: bool = True
    ready: str = "always"
    library: str = "own"
    kind: str = ""
    label: str = ""

    def topic(self, name: str) -> str:
        return f"jukebox/{self.id}/{name}"

    @property
    def leave_action(self) -> str:
        """What another source playing sends this one: a one-song source or
        one that can't pause is stopped, the phone is paused."""
        return "stop" if self.one_song or not self.pause else "pause"


def _source(mid: str, decl: dict) -> Source | None:
    prefix = decl.get("prefix")
    default = bool(decl.get("default"))
    if not default and not (isinstance(prefix, str) and prefix.endswith(":") and len(prefix) > 1):
        return None   # a source must say what it plays
    return Source(
        id=mid,
        prefix=None if default else prefix,
        default=default,
        one_song=bool(decl.get("one_song", False)),
        pause=bool(decl.get("pause", True)),
        ready=decl.get("ready") if decl.get("ready") in READY else "always",
        library=decl.get("library") if decl.get("library") in LIBRARY else "own",
        kind=str(decl.get("kind") or ""),
        label=str(decl.get("label") or mid),
    )


class Sources:
    def __init__(self, sources: list[Source]):
        self.by_id = {s.id: s for s in sources}
        defaults = [s for s in sources if s.default]
        self.default = defaults[0] if defaults else None
        # Longest prefix first, so "record:" can't be shadowed by "re:".
        self._prefixed = sorted((s for s in sources if s.prefix), key=lambda s: -len(s.prefix))

    def __iter__(self):
        return iter(self.by_id.values())

    def get(self, sid: str | None) -> Source | None:
        return self.by_id.get(sid or "")

    def source_of(self, track: dict | None) -> str | None:
        """The id of the source that plays this track (its item_path's prefix),
        else the default source's."""
        path = (track or {}).get("item_path")
        if isinstance(path, str):
            for s in self._prefixed:
                if path.startswith(s.prefix):
                    return s.id
        return self.default.id if self.default else None

    def topics(self, name: str, **where) -> dict[str, str]:
        """{topic: source id} for every source's `name` topic, e.g. topics("now-playing"),
        optionally only those whose fields match (one_song=True, library="whole")."""
        return {s.topic(name): s.id for s in self
                if all(getattr(s, k) == v for k, v in where.items())}


def load(folders: list[Path] | None = None) -> Sources:
    """Every declared source under the module folders (built-in first; an
    installed module can't take a built-in's id or prefix)."""
    folders = folders if folders is not None else [BUILT_IN, INSTALLED]
    found: dict[str, Source] = {}
    prefixes: set[str] = set()
    have_default = False
    for folder in folders:
        if not folder.is_dir():
            continue
        for path in sorted(folder.glob("*/module.json")):
            try:
                m = json.loads(path.read_text())
            except (OSError, ValueError):
                m = None
            if not isinstance(m, dict) or not isinstance(m.get("id"), str):
                continue
            mid = m["id"]
            decl = m.get("source")
            if "source" not in (m.get("roles") or []):
                continue
            if not isinstance(decl, dict):
                decl = FALLBACK.get(mid)
                if decl is None:
                    continue
            s = _source(mid, decl)
            if s is None or mid in found or (s.prefix and s.prefix in prefixes) or (s.default and have_default):
                continue
            found[mid] = s
            if s.prefix:
                prefixes.add(s.prefix)
            have_default = have_default or s.default
    for mid, decl in FALLBACK.items():   # a reference source whose folder is unreadable
        s = _source(mid, decl)
        if mid not in found and s.prefix not in prefixes and not (s.default and have_default):
            found[mid] = s
            have_default = have_default or s.default
    return Sources(list(found.values()))


_cached: Sources | None = None


def registry() -> Sources:
    """The sources installed on this jukebox, read once per process (a new
    source means a restart of the modules that follow songs, as installing
    one already does)."""
    global _cached
    if _cached is None:
        _cached = load()
    return _cached
