"""Declared sources (shared/sources.py): a source plugs in through its module.json."""
import json

from services.jb_core import sources as core
from shared.sources import BUILT_IN, load

RECORDS = {
    "contract": 1, "id": "jb-source-records", "name": "Records", "version": "0.1.0",
    "roles": ["source"],
    "source": {"prefix": "record:", "one_song": True, "pause": False, "ready": "topic",
               "library": "whole", "kind": "vinyl", "label": "Vinyl"},
}


def write(folder, manifest, name=None):
    d = folder / (name or manifest["id"].replace("-", "_"))
    d.mkdir(parents=True)
    (d / "module.json").write_text(json.dumps(manifest))


def test_the_built_in_sources_declare_themselves():
    reg = load([BUILT_IN])
    assert reg.default.id == "jb-source-phone"
    assert reg.source_of({"item_path": "drive:6AD0/Music/a.mp3"}) == "jb-source-local"
    assert reg.source_of({"item_path": "helper:abc/123"}) == "jb-source-helper"
    assert reg.source_of({"item_path": "/org/bluez/hci0/dev_X/player0/item7"}) == "jb-source-phone"
    assert reg.get("jb-source-phone").leave_action == "pause"
    assert reg.get("jb-source-local").leave_action == "stop"
    # No declaration in these manifests came from the fallback table.
    for s in reg:
        assert json.loads((BUILT_IN / s.id.replace("-", "_") / "module.json").read_text())["source"]


def test_a_new_source_plugs_in_by_being_installed(tmp_path):
    builtin, installed = tmp_path / "services", tmp_path / "modules"
    write(installed, RECORDS)
    reg = load([BUILT_IN, installed])
    rec = reg.get("jb-source-records")
    assert reg.source_of({"item_path": "record:A3"}) == "jb-source-records"
    assert rec.leave_action == "stop"            # a record can't pause
    assert reg.topics("now-playing", one_song=True)["jukebox/jb-source-records/now-playing"] == rec.id
    assert reg.topics("ready", ready="topic") == {"jukebox/jb-source-records/ready": rec.id}
    assert reg.topics("library", library="whole") == {"jukebox/jb-source-records/library": rec.id}
    assert "jukebox/jb-source-records/play-error" in reg.topics("play-error")


def test_core_routes_and_readiness_follow_the_declaration(tmp_path):
    write(tmp_path, RECORDS)
    reg = load([BUILT_IN, tmp_path])
    rec = {"title": "Dancing Queen", "item_path": "record:A1"}
    assert core.source_of(rec, reg) == "jb-source-records"
    assert core.one_song("jb-source-records", reg)
    assert core.leave_action("jb-source-records", reg) == "stop"
    # "topic": not ready until the source says so, and no phone needed.
    assert not core.playable(rec, phone_ready=True, sources=reg)
    assert core.playable(rec, phone_ready=False, ready={"jb-source-records": True}, sources=reg)
    assert not core.playable(rec, phone_ready=True, ready={"jb-source-records": False}, sources=reg)


def test_an_installed_module_cant_take_a_built_in_prefix_or_the_default(tmp_path):
    write(tmp_path, {**RECORDS, "id": "jb-thief", "source": {"prefix": "drive:"}})
    write(tmp_path, {**RECORDS, "id": "jb-usurper", "source": {"default": True}})
    reg = load([BUILT_IN, tmp_path])
    assert reg.get("jb-thief") is None and reg.get("jb-usurper") is None
    assert reg.source_of({"item_path": "drive:X/a.mp3"}) == "jb-source-local"
    assert reg.default.id == "jb-source-phone"


def test_a_source_must_say_what_it_plays_and_bad_manifests_are_skipped(tmp_path):
    write(tmp_path, {**RECORDS, "id": "jb-vague", "source": {"one_song": True}})
    write(tmp_path, {**RECORDS, "id": "jb-not-a-source", "roles": ["service"]})
    (tmp_path / "broken").mkdir()
    (tmp_path / "broken" / "module.json").write_text("{not json")
    reg = load([BUILT_IN, tmp_path])
    assert {s.id for s in reg} == {"jb-source-phone", "jb-source-local", "jb-source-helper"}


def test_the_reference_sources_survive_an_unreadable_folder(tmp_path):
    reg = load([tmp_path / "nowhere"])
    assert reg.default.id == "jb-source-phone"
    assert reg.source_of({"item_path": "drive:X/a"}) == "jb-source-local"


def test_the_longest_prefix_wins(tmp_path):
    write(tmp_path, {**RECORDS, "id": "jb-r", "source": {"prefix": "r:"}})
    write(tmp_path, {**RECORDS, "id": "jb-rec", "source": {"prefix": "rec:"}})
    reg = load([BUILT_IN, tmp_path])
    assert reg.source_of({"item_path": "rec:1"}) == "jb-rec"
    assert reg.source_of({"item_path": "r:1"}) == "jb-r"
