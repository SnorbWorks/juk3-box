"""Show styles: how the cabinet dresses each kind of music.

A style is what a lighting designer brings to a kind of music: its
palettes, how hard it hits, whether it strobes, what drives the rhythm, and
which movement each part of the cabinet makes in each kind of moment. Each
song gets the one that fits it (library.choose, plan.fit): the analyzer's
feel for the song against each show's "fits", its decade, tags and genre
group counting too; until the feel is in, its genre group's shows take turns
(from its genre and listeners' tags on jb-analyzer's slow channel, else its
mood). The director (director.py) plays the song's plan and the parts
(parts.py) draw it.

Styles are **show files** (docs/contracts/lights.md, Shows): JSON recipes
from the engine's effect library, no code. The built-in ones are in
services/jb_lights/shows/; the owner can upload more, and modules can bring
their own (library.py finds them all). check() is the one validator, used
here and by the admin's upload.

Every part has a job (docs/Light Show Styles.md), named by its role in a
show file:
  storyteller  the upper panel: sections, colour, the build and the drop
  rhythm       the footlights: the kick (or snare, or off-beat) made visible
  meter        the level bar: the music itself, or a second rhythm --
               changing every 8 bars and at each section
  keys         the keypad: hats and accents

Scenes are listed per tier -- calm (verses, breakdowns, quiet songs), main,
peak (choruses, drops) -- as alternatives. Format 2 adds what the
choreographer (plan.py) plans a song with:
  fits      what kind of song the show suits: targets on the analyzer's feel
            (energy, valence, tender, aggressive, groove, moody, pace, voice,
            0..1), decades ("eras") and listeners' tags ("tags")
  motion    how it moves: its pace ("auto" follows the song) and how smooth
            ("auto", or 0 punchy .. 1 flowing)
  accents   what the big moments do: a crash cymbal ("splash", "flash",
            "shimmer", "none"), a drop or the hit after a gap ("slam",
            "flash", "swell", "burst"), a gap ("blackout", "dim", "")
  sections  scenes per section character -- quiet, vocal, drive, big, build,
            break, solo -- per role; a character it leaves out plays its
            tier's scenes (CHARACTER_TIER)
A format 1 file still loads: it fits by its genre groups alone, moves at
its pace, and its tiers stand in for the characters.
"""

import datetime
import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

BUILTIN_DIR = Path(__file__).resolve().parent.parent / "shows"
FORMATS = {1, 2}
ID_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
TIERS = ("calm", "main", "peak")
ROLES = {"storyteller": "upper", "rhythm": "foot", "meter": "bar"}   # show file role -> part
MAX_BYTES = 64 * 1024
# A section's character (plan.character) and the tier that stands in for it.
CHARACTERS = ("quiet", "vocal", "drive", "big", "build", "break", "solo")
CHARACTER_TIER = {"quiet": "calm", "break": "calm", "vocal": "main", "drive": "main", "build": "main",
                  "solo": "peak", "big": "peak"}
FEEL_AXES = ("energy", "valence", "tender", "aggressive", "groove", "moody", "pace", "voice")
ERAS = ("50s", "60s", "70s", "80s", "90s", "00s", "10s", "20s")
PACES = ("auto", "half", "beat", "double")
CRASHES = ("splash", "flash", "shimmer", "none")
DROPS = ("slam", "flash", "swell", "burst")
GAPS = ("blackout", "dim", "")

# The bold scenes (show/bold.py), in every part: solid, saturated colour.
BOLD = ("flames", "strobe", "fever", "infinity")
HOLIDAY = ("bulbs", "snow", "candycane")    # show/holiday.py; also "tree" (upper panel), "hearth" (floor, bar)
# The effect library: the scenes each role can play (parts.py draws them;
# tests check the two agree).
SCENES = {
    "storyteller": {"breathe", "wash", "chase", "sweep", "rise", "slab", "wobble", "marquee", "tubes", "eq",
                    "ribbon", "arena", "starfield", "flow", "beams", *BOLD, *HOLIDAY, "tree"},
    "rhythm": {"glow", "pulse", "rows", "chase", "checker", "offbeat", "arena", "starfield", "flow", "beams", *BOLD,
               *HOLIDAY, "hearth"},
    "meter": {"spectrum", "classic", "vu", "ribbon", "drumkit", "tiles", "mirror", "bounce", "trace", "ripple",
              "counter", "comet", "fire", "rain", "sparks", "arena", "starfield", "flow", *BOLD, *HOLIDAY,
              "hearth"},
    "keys": {"sparkle", "eq", "pulse", "glow", "arena", "solid", "bulbs", "candycane"},
}


def hexrgb(h: str) -> tuple:
    h = h.lstrip("#")
    return tuple(int(h[k:k + 2], 16) for k in (0, 2, 4))


def P(*hexes):
    return tuple(hexrgb(h) for h in hexes)


@dataclass(frozen=True)
class Style:
    name: str                       # the show's id
    palettes: tuple                 # each a few colours; a new section moves to the next
    peak: tuple                     # the palette for drops and big choruses
    light: tuple = (0.3, 1.0)       # (floor, ceiling): how dark the calm gets, how bright the peak
    strobe: int = 1                 # 0 never flash white, 1 on big hits and drops, 2 also strobe the builds
    gap: str = "blackout"           # on a gap: "blackout", "dim", or "" (ignore)
    pace: str = "beat"              # "half": move on every other beat; "beat"; "double"
    drive: str = "kick"             # what the footlights follow: kick, snare, offbeat, level
    release: float = 0.2            # seconds for a pulse to fade (long = smooth, short = punchy)
    beat_locked: bool = True        # False: swing and rubato fool beat clocks, so follow the level
    upper: dict = field(default_factory=dict)
    foot: dict = field(default_factory=dict)
    bar: dict = field(default_factory=dict)
    keys: str = "sparkle"
    title: str = ""                 # what the owner sees
    description: str = ""
    groups: tuple = ()              # the genre groups it's offered for (GENRE_STYLE's values)
    source: str = "builtin"         # builtin, uploaded, or a module's id
    version: str = ""
    author: str = ""
    inputs: dict = field(default_factory=dict, compare=False, hash=False)   # what modules' lights do to it
    raw: dict = field(default=None, compare=False, hash=False, repr=False)  # the show file, as read
    format: int = 1
    fits: dict = field(default_factory=dict, compare=False, hash=False)     # what kind of song it suits
    motion: dict = field(default_factory=lambda: {"pace": "auto", "smooth": "auto"}, compare=False, hash=False)
    accents: dict = field(default_factory=lambda: {"crash": "splash", "drop": "flash", "gap": "blackout"},
                          compare=False, hash=False)
    sections: dict = field(default_factory=dict, compare=False, hash=False)  # part -> {character: scenes}

    def scenes_for(self, part: str, character: str) -> tuple:
        """The scenes a part may play in a section of this character."""
        if part == "keys":
            return (self.sections.get("keys", {}).get(character) or self.keys,)
        return self.sections.get(part, {}).get(character) or getattr(self, part)[CHARACTER_TIER[character]]


# Genre and tag words -> genre group. The first of a song's tags that matches
# wins; each group's shows take turns, song by song (library.py).
GENRE_STYLE = {
    "edm": "edm", "electronic": "edm", "electronica": "edm", "dance": "edm", "house": "edm",
    "techno": "edm", "trance": "edm", "drum and bass": "edm", "electro": "edm", "club": "edm",
    "dubstep": "bass", "bass music": "bass", "brostep": "bass", "trap": "hiphop",
    "hip-hop": "hiphop", "hip hop": "hiphop", "rap": "hiphop", "grime": "hiphop",
    "pop": "pop", "synthpop": "pop", "indie pop": "pop", "k-pop": "pop", "new wave": "pop",
    "synthwave": "pop", "dance-pop": "pop", "electropop": "pop",
    "rock": "rock", "alternative": "rock", "alternative rock": "rock", "indie": "rock",
    "indie rock": "rock", "hard rock": "rock", "grunge": "rock", "punk": "rock", "punk rock": "rock",
    "emo": "rock", "progressive rock": "rock", "psychedelic": "rock",
    "metal": "metal", "heavy metal": "metal", "thrash metal": "metal", "death metal": "metal",
    "black metal": "metal", "metalcore": "metal", "industrial": "metal",
    "classic rock": "oldies", "oldies": "oldies", "rockabilly": "oldies", "soft rock": "oldies",
    "50s": "oldies", "60s": "oldies", "70s": "oldies", "doo-wop": "oldies", "rock and roll": "oldies",
    "country": "country", "folk": "country", "americana": "country", "singer-songwriter": "country",
    "acoustic": "country", "bluegrass": "country",
    "soul": "soul", "funk": "soul", "disco": "soul", "rnb": "soul", "r&b": "soul", "motown": "soul",
    "gospel": "soul", "neo-soul": "soul",
    "jazz": "jazz", "blues": "jazz", "swing": "jazz", "bossa nova": "jazz",
    "classical": "chill", "ambient": "chill", "lo-fi": "chill", "chillout": "chill", "chill": "chill",
    "soundtrack": "chill", "piano": "chill",
    "reggae": "latin", "ska": "latin", "latin": "latin", "reggaeton": "latin", "salsa": "latin",
    "dancehall": "latin", "afrobeat": "latin",
}
GROUPS = ("edm", "bass", "hiphop", "pop", "rock", "metal", "oldies", "country", "soul", "jazz", "chill", "latin")
GROUP_NAMES = {"edm": "EDM and dance", "bass": "Dubstep and bass", "hiphop": "Hip-hop and rap", "pop": "Pop",
               "rock": "Rock", "metal": "Metal", "oldies": "Oldies and classic rock",
               "country": "Country and folk", "soul": "Soul, funk and disco", "jazz": "Jazz and blues",
               "chill": "Chill, classical and ambient", "latin": "Reggae and Latin"}
CHILL, LIVELY = "chill", "pop"      # with no genre: calm music and the rest


def genre_group(genre, tags) -> str | None:
    """The genre group a song's genre names, else the first tag we know (a
    compound tag by its main word: "doom metal" is metal); None if none does."""
    words = [str(w).lower() for w in ([genre] if genre else []) + list(tags or [])]
    for g in [GENRE_STYLE.get(w) for w in words] + [GENRE_STYLE.get(p) for w in words for p in reversed(w.split())]:
        if g:
            return g
    return None


def group_of(genre, tags, arousal) -> str:
    """A song's genre group (genre_group), else its mood's."""
    return genre_group(genre, tags) or (CHILL if arousal is not None and arousal < 0.4 else LIVELY)


def seed(title, artist) -> int:
    """The same song always gets the same choices; different songs differ."""
    key = f"{title or ''}|{artist or ''}".encode()
    return int.from_bytes(hashlib.sha1(key).digest()[:4], "big")


# Show files ------------------------------------------------------------------------

def check(d, source="uploaded") -> list[str]:
    """What's wrong with a show file, in plain words (empty: it's fine)."""
    if not isinstance(d, dict):
        return ["a show file must be a JSON object"]
    p = []
    if d.get("format") not in FORMATS:
        p.append(f"it's show format {d.get('format')!r}; this jukebox knows {sorted(FORMATS)}")
    sid = d.get("id")
    if not isinstance(sid, str) or not ID_RE.match(sid) or len(sid) > 40:
        p.append("its id must be lowercase letters, numbers and hyphens (at most 40)")
    for key in ("name", "version"):
        if not isinstance(d.get(key), str) or not d[key].strip() or len(d[key]) > 80:
            p.append(f"it needs a {key} (at most 80 characters)")
    if not isinstance(d.get("description", ""), str) or len(d.get("description", "")) > 400:
        p.append("its description must be text, at most 400 characters")
    groups = d.get("for", [])
    if not isinstance(groups, list) or not set(groups) <= set(GROUPS):
        p.append(f"\"for\" must list genre groups from: {', '.join(GROUPS)}")

    def palette(v, what):
        if not isinstance(v, list) or not 1 <= len(v) <= 8 or not all(isinstance(c, str) and HEX_RE.match(c) for c in v):
            p.append(f"{what} must be 1 to 8 colours like \"#FF00C8\"")
    pals = d.get("palettes")
    if not isinstance(pals, list) or not 1 <= len(pals) <= 8:
        p.append("palettes must be a list of 1 to 8 palettes")
    else:
        for k, v in enumerate(pals):
            palette(v, f"palette {k + 1}")
    palette(d.get("peak"), "peak")
    light = d.get("light", [0.3, 1.0])
    if not (isinstance(light, list) and len(light) == 2 and all(isinstance(x, (int, float)) for x in light)
            and 0 <= light[0] <= light[1] <= 1):
        p.append("light must be [floor, ceiling], 0 to 1, floor no higher than ceiling")
    for key, ok in (("strobe", (0, 1, 2)), ("gap", ("blackout", "dim", "")), ("pace", ("half", "beat", "double")),
                    ("drive", ("kick", "snare", "offbeat", "level"))):
        if key in d and d[key] not in ok:
            p.append(f"{key} must be one of {', '.join(repr(x) for x in ok)}")
    rel = d.get("release", 0.2)
    if not isinstance(rel, (int, float)) or not 0.05 <= rel <= 2:
        p.append("release must be 0.05 to 2 seconds")
    if not isinstance(d.get("beat_locked", True), bool):
        p.append("beat_locked must be true or false")
    roles = d.get("roles")
    if not isinstance(roles, dict):
        p.append("it needs roles: storyteller, rhythm, meter and keys")
    else:
        for role in ROLES:
            tiers = roles.get(role)
            if not isinstance(tiers, dict) or set(tiers) != set(TIERS):
                p.append(f"roles.{role} must give calm, main and peak")
                continue
            for tier in TIERS:
                opts = tiers[tier]
                if not isinstance(opts, list) or not 1 <= len(opts) <= 12:
                    p.append(f"roles.{role}.{tier} must list 1 to 12 scenes")
                elif not all(o in SCENES[role] for o in opts):
                    bad = [o for o in opts if o not in SCENES[role]]
                    p.append(f"roles.{role}.{tier}: no scene {', '.join(map(repr, bad))} "
                             f"(the {role} can play {', '.join(sorted(SCENES[role]))})")
        if roles.get("keys", "sparkle") not in SCENES["keys"]:
            p.append(f"roles.keys must be one of {', '.join(sorted(SCENES['keys']))}")
        extra = set(roles) - set(ROLES) - {"keys"}
        if extra:
            p.append(f"unknown roles: {', '.join(sorted(extra))}")
    if d.get("format") == 2:
        p += _check_format2(d)
    p += _check_season(d.get("season"))
    inputs = d.get("inputs", {})
    if not isinstance(inputs, dict):
        p.append("inputs must be an object")
    else:
        from services.jb_lights.show import layers         # the cue effects live with the layers
        tint = inputs.get("palette", 0.5)
        if not isinstance(tint, (int, float)) or not 0 <= tint <= 1:
            p.append("inputs.palette must be 0 to 1 (how far a module's colours tint this show)")
        cues = inputs.get("cues", {})
        if not isinstance(cues, dict) or not all(isinstance(k, str) and v in layers.CUE_EFFECTS for k, v in cues.items()):
            p.append(f"inputs.cues maps cue names to effects: {', '.join(sorted(layers.CUE_EFFECTS))}")
    return p


# Seasons (an idle look for part of the year) ----------------------------------------

SEASON_DAY_RE = re.compile(r"^(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])$")
SEASON_NAMED = {"thanksgiving": "the day after US Thanksgiving (the fourth Thursday of November)"}


def season_day(spec: str, year: int) -> datetime.date:
    """A season's "MM-DD", or a named day, in a year."""
    if spec == "thanksgiving":
        nov1 = datetime.date(year, 11, 1)
        first_thu = nov1 + datetime.timedelta(days=(3 - nov1.weekday()) % 7)
        return first_thu + datetime.timedelta(days=22)            # the Friday after the fourth Thursday
    m, d = int(spec[:2]), int(spec[3:])
    return datetime.date(year, m, min(d, 28) if m == 2 and d == 29 else d)


def in_season(season, today: datetime.date) -> bool:
    """Is today in the show's season ({"from", "to"}, both days included,
    across New Year if "to" comes first)? No season: always."""
    if not season:
        return True
    for year in (today.year - 1, today.year):
        start = season_day(season["from"], year)
        end = season_day(season["to"], year)
        if end < start:
            end = season_day(season["to"], year + 1)
        if start <= today <= end:
            return True
    return False


def _check_season(season) -> list[str]:
    if season is None:
        return []
    ok = lambda v: isinstance(v, str) and (v in SEASON_NAMED or SEASON_DAY_RE.match(v))
    if not isinstance(season, dict) or set(season) != {"from", "to"} or not ok(season["from"]) or not ok(season["to"]):
        return ['season must be {"from": …, "to": …}, each "MM-DD" or ' + ", ".join(map(repr, SEASON_NAMED))]
    return []


def _check_format2(d) -> list[str]:
    p = []
    fits = d.get("fits", {})
    if not isinstance(fits, dict):
        return ["fits must be an object"]
    for k, v in fits.items():
        if k in FEEL_AXES:
            if not isinstance(v, (int, float)) or isinstance(v, bool) or not 0 <= v <= 1:
                p.append(f"fits.{k} must be 0 to 1 (the {k} of a song it suits)")
        elif k == "eras":
            if not isinstance(v, list) or not set(v) <= set(ERAS):
                p.append(f"fits.eras must list decades from: {', '.join(ERAS)}")
        elif k in ("tags", "titles"):
            if not isinstance(v, list) or len(v) > 20 or not all(isinstance(t, str) and 0 < len(t) <= 40 for t in v):
                p.append(f"fits.{k} must list up to 20 words")
        elif k == "tags_only":
            if not isinstance(v, bool):
                p.append("fits.tags_only must be true or false")
            elif v and not (fits.get("tags") or fits.get("titles")):
                p.append("fits.tags_only needs fits.tags or fits.titles (the songs it's for)")
        else:
            p.append(f"fits.{k}: unknown (it can name {', '.join(FEEL_AXES)}, eras, tags, titles and tags_only)")
    motion = d.get("motion", {})
    if not isinstance(motion, dict):
        p.append("motion must be an object")
    else:
        if motion.get("pace", "auto") not in PACES:
            p.append(f"motion.pace must be one of {', '.join(map(repr, PACES))}")
        sm = motion.get("smooth", "auto")
        if sm != "auto" and (not isinstance(sm, (int, float)) or isinstance(sm, bool) or not 0 <= sm <= 1):
            p.append("motion.smooth must be \"auto\" or 0 (punchy) to 1 (flowing)")
    accents = d.get("accents", {})
    if not isinstance(accents, dict):
        p.append("accents must be an object")
    else:
        for key, ok in (("crash", CRASHES), ("drop", DROPS), ("gap", GAPS)):
            if key in accents and accents[key] not in ok:
                p.append(f"accents.{key} must be one of {', '.join(map(repr, ok))}")
    secs = d.get("sections", {})
    if not isinstance(secs, dict):
        p.append("sections must be an object")
        return p
    for ch, roles in secs.items():
        if ch not in CHARACTERS:
            p.append(f"sections.{ch}: no such character (they are {', '.join(CHARACTERS)})")
            continue
        if not isinstance(roles, dict):
            p.append(f"sections.{ch} must give scenes per role")
            continue
        for role, opts in roles.items():
            if role == "keys":
                if opts not in SCENES["keys"]:
                    p.append(f"sections.{ch}.keys must be one of {', '.join(sorted(SCENES['keys']))}")
            elif role not in ROLES:
                p.append(f"sections.{ch}.{role}: unknown role")
            elif not isinstance(opts, list) or not 1 <= len(opts) <= 12 or not all(o in SCENES[role] for o in opts):
                p.append(f"sections.{ch}.{role} must list 1 to 12 of the {role}'s scenes "
                         f"({', '.join(sorted(SCENES[role]))})")
    return p


def from_json(d, source="builtin") -> Style:
    """A checked show file as a Style (format 1 converted: it fits by its
    genre groups, moves at its pace, and its tiers stand in for the characters)."""
    roles = d["roles"]
    tiers = {part: {t: tuple(roles[role][t]) for t in TIERS} for role, part in ROLES.items()}
    strobe = d.get("strobe", 1)
    if d.get("format") == 2:
        motion = {"pace": d.get("pace", "auto"), "smooth": "auto", **d.get("motion", {})}
        accents = {"crash": "splash", "drop": "flash" if strobe else "swell", "gap": d.get("gap", "blackout"),
                   **d.get("accents", {})}
        fits = d.get("fits", {})
        sections = {}
        for ch, rs in d.get("sections", {}).items():
            for role, opts in rs.items():
                part = ROLES.get(role, "keys")
                sections.setdefault(part, {})[ch] = opts if role == "keys" else tuple(opts)
    else:
        motion = {"pace": d.get("pace", "beat"), "smooth": "auto"}
        own = any("arena" in opts for opts in roles["storyteller"].values())   # it draws its own burst
        accents = {"crash": "splash" if strobe else "shimmer",
                   "drop": "burst" if own else "flash" if strobe else "swell", "gap": d.get("gap", "blackout")}
        fits, sections = {}, {}
    pace = motion["pace"] if motion["pace"] != "auto" else "beat"
    return Style(name=d["id"], palettes=tuple(P(*pal) for pal in d["palettes"]), peak=P(*d["peak"]),
                 light=tuple(d.get("light", (0.3, 1.0))), strobe=strobe, gap=accents["gap"],
                 pace=pace, drive=d.get("drive", "kick"), release=float(d.get("release", 0.2)),
                 beat_locked=d.get("beat_locked", True), keys=roles.get("keys", "sparkle"),
                 title=d["name"], description=d.get("description", ""), groups=tuple(d.get("for", ())),
                 source=source, version=d["version"], author=str(d.get("author", ""))[:80],
                 inputs=d.get("inputs", {}), raw=d, format=d.get("format", 1), fits=fits, motion=motion,
                 accents=accents, sections=sections, **tiers)


def load(path: Path, source="uploaded") -> tuple[Style | None, list[str]]:
    """(the style, []) from a show file, or (None, what's wrong)."""
    try:
        if path.stat().st_size > MAX_BYTES:
            return None, [f"{path.name} is over {MAX_BYTES // 1024} KB"]
        d = json.loads(path.read_text())
    except (OSError, ValueError) as e:
        return None, [f"{path.name}: {e}"]
    problems = check(d, source)
    return (None, problems) if problems else (from_json(d, source), [])


def _builtin() -> dict:
    out = {}
    for f in sorted(BUILTIN_DIR.glob("*.json")):
        style, problems = load(f, "builtin")
        if problems:
            raise ValueError(f"built-in show {f.name}: {'; '.join(problems)}")
        out[style.name] = style
    return out


STYLES = _builtin()     # the built-in shows, by id
