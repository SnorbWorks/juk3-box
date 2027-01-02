"""deploy/jb-update's own parts (signatures with the real openssl), and the
admin's Updates routes."""

import asyncio
import importlib.machinery
import importlib.util
import io
import json
import logging
import os
import subprocess
import tarfile
import time
from pathlib import Path

import pytest
from aiohttp.test_utils import TestClient, TestServer

from services.jb_admin import main
from services.jb_admin.tests.test_admin import H, config

SCRIPT = Path(__file__).resolve().parents[3] / "deploy" / "jb-update"
loader = importlib.machinery.SourceFileLoader("jb_update", str(SCRIPT))
spec = importlib.util.spec_from_loader("jb_update", loader)
up = importlib.util.module_from_spec(spec)
loader.exec_module(up)


def test_only_a_higher_version_is_newer():
    assert up.newer("v1.2.10", "v1.2.9")
    assert up.newer("v2.0.0", "v1.9.9")
    assert not up.newer("v1.2.3", "v1.2.3")
    assert not up.newer("v1.2.2", "v1.2.3")
    assert not up.newer("v1.3.0", None)            # a development copy never updates
    assert not up.newer("nonsense", "v1.0.0")


def test_a_copy_without_a_version_is_a_developers(tmp_path):
    assert up.current_version(tmp_path) is None
    (tmp_path / "VERSION").write_text("v0.3.1\n")
    assert up.current_version(tmp_path) == "v0.3.1"
    (tmp_path / "VERSION").write_text("main\n")
    assert up.current_version(tmp_path) is None


def keypair(tmp_path, name):
    key, pub = tmp_path / f"{name}.pem", tmp_path / f"{name}.pub"
    subprocess.run(["openssl", "genpkey", "-algorithm", "ed25519", "-out", str(key)], check=True, capture_output=True)
    subprocess.run(["openssl", "pkey", "-in", str(key), "-pubout", "-out", str(pub)], check=True, capture_output=True)
    return key, pub


def sign(key, path):
    sig = path.with_suffix(".sig")
    subprocess.run(["openssl", "pkeyutl", "-sign", "-inkey", str(key), "-rawin", "-in", str(path), "-out", str(sig)],
                   check=True, capture_output=True)
    return sig


def bundle(tmp_path, files):
    path = tmp_path / "code.tar.gz"
    with tarfile.open(path, "w:gz") as t:
        for name, text in files.items():
            data = text.encode()
            info = tarfile.TarInfo(name)
            info.size = len(data)
            t.addfile(info, io.BytesIO(data))
    return path


def test_only_a_bundle_signed_with_this_jukeboxs_key_is_taken(tmp_path):
    ours, ours_pub = keypair(tmp_path, "ours")
    theirs, _ = keypair(tmp_path, "theirs")
    b = bundle(tmp_path, {"VERSION": "v1.0.1\n"})
    sha = up.hashlib.sha256(b.read_bytes()).hexdigest()
    up.verify(b, sign(ours, b), sha, ours_pub)
    with pytest.raises(up.Failed, match="signed"):
        up.verify(b, sign(theirs, b), sha, ours_pub)
    with pytest.raises(up.Failed, match="checksum"):
        up.verify(b, sign(ours, b), "0" * 64, ours_pub)


def test_unpacking_keeps_everything_inside(tmp_path):
    good = bundle(tmp_path, {"VERSION": "v1.0.1\n", "services/x.py": "print(1)\n"})
    up.unpack(good, tmp_path / "new")
    assert (tmp_path / "new" / "services" / "x.py").is_file()
    bad = bundle(tmp_path, {"../escape.txt": "no"})
    with pytest.raises(Exception):
        up.unpack(bad, tmp_path / "new2")
    assert not (tmp_path / "escape.txt").exists()


def test_swapping_in_and_back_moves_the_python_packages(tmp_path, monkeypatch):
    repo, prev, new = tmp_path / "juk3-box", tmp_path / "juk3-box.prev", tmp_path / "juk3-box.new"
    monkeypatch.setattr(up, "REPO", repo)
    monkeypatch.setattr(up, "PREV", prev)
    (repo / "venv").mkdir(parents=True)
    (repo / "VERSION").write_text("v1.0.0\n")
    new.mkdir()
    (new / "VERSION").write_text("v1.0.1\n")
    up.swap_in(new)
    assert up.current_version(repo) == "v1.0.1" and (repo / "venv").is_dir() and not (prev / "venv").exists()
    up.swap_back()
    assert up.current_version(repo) == "v1.0.0" and (repo / "venv").is_dir() and not prev.exists()


def test_the_admin_shows_updates_and_asks_the_helper(tmp_path):
    async def go():
        folder = tmp_path / "update"
        folder.mkdir()
        (folder / "state.json").write_text(json.dumps({"current": "v1.0.0", "latest": "v1.1.0", "available": True,
                                                       "checked_at": 1, "release": {"code": "x"}}))
        app = main.build_app({**config(tmp_path), "update_dir": str(folder)}, logging.getLogger("test"), bus_enabled=False)
        admin = app[main.ADMIN_KEY]
        asked = []

        async def ctl(verb, *args, timeout=60):
            asked.append((verb, *args))
            if args == ("auto-off",):
                (folder / "settings.json").write_text('{"auto": false}')
            return "ok"
        admin.setup_ctl = ctl
        async with TestClient(TestServer(app)) as c:
            assert (await c.post("/api/setup", json={"password": "correct horse"}, headers=H)).status == 200
            u = await (await c.get("/api/update")).json()
            assert u["available"] and u["latest"] == "v1.1.0" and u["auto"] is True and "release" not in u
            assert (await c.post("/api/update/apply", json={}, headers=H)).status == 200
            r = await c.put("/api/update/auto", json={"on": False}, headers=H)
            assert (await r.json())["auto"] is False
            assert (await c.post("/api/update/reboot", json={}, headers=H)).status == 404
        assert asked == [("update", "apply"), ("update", "auto-off")]
    asyncio.run(go())


# The Updates tab: Raspberry Pi OS and everything in one place -----------------

APT_LIST = """Listing...
libssl3t64/stable-security 3.5.4-1~deb13u2 arm64 [upgradable from: 3.5.4-1~deb13u1]
chromium/stable 142.0.1-1~deb13u1+rpt1 arm64 [upgradable from: 141.0.2-1~deb13u1+rpt1]
openssl/stable-security,stable 3.5.4-1~deb13u2 arm64 [upgradable from: 3.5.4-1~deb13u1]
"""


def test_security_fixes_are_told_apart():
    security, other = up.parse_upgradable(APT_LIST)
    assert [p["name"] for p in security] == ["libssl3t64", "openssl"]
    assert other == [{"name": "chromium", "from": "141.0.2-1~deb13u1+rpt1", "to": "142.0.1-1~deb13u1+rpt1"}]


def test_whats_inside_a_release_comes_from_its_files():
    from services.jb_admin import updates
    inside = {p["name"]: p for p in updates.included()}
    assert inside["aiohttp"]["kind"] == "Python package" and inside["aiohttp"]["version"]
    assert "aiohappyeyeballs" not in inside                    # only what requirements.txt names
    assert inside["MQTT.js"]["version"].count(".") == 2 and "CircuitPython" in inside


def test_the_airplay_receiver_notes_a_newer_release_but_only_a_newer_one():
    from services.jb_admin import updates
    inside = {p["name"]: p for p in updates.included()}
    ours = inside["Shairport Sync"]["version"]
    assert inside["Shairport Sync"]["kind"] == "AirPlay 2 receiver" and "newer" not in inside["Shairport Sync"]
    assert inside["NQPTP"]["version"]
    same = {p["name"]: p for p in updates.included(airplay_upstream=ours)}
    assert "newer" not in same["Shairport Sync"]
    later = {p["name"]: p for p in updates.included(airplay_upstream="99.0")}
    assert later["Shairport Sync"]["newer"] == "99.0"
    older = {p["name"]: p for p in updates.included(airplay_upstream="4.3.7")}
    assert "newer" not in older["Shairport Sync"]


def test_the_updates_tab_and_the_dashboards_line(tmp_path, monkeypatch):
    from services.jb_admin import updates
    monkeypatch.setattr(updates, "boot_time", lambda: 1000.0)
    monkeypatch.setattr(updates, "system_versions", lambda: [{"name": "Chromium", "does": "x", "version": "142"}])

    async def go():
        folder = tmp_path / "update"
        folder.mkdir()
        state = {"current": "v1.0.0", "latest": "v1.0.0", "available": False, "checked_at": 1,
                 "os": {"checked_at": 2, "security": [{"name": "openssl", "from": "1", "to": "2"}], "other": [],
                        "restart_needed_at": 500.0}}
        (folder / "state.json").write_text(json.dumps(state))
        app = main.build_app({**config(tmp_path), "update_dir": str(folder)}, logging.getLogger("test"), bus_enabled=False)
        admin = app[main.ADMIN_KEY]
        asked = []

        async def ctl(verb, *args, timeout=60):
            asked.append((verb, *args))
            return "started"
        admin.setup_ctl = ctl
        async with TestClient(TestServer(app)) as c:
            assert (await c.post("/api/setup", json={"password": "correct horse"}, headers=H)).status == 200
            u = await (await c.get("/api/updates")).json()
            assert u["os"]["restart_needed"] is False                 # asked before this start: done
            assert u["announce"] == {"kind": "available", "text": "Ready to install: 1 security fix."}
            assert u["system"][0]["name"] == "Chromium" and u["included"]
            state["os"]["restart_needed_at"] = 2000.0
            (folder / "state.json").write_text(json.dumps(state))
            u = await (await c.get("/api/updates")).json()
            assert u["os"]["restart_needed"] is True and u["announce"]["kind"] == "restart"
            for what in ("check", "security", "all"):
                assert (await c.post(f"/api/updates/os/{what}", json={}, headers=H)).status == 200
            assert (await c.post("/api/updates/os/everything", json={}, headers=H)).status == 404
        assert asked == [("update", "os-check"), ("update", "os-security"), ("update", "os-all")]
    asyncio.run(go())


def test_the_overnight_restart_waits_for_quiet(tmp_path):
    from services.jb_admin import updates

    class Admin:
        live = {"now_playing_helper": {"status": "playing"}}
    u = updates.Updates(Admin())
    assert not u.quiet()
    Admin.live = {"now_playing_helper": {"status": "paused"}, "now_playing": {"status": "stopped"}}
    assert u.quiet()
    # Any other declared source counts too: no restart halfway through a record.
    Admin.live = {"now_playing": {"status": "stopped"}, "now_playing:jb-source-records": {"status": "playing"}}
    assert not u.quiet()


def test_the_install_queue_follows_apt():
    p = up.Progress(["libssl3t64", "openssl", "chromium"])
    states = lambda: [q["state"] for q in p.view()]
    assert states() == ["waiting"] * 3
    assert p.line("dlstatus:1:12.5:Retrieving file 1 of 3\n") and p.download == 10
    assert not p.line("dlstatus:1:13.0:Retrieving file 1 of 3\n")            # same 5% step
    assert p.line("pmstatus:libssl3t64:arm64:10:Preparing libssl3t64 (arm64)\n")
    assert states() == ["running", "waiting", "waiting"]
    p.line("pmstatus:openssl:20:Unpacking openssl (arm64)\n")              # apt unpacks ahead
    assert states() == ["waiting", "running", "waiting"]
    p.line("pmstatus:libssl3t64:arm64:40:Configuring libssl3t64 (arm64)\n")  # back to set it up
    p.line("pmstatus:libssl3t64:arm64:45:Installed libssl3t64 (arm64)\n")
    assert states() == ["done", "waiting", "waiting"]
    p.line("pmstatus:openssl:60:Configuring openssl (arm64)\n")
    p.line("pmstatus:openssl:62:Installed openssl (arm64)\n")
    p.line("pmstatus:dpkg-exec:70:Running dpkg\n")                         # not one of ours
    p.line("pmstatus:chromium:80:Installing chromium (arm64)\n")
    assert states() == ["done", "done", "running"]
    p.line("pmstatus:chromium:85:Installed chromium (arm64): 155.0\n")       # a colon in the message
    assert states() == ["done"] * 3
    assert not p.line("garbage\n") and not p.line("pmstatus:chromium:x:y\n")


# The Update now button: jb-update's steps, dated, and how the admin reads them ---

@pytest.fixture
def jb(tmp_path, monkeypatch):
    """jb-update with its files in tmp_path, its commands recorded (and the
    state's phase when each ran), never run."""
    monkeypatch.setattr(up, "DIR", tmp_path)
    monkeypatch.setattr(up, "STATE", tmp_path / "state.json")
    monkeypatch.setattr(up, "RESUME", tmp_path / "resume.json")
    ran, fail = [], set()

    def run(*cmd, check=True, **kw):
        ran.append((cmd, up.read_json(up.STATE, {}).get("phase")))
        if cmd in fail and check:
            raise subprocess.CalledProcessError(1, cmd)
        return subprocess.CompletedProcess(cmd, 0, "", "")
    monkeypatch.setattr(up, "run", run)
    monkeypatch.setattr(up, "notice", lambda *a, **k: None)   # the kiosk notice: not through run()
    monkeypatch.setattr(up, "playing", lambda: False)          # nothing playing unless a test says so
    monkeypatch.setattr(up, "NOTICE_PAUSE_S", 0)               # no real pause in tests
    up.ran, up.fail = ran, fail
    return up


OFF, ON, REBOOT = (up.ROOTFS, "off"), (up.ROOTFS, "on"), ("systemctl", "--no-block", "reboot")


def test_each_step_is_dated_and_a_crash_never_looks_still_going(jb, monkeypatch):
    monkeypatch.setattr(jb, "protected", lambda: False)
    before = time.time()
    s = jb.set_phase("downloading", error=None)
    assert s["phase"] == "downloading" and before <= s["phase_at"] <= time.time()

    def broken():
        raise RuntimeError("no disk")
    monkeypatch.setattr(jb, "check", broken)
    with pytest.raises(RuntimeError):
        jb.apply()
    s = jb.read_json(jb.STATE, {})
    assert s["phase"] is None and s["error"] == "The update stopped: no disk" and s["phase_at"] >= before
    monkeypatch.setattr(jb, "upgradable", broken)
    with pytest.raises(RuntimeError):
        jb.os_apply("security")
    o = jb.read_json(jb.STATE, {})["os"]
    assert o["phase"] is None and o["error"] == "The update stopped: no disk"


def test_a_protected_jukebox_says_so_before_it_restarts(jb, monkeypatch):
    monkeypatch.setattr(jb, "protected", lambda: True)
    monkeypatch.setattr(jb, "stage", lambda s: True)                      # downloaded and checked
    monkeypatch.setattr(jb, "check", lambda: jb.state(current="v1.0.0", latest="v1.1.0", available=True))
    s = jb.apply()
    assert s["phase"] == "to install" and s["error"] is None
    assert jb.ran == [(OFF, "to install"), (REBOOT, "to install")]       # said first: the restart can come at once
    assert jb.read_json(jb.RESUME, {})["verbs"] == [["apply"]]

    # It can't turn the protection off: nothing changed, and it says why.
    jb.forgive()                                                          # (each try counts toward the brake)
    jb.ran.clear()
    jb.fail.add(OFF)
    s = jb.apply()
    assert s["phase"] is None and s["error"].startswith("Couldn't restart to install")
    assert not jb.RESUME.exists() and [c for c, _ in jb.ran] == [OFF]
    # It can't restart: the protection goes back on.
    jb.forgive()
    jb.ran.clear()
    jb.fail.clear()
    jb.fail.add(REBOOT)
    s = jb.apply()
    assert s["phase"] is None and not jb.RESUME.exists() and [c for c, _ in jb.ran] == [OFF, REBOOT, ON]

    # Raspberry Pi OS the same way, and the nightly run with both.
    jb.forgive()
    jb.ran.clear()
    jb.fail.clear()
    pkgs = [{"name": "openssl", "from": "1", "to": "2"}]
    monkeypatch.setattr(jb, "upgradable", lambda: (pkgs, []))
    o = jb.os_apply("security")
    assert o["phase"] == "to install" and o["what"] == "security" and o["queue"] == []
    jb.restart_to_install([["apply"], ["os-apply", "security"]])
    s = jb.read_json(jb.STATE, {})
    assert s["phase"] == "to install" and s["os"]["phase"] == "to install"


def test_the_start_that_installs_says_so_until_the_last_restart(jb, monkeypatch):
    jb.state(phase="to install", phase_at=1.0)
    jb.write_json(jb.RESUME, {"verbs": [["apply"]]})
    seen = []

    def apply(then=None):
        s = jb.read_json(jb.STATE, {})
        seen.append((s["phase"], s["phase_at"] > 1.0, jb.RESUME.exists(), then))
        return jb.set_phase(then, current="v1.1.0", updated_at=time.time())
    monkeypatch.setattr(jb, "apply", apply)
    jb.resume()
    assert seen == [("starting", True, False, "protecting")]   # under way from this start before the note went
    assert jb.read_json(jb.STATE, {})["phase"] == "protecting"
    assert [c for c, _ in jb.ran] == [ON, REBOOT]

    # Even when installing fails, the protection goes back on.
    def broken(then=None):
        jb.set_phase(None, error="The update stopped: no disk")
        raise RuntimeError("no disk")
    monkeypatch.setattr(jb, "apply", broken)
    jb.write_json(jb.RESUME, {"verbs": [["apply"]]})
    jb.ran.clear()
    with pytest.raises(RuntimeError):
        jb.resume()
    s = jb.read_json(jb.STATE, {})
    assert s["phase"] == "protecting" and s["error"] and [c for c, _ in jb.ran] == [ON, REBOOT]

    # Even when the state can't be written: the note goes, the protection goes back on, it restarts.
    def full(*a, **kw):
        raise OSError("No space left on device")
    monkeypatch.setattr(jb, "set_phase", full)
    jb.write_json(jb.RESUME, {"verbs": [["apply"]]})
    jb.ran.clear()
    with pytest.raises(OSError):
        jb.resume()
    assert not jb.RESUME.exists() and [c for c, _ in jb.ran] == [ON, REBOOT]


def test_the_nightly_run_never_starts_beside_another_update(jb, monkeypatch):
    # It once started during the install after a restart to install (v0.3.1). A
    # oneshot unit is "activating" until it's done: is-active says 3, not running.
    monkeypatch.setattr(jb.os, "geteuid", lambda: 0)
    monkeypatch.setattr(jb.sys, "argv", ["jb-update", "auto"])
    monkeypatch.setattr(jb, "auto_on", lambda: False)
    states, done = {}, []
    recorded = jb.run

    def run(*cmd, check=True, **kw):
        if cmd[:2] == ("systemctl", "is-active"):
            state = states.get(cmd[2], "inactive")
            return subprocess.CompletedProcess(cmd, 0 if state == "active" else 3, state + "\n", "")
        return recorded(*cmd, check=check, **kw)
    monkeypatch.setattr(jb, "run", run)
    monkeypatch.setattr(jb, "check", lambda: done.append("check") or {})
    monkeypatch.setattr(jb, "os_check", lambda: done.append("os-check") or {})
    for unit, state in (("jb-update-resume", "activating"), ("jb-update-now", "active"), ("jb-update-os", "active")):
        states.clear()
        states[unit] = state
        with pytest.raises(SystemExit) as e:
            jb.main()
        assert e.value.code == 0 and done == [] and not jb.STATE.exists()
    states.clear()
    with pytest.raises(SystemExit) as e:
        jb.main()
    assert e.value.code == 0 and done == ["check", "os-check"]


def test_a_step_from_before_the_last_restart_is_over(tmp_path, monkeypatch):
    from services.jb_admin import updates
    now = time.time()
    monkeypatch.setattr(updates, "boot_time", lambda: now - 60)
    (tmp_path / "state.json").write_text("{}")
    live = lambda **s: updates.live_phase(s, tmp_path)
    assert live(phase="downloading", phase_at=now - 5) == "downloading"
    assert live(phase=None, phase_at=now - 5) is None
    assert live(phase="restarting", phase_at=now - 120) is None             # the restart has happened
    (tmp_path / "resume.json").write_text("{}")
    assert live(phase="to install", phase_at=now - 120) == "to install"     # ...unless one to install is to come
    (tmp_path / "resume.json").unlink()
    monkeypatch.setattr(updates, "boot_time", lambda: 0.0)
    assert live(phase="installing", phase_at=now - updates.STALE_S - 1) is None   # past jb-update's own limit
    # An older jb-update's undated step: dated by the state's last write.
    os.utime(tmp_path / "state.json", (now - 30, now - 30))
    assert live(phase="installing") == "installing"
    monkeypatch.setattr(updates, "boot_time", lambda: now - 10)
    assert live(phase="installing") is None


def test_update_now_is_starting_until_jb_update_takes_it_up(tmp_path, monkeypatch):
    from services.jb_admin import updates
    now = time.time()
    assert not updates.starting(None, None, {})
    assert updates.starting(now - 1, None, {"phase_at": now - 600})
    assert updates.starting(now - 1, None, {})                                 # never dated (an older jb-update)
    assert not updates.starting(now - 1, "downloading", {"phase_at": now})    # under way: its own step
    assert not updates.starting(now - 2, None, {"phase_at": now - 1})         # over already (nothing to install)
    assert not updates.starting(now - updates.STARTING_S - 1, None, {})       # never taken up
    monkeypatch.setattr(updates, "ssh_view", lambda: {"on": False, "keys": 0})
    monkeypatch.setattr(updates, "system_versions", lambda: [])

    async def go():
        folder = tmp_path / "update"
        folder.mkdir()
        state = {"current": "v1.0.0", "latest": "v1.1.0", "available": True, "phase": None, "phase_at": now - 600}
        (folder / "state.json").write_text(json.dumps(state))
        app = main.build_app({**config(tmp_path), "update_dir": str(folder)}, logging.getLogger("test"), bus_enabled=False)
        admin = app[main.ADMIN_KEY]

        async def ctl(verb, *args, timeout=60):
            return "started"
        admin.setup_ctl = ctl
        async with TestClient(TestServer(app)) as c:
            assert (await c.post("/api/setup", json={"password": "correct horse"}, headers=H)).status == 200
            u = await (await c.get("/api/update")).json()
            assert u["phase"] is None and u["starting"] is False
            u = await (await c.post("/api/update/apply", json={}, headers=H)).json()
            assert u["starting"] is True and u["phase"] is None
            state.update(phase="downloading", phase_at=time.time())
            (folder / "state.json").write_text(json.dumps(state))
            u = await (await c.get("/api/updates")).json()
            assert u["juk3box"]["phase"] == "downloading" and u["juk3box"]["starting"] is False
            assert u["juk3box"]["phase_at"] == state["phase_at"]
            assert (await c.post("/api/updates/os/security", json={}, headers=H)).status == 200
            u = await (await c.get("/api/updates")).json()
            assert u["os"]["starting"] is True and u["os"]["phase"] is None
    asyncio.run(go())


# The playing-gate, install-at-boot and the one-at-a-time lock -----------------

def test_auto_queues_but_holds_the_install_back_while_a_song_is_playing(jb, monkeypatch):
    monkeypatch.setattr(jb, "protected", lambda: True)
    monkeypatch.setattr(jb, "stage", lambda s: True)
    monkeypatch.setattr(jb, "check", lambda: jb.state(current="v1.0.0", latest="v1.1.0", available=True))
    monkeypatch.setattr(jb, "os_check", lambda: jb.os_state(security=[{"name": "openssl", "from": "1", "to": "2"}]))
    monkeypatch.setattr(jb, "upgradable", lambda: ([{"name": "openssl", "from": "1", "to": "2"}], []))

    # Playing: it checks and queues (the state holds the update), but doesn't restart.
    monkeypatch.setattr(jb, "playing", lambda: True)
    jb.auto_run()
    assert jb.ran == [] and not jb.RESUME.exists()
    s = jb.read_json(jb.STATE, {})
    assert s["available"] and s["os"]["security"]           # still queued for the next start

    # Nothing playing: it restarts to install both.
    monkeypatch.setattr(jb, "playing", lambda: False)
    jb.auto_run()
    assert [c for c, _ in jb.ran] == [OFF, REBOOT]
    assert jb.read_json(jb.RESUME, {})["verbs"] == [["apply"], ["os-apply", "security"]]


def test_boot_installs_only_what_was_queued_with_no_network(jb, monkeypatch):
    monkeypatch.setattr(jb, "protected", lambda: True)
    looked = []
    monkeypatch.setattr(jb, "check", lambda: looked.append("check") or {})      # must NOT be called at boot
    monkeypatch.setattr(jb, "os_check", lambda: looked.append("os-check") or {})

    # Nothing queued in the saved state: a fast, network-free start that clears the overlay.
    cleared = []
    monkeypatch.setattr(jb, "notice", lambda text=None: cleared.append(text))
    jb.state(available=False)
    jb.os_state(security=[])
    jb.boot_run()
    assert looked == [] and jb.ran == [] and cleared == [None]

    # Available but not downloaded yet: the start doesn't restart for it (it would need the network).
    jb.state(available=True, current="v1.0.0", latest="v1.1.0")
    jb.boot_run()
    assert looked == [] and jb.ran == []

    # A queued update (downloaded and checked by a prior auto run): it restarts to install it, still no network.
    staged(jb, "v1.1.0")
    jb.ran.clear()
    jb.boot_run()
    assert looked == [] and [c for c, _ in jb.ran] == [OFF, REBOOT]
    assert jb.read_json(jb.RESUME, {})["verbs"] == [["apply"]]


def test_boot_does_nothing_while_a_song_is_playing(jb, monkeypatch):
    monkeypatch.setattr(jb, "protected", lambda: True)
    monkeypatch.setattr(jb, "playing", lambda: True)
    jb.state(available=True)
    jb.boot_run()
    assert jb.ran == [] and not jb.RESUME.exists()


def test_resume_refreshes_apt_before_the_os_install(jb, monkeypatch):
    jb.write_json(jb.RESUME, {"verbs": [["os-apply", "security"]]})
    did = []
    monkeypatch.setattr(jb, "os_apply", lambda which: did.append(which) or {})
    jb.resume()
    cmds = [c for c, _ in jb.ran]
    refresh = ("apt-get", "update", "-q", "-o", "DPkg::Lock::Timeout=300")
    assert refresh in cmds and cmds.index(refresh) < cmds.index(ON)     # fresh lists before installing
    assert did == ["security"]


def test_only_one_update_operation_runs_at_a_time(jb):
    with jb.locked():
        with pytest.raises(jb.Busy):
            with jb.locked():
                pass


# Never a restart loop (v0.3.9: GitHub's 504s looped a cabinet 18 times in 9 minutes) ---

def staged(jb, version):
    d = jb.staged_dir()
    d.mkdir(parents=True, exist_ok=True)
    (d / "VERSION").write_text(version + "\n")


def test_a_download_that_fails_never_restarts(jb, monkeypatch):
    """The night of v0.3.8: GitHub answered 504. Now the download comes
    before the restart, so a failed one means no restart at all."""
    import urllib.error
    monkeypatch.setattr(jb, "protected", lambda: True)
    monkeypatch.setattr(jb, "REPO", jb.DIR / "repo")
    (jb.DIR / "repo").mkdir()
    (jb.DIR / "repo" / "VERSION").write_text("v1.0.0\n")
    release = {"code": "https://x/code.tar.gz", "signature": "https://x/code.sig", "code_sha256": "0"}
    monkeypatch.setattr(jb, "check", lambda: jb.state(current="v1.0.0", latest="v1.1.0", available=True, release=release))
    monkeypatch.setattr(jb, "os_check", lambda: jb.os_state(security=[]))
    monkeypatch.setattr(jb, "upgradable", lambda: ([], []))

    def gateway(url, dest=None):
        raise urllib.error.HTTPError(url, 504, "Gateway Time-out", None, None)
    monkeypatch.setattr(jb, "fetch", gateway)
    for _ in range(3):                           # night after night, and every start
        jb.auto_run()
        jb.boot_run()
    assert jb.ran == [] and not jb.RESUME.exists()
    s = jb.read_json(jb.STATE, {})
    assert "504" in s["error"] and s["phase"] is None and not jb.staged_dir().exists()


def test_the_start_after_the_restart_installs_whats_staged_with_no_network(jb, monkeypatch, tmp_path):
    monkeypatch.setattr(jb, "protected", lambda: False)
    repo = tmp_path / "opt" / "juk3-box"
    repo.mkdir(parents=True)
    (repo / "VERSION").write_text("v1.0.0\n")
    monkeypatch.setattr(jb, "REPO", repo)
    monkeypatch.setattr(jb, "PREV", repo.with_name("juk3-box.prev"))
    monkeypatch.setattr(jb, "NEW", repo.with_name("juk3-box.new"))
    monkeypatch.setattr(jb, "check", lambda: (_ for _ in ()).throw(AssertionError("no network here")))
    monkeypatch.setattr(jb, "install", lambda root: None)
    staged(jb, "v1.1.0")
    s = jb.apply(then="protecting")
    assert s["current"] == "v1.1.0" and s["error"] is None and s["phase"] == "protecting"
    assert (repo / "VERSION").read_text().strip() == "v1.1.0" and not jb.staged_dir().exists()


def test_each_update_gets_two_tries_then_waits_for_the_owner(jb, monkeypatch):
    """A release that won't install (it rolls back) or OS fixes apt won't take:
    two restarts to install, then held -- no loop."""
    monkeypatch.setattr(jb, "protected", lambda: True)
    jb.state(available=True, current="v1.0.0", latest="v1.1.0")
    staged(jb, "v1.1.0")
    restarts = 0
    for _ in range(5):                           # every start after a failed install
        jb.ran.clear()
        jb.boot_run()
        restarts += [c for c, _ in jb.ran].count(REBOOT)
        jb.RESUME.unlink(missing_ok=True)
    assert restarts == jb.MAX_TRIES
    assert "on hold" in jb.read_json(jb.STATE, {})["error"]
    jb.forgive()                                 # the owner's Update now
    jb.ran.clear()
    jb.boot_run()
    assert REBOOT in [c for c, _ in jb.ran]
    # A newer release is a new thing to try.
    jb.forgive()
    for _ in range(3):
        jb.boot_run()
    jb.state(latest="v1.2.0")
    staged(jb, "v1.2.0")
    monkeypatch.setattr(jb, "RESTART_WINDOW_S", 0)    # (past the brake's window)
    jb.ran.clear()
    jb.boot_run()
    assert REBOOT in [c for c, _ in jb.ran]


def test_the_brake_stops_any_run_of_restarts(jb, monkeypatch):
    jb.os_state(security=[])
    for k in range(jb.MAX_RESTARTS):
        jb.state(latest=f"v1.{k}.0")             # a different thing each time: the tries don't catch it
        jb.restart_to_install([["apply"]])
    jb.ran.clear()
    jb.state(latest="v9.0.0")
    jb.restart_to_install([["apply"]])
    s = jb.read_json(jb.STATE, {})
    assert jb.ran == [] and s["phase"] is None and s["error"].startswith("Updates are paused")
    jb.forgive()
    jb.restart_to_install([["apply"]])
    assert [c for c, _ in jb.ran] == [OFF, REBOOT]
