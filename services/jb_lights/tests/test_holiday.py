"""The Holiday Lights module's shows (modules/jb-holiday) and their scenes
(show/holiday.py): they play for holiday songs only, and draw on every part."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from services.jb_lights.show import holiday, plan, styles
from services.jb_lights.show.library import Library
from services.jb_lights.show.parts import ROW_X, Bar, Foot, Upper

MODULES = Path(__file__).resolve().parents[3] / "modules"
HOLIDAY_SONGS = {"holiday-lights", "holiday-snow", "holiday-candycane", "holiday-fireside"}
UPBEAT = {"energy": 0.8, "valence": 0.85, "tender": 0.0, "aggressive": 0.1, "groove": 0.55, "moody": 0.05,
          "pace": 0.75, "voice": 0.7}
COZY = {"energy": 0.2, "valence": 0.6, "tender": 0.7, "aggressive": 0.0, "groove": 0.05, "moody": 0.2,
        "pace": 0.15, "voice": 0.8}


def library(tmp_path, **settings):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(settings))
    return Library(settings_path=path, shows_dir=tmp_path / "none", modules_dir=MODULES)


def test_the_module_brings_its_five_shows(tmp_path):
    m = json.loads((MODULES / "jb-holiday" / "module.json").read_text())
    for f in m["shows"]:
        assert styles.check(json.loads((MODULES / "jb-holiday" / f).read_text()), "jb-holiday") == [], f
    lib = library(tmp_path)
    assert HOLIDAY_SONGS | {"holiday"} <= set(lib.shows) and not lib.notes
    assert not lib.shows["holiday"].fits and not lib.shows["holiday"].groups      # the idle look, never a song's


def test_a_christmas_song_gets_a_holiday_show_and_other_songs_dont(tmp_path):
    lib = library(tmp_path)
    for seed in range(40):
        show, why = lib.choose(UPBEAT, "pop", ["christmas", "pop"], 0.7, seed, title="Underneath the Tree")
        assert show.name in HOLIDAY_SONGS and "christmas" in why
        assert lib.choose(UPBEAT, "pop", ["pop", "dance"], 0.7, seed, title="Dancing Queen")[0].name not in HOLIDAY_SONGS
        assert lib.pick("pop", ["pop"], 0.7, seed, title="Dancing Queen").name not in HOLIDAY_SONGS
    assert "holiday" not in lib.rotation("pop")


def test_a_song_with_no_tags_is_known_by_its_title(tmp_path):
    lib = library(tmp_path)
    assert lib.pick(None, [], 0.7, 3, title="Jingle Bell Rock").name in HOLIDAY_SONGS        # before the feel is in
    assert lib.choose(UPBEAT, None, [], 0.7, 3, title="Let It Snow! Let It Snow! Let It Snow!")[0].name in HOLIDAY_SONGS
    assert lib.choose(UPBEAT, None, [], 0.7, 3, title="Snowblind")[0].name not in HOLIDAY_SONGS
    assert lib.choose(UPBEAT, None, [], 0.7, 3, title="Hollywood Nights")[0].name not in HOLIDAY_SONGS


def test_the_song_s_feel_picks_among_the_holiday_shows(tmp_path):
    lib = library(tmp_path)
    assert lib.choose(COZY, None, ["christmas"], 0.2, 0, title="Silent Night")[0].name == "holiday-fireside"
    lively = {lib.choose(UPBEAT, None, ["christmas"], 0.8, s, title="x")[0].name for s in range(20)}
    assert lively <= {"holiday-candycane", "holiday-lights"}


def test_a_pinned_show_still_wins_and_disabled_ones_stay_off(tmp_path):
    lib = library(tmp_path, pin="oldies")
    assert lib.choose(UPBEAT, None, ["christmas"], 0.8, 0)[0].name == "oldies"
    lib = library(tmp_path, disabled=sorted(HOLIDAY_SONGS))
    assert lib.choose(UPBEAT, "pop", ["christmas"], 0.8, 0)[0].name not in HOLIDAY_SONGS


def test_holiday_is_an_idle_look_the_owner_can_choose(tmp_path):
    from services.jb_lights.audio_feed import AudioFeed
    from services.jb_lights.show.director import Director
    lib = library(tmp_path, idle="holiday")
    snap = AudioFeed(director=Director(library=lib)).snapshot(now=100.0)
    assert snap.look == "idle-show" and snap.cues.style.name == "holiday"


def test_only_these_needs_its_songs():
    d = json.loads((MODULES / "jb-holiday" / "shows" / "holiday-snow.json").read_text())
    d["fits"] = {"tags_only": True}
    assert "tags_only needs" in " ".join(styles.check(d))
    d["fits"] = {"tags_only": "yes", "titles": ["x"]}
    assert "true or false" in " ".join(styles.check(d))
    d["fits"] = {"titles": ["x"] * 21}
    assert "fits.titles" in " ".join(styles.check(d))


def test_occasion_matches_tags_then_whole_title_words():
    st = SimpleNamespace(fits={"tags_only": True, "tags": ["Christmas"], "titles": ["santa", "let it snow"]})
    assert plan.occasion(st, ["CHRISTMAS"], None) == "christmas"
    assert plan.occasion(st, [], "Santa Baby") == "santa"
    assert plan.occasion(st, [], "Santana Smooth") is None
    assert plan.occasion(st, [], "let it snow!") == "let it snow"
    assert plan.occasion(SimpleNamespace(fits={"tags": ["christmas"]}), ["christmas"], None) is None   # for any song


def cues(tier="main", move=3.3, drive=0.6, palette=((255, 0, 0), (255, 255, 255), (0, 176, 48), (255, 200, 64))):
    return SimpleNamespace(palette=palette, tier=tier, tempo=120.0, rate=1.0, move=move, level=0.6, lift=0.0,
                           character="drive", pulse={"drive": drive, "kick": drive, "snare": 0.0, "hat": 0.0,
                                                     "crash": 0.0, "offbeat": 0.0})


class Snap:
    def resample(self, n):
        return [0.5] * n


@pytest.mark.parametrize("tier", styles.TIERS)
def test_every_holiday_scene_draws_every_part(tier):
    from services.jb_lights import accent
    upper, foot, bar = Upper(accent.positions()), Foot(), Bar()
    for part, names in ((upper, ("bulbs", "snow", "candycane", "tree")), (foot, ("bulbs", "snow", "candycane", "hearth")),
                        (bar, ("bulbs", "snow", "candycane", "hearth"))):
        for name in names:
            for k in range(3):                              # a few frames, so the snow moves
                out = getattr(part, name)(cues(tier, move=k * 0.7), Snap(), k / 30, 1 / 30)
                assert len(out) == part.size, (name, part)
                assert all(0 <= v <= 255 for c in out for v in c), (name, part)
            assert any(max(c) > 30 for c in out), (name, part)       # something's lit


def test_the_tree_has_its_star_on_top_and_ornaments():
    from services.jb_lights import accent
    up = Upper(accent.positions()).holiday
    kinds = [k for k, _ in up.tree]
    assert kinds.count("star") >= 3 and kinds.count("ornament") >= 8 and kinds.count("tree") >= 15
    star_y = max(y for (k, _), (x, y) in zip(up.tree, up.xy) if k == "star")
    assert star_y < min(y for (k, _), (x, y) in zip(up.tree, up.xy) if k == "tree")


def test_bulbs_chase_in_the_verse_and_all_light_in_the_chorus():
    main = [holiday.bulb_level(cues("main", move=m), b, 0.0)[0] for m in (0, 1) for b in range(6)]
    assert min(main) < 0.2 and max(main) >= 0.8                     # every third off, moving on
    peak = [holiday.bulb_level(cues("peak"), b, 0.0)[0] for b in range(6)]
    assert min(peak) >= 0.85
    keys = holiday.keys_bulbs(cues("peak"), ROW_X, 0.0)
    assert set(keys) == set(ROW_X) and len({c for c in keys.values()}) >= 3


def test_candy_canes_line_up_across_the_cabinet_and_roll():
    pal = ((255, 0, 0), (255, 255, 255))
    assert holiday.stripe(3.0, 20.0, 0.0, pal) == holiday.stripe(3.0 + holiday.SLANT * 0 + 2 * holiday.STRIPE_IN, 20.0, 0.0, pal)
    assert holiday.stripe(3.0, 20.0, 0.0, pal) != holiday.stripe(3.0, 20.0, 1.0, pal)


def test_the_christmas_season_runs_from_after_thanksgiving_to_new_year():
    import datetime as dt
    xmas = {"from": "thanksgiving", "to": "01-01"}
    assert styles.season_day("thanksgiving", 2026) == dt.date(2026, 11, 27)     # Thanksgiving Thu Nov 26
    assert styles.season_day("thanksgiving", 2025) == dt.date(2025, 11, 28)
    assert not styles.in_season(xmas, dt.date(2026, 11, 26))                    # Thanksgiving itself
    for day in (dt.date(2026, 11, 27), dt.date(2026, 12, 20), dt.date(2026, 12, 31), dt.date(2027, 1, 1)):
        assert styles.in_season(xmas, day), day
    for day in (dt.date(2027, 1, 2), dt.date(2026, 7, 4), dt.date(2026, 10, 31)):
        assert not styles.in_season(xmas, day), day
    assert styles.in_season(None, dt.date(2026, 7, 4))                         # no season: always
    assert styles.in_season({"from": "06-01", "to": "08-31"}, dt.date(2026, 7, 4))


def test_the_holiday_idle_look_is_only_for_the_season(tmp_path):
    import datetime as dt
    lib = library(tmp_path, idle="holiday")
    assert lib.idle_show(dt.date(2026, 12, 20)).name == "holiday"
    assert lib.idle_show(dt.date(2026, 7, 4)) is None                          # the city, the waves
    assert library(tmp_path, idle="chill").idle_show(dt.date(2026, 7, 4)).name == "chill"


def test_a_bad_season_says_so():
    d = json.loads((MODULES / "jb-holiday" / "shows" / "holiday.json").read_text())
    assert styles.check(d, "jb-holiday") == []
    for bad in ({"from": "13-01", "to": "01-01"}, {"from": "easter", "to": "01-01"}, {"from": "12-01"}, "winter"):
        d["season"] = bad
        assert "season must be" in " ".join(styles.check(d, "jb-holiday")), bad
