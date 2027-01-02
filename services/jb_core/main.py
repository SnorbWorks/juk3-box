import asyncio
import json
import random
import time
from pathlib import Path

from shared import config, logging as jb_logging, setup_net
from shared.bus import Bus
from shared.files import write_atomic
from shared import selection
from shared.jb_entry.entry import Entry, EntryChanged, Rejected, Selection
from services.jb_core.end_guard import EndGuard
from services.jb_core.phone_choice import PhoneChoice
from services.jb_core.pick_doctor import HELPER_ADVICE, PickDoctor
from services.jb_core.power import MENU_TIMEOUT_S, PowerMenu
from services.jb_core.sources import HELPER, PHONE, cmd_topic, leave_action, one_song, playable, source_of
from shared.sources import registry

# Topics by declared source (shared/sources.py): a source plugs in by being
# installed, with no name of it here.
PLAY_ERRORS = registry().topics("play-error")
ONE_SONG_NOW_PLAYING = registry().topics("now-playing", one_song=True)
SOURCE_READY = registry().topics("ready", ready="topic")

SERVICE_NAME = "jb-core"
ENTRY_TIMEOUT_MS = 10000   # a waiting letter clears after this long with no digit
ENTRY_TICK_S = 0.25
# The owner's settings (jb-admin writes them): the selection format is there.
SETTINGS_PATH = Path("/var/lib/juk3-box/settings.json")
# Whether Bluetooth guests may take the jukebox (admin Sources "Sharing"
# toggle). Ours: jb-core owns arbitration, so jb-core persists it.
SHARING_PATH = Path("/var/lib/juk3-box/sharing.json")


def selection_format(path: Path = SETTINGS_PATH) -> selection.Format:
    """How this jukebox's selections are written (shared/selection.py)."""
    try:
        raw = json.loads(path.read_text()).get("selection")
    except (OSError, ValueError, AttributeError):
        raw = None
    return selection.load(raw)


def sharing_wanted(path: Path = SHARING_PATH) -> bool:
    try:
        return bool(json.loads(path.read_text()).get("on", False))
    except (OSError, ValueError, AttributeError):
        return False


def remember_sharing(on: bool, path: Path = SHARING_PATH) -> None:
    write_atomic(path, json.dumps({"on": bool(on)}))

SHUFFLE_BUFFER_TARGET = 20
SETTLE_S = 2.0            # retained messages at startup, before choosing a phone (phone_choice.py)
# Song-list states that hold the phone's songs back (see Queue.phone_ready).
SYNC_WAIT = ("connecting", "syncing", "wrong_app", "no_browse")


class Queue:
    """Owns what plays next. iOS's own shuffle/queue is never used -- every
    transition goes through our own PlayItem, always. Two tiers, checked in
    order: manual selections always drain first (so a run of manual picks
    plays back in the order they were entered), then shuffle picks (which
    keep refilling indefinitely while shuffle is active). A manual pick
    during shuffle therefore jumps ahead of it for free, without needing any
    special-case insert logic -- the shuffle tail is just still sitting
    there underneath, resuming once the manual tier empties again.
    """

    def __init__(self):
        self.manual: list[dict] = []
        self.shuffle_buffer: list[dict] = []
        self.shuffle_active = False
        # What shuffle draws from: the songs that were on the song board when
        # it was turned on (an Apple Music playlist, an artist, ...), or None
        # for the whole library. shuffle_key/from say which list that was.
        self.shuffle_pool: list[dict] | None = None
        self.shuffle_key: str | None = None
        self.shuffle_from: str | None = None
        self.library_tracks = []
        self.expected_title: str | None = None
        self.last_seen_title: str | None = None
        # Whether the phone is currently playing (from now-playing status),
        # so a selection made while idle starts right away instead of
        # waiting in the queue. Set optimistically when we command a play so
        # a second quick selection queues behind it instead of replacing it.
        self.playing = False
        # Whether the phone is there to play its songs (sources.playable);
        # a USB drive's songs are listed only while it's in, so they always can.
        self.phone_connected = False
        # Where the phone's song list stands (jb-source-phone/sync). Its songs
        # wait while it's being read: a pick sent before the list is read in
        # this connection can't play (2026-10-19).
        self.phone_sync: str | None = None
        # The same for the Juk3box Helper app (jb-source-helper/connected,
        # sync): connected means reachable, asleep included (it's woken over
        # Bluetooth LE for a pick).
        self.helper_connected = False
        self.helper_sync: str | None = None
        # Sources that say when they can play (declared "ready": "topic"):
        # their jukebox/<id>/ready, by source id. Unknown = not ready.
        self.source_ready: dict[str, bool] = {}
        # The source last told to play (sources.py): the one whose
        # now-playing counts, and the one pause/stop/resume go to. Only one
        # plays at a time -- starting the other pauses this one.
        self.active = PHONE
        # The power menu (holding Reset) holds the queue: nothing starts on
        # its own until a choice is made.
        self.held = False
        # Watches each pick until it's heard playing (pick_doctor.py).
        self.doctor = PickDoctor()
        # Which phone has the jukebox, Bluetooth or the app (phone_choice.py).
        self.choice = PhoneChoice()

    @property
    def library_tracks(self) -> list[dict]:
        return self._library_tracks

    @library_tracks.setter
    def library_tracks(self, tracks: list[dict]) -> None:
        """The library (jb-library/tracks), and with it the songs given a
        thumbs down: by title and artist, and by title alone for picks that
        carry no artist."""
        self._library_tracks = tracks
        down = [t for t in tracks if isinstance(t, dict) and t.get("thumbs_down") and t.get("title")]
        self._down = {(t["title"], (t.get("artist") or "").casefold()) for t in down}
        self._down_titles = {t["title"] for t in down}

    def thumbs_down(self, track: dict | None) -> bool:
        """A song given a thumbs down. It stays out of shuffle and albums,
        but plays when someone picks it on purpose."""
        if not track or not track.get("title"):
            return False
        artist = track.get("artist")
        if not artist:
            return track["title"] in self._down_titles
        return (track["title"], artist.casefold()) in self._down

    def drop_thumbs_down(self) -> bool:
        """Takes thumbed-down songs out of what's waiting (shuffle picks and
        album songs; single picks stay). True if anything went."""
        before = len(self.manual) + len(self.shuffle_buffer)
        self.manual = [t for t in self.manual if not (t.get("via") == "album" and self.thumbs_down(t))]
        self.shuffle_buffer = [t for t in self.shuffle_buffer if not self.thumbs_down(t)]
        if len(self.shuffle_buffer) < SHUFFLE_BUFFER_TARGET:
            self.refill_shuffle()
        return len(self.manual) + len(self.shuffle_buffer) != before

    @property
    def phone_ready(self) -> bool:
        """The phone can take a pick now. (Connected for audio only, or a
        failed read: try anyway, and jb-source-phone heals what it can.)"""
        return self.phone_connected and self.phone_sync not in SYNC_WAIT

    @property
    def helper_ready(self) -> bool:
        return self.helper_connected and self.helper_sync not in SYNC_WAIT

    def can_play(self, track: dict | None) -> bool:
        return playable(track, self.phone_ready, self.helper_ready, self.source_ready)

    def refill_shuffle(self) -> None:
        source = self.shuffle_pool if self.shuffle_pool else self.library_tracks
        pool = [t for t in source if self.can_play(t) and not self.thumbs_down(t)]
        if not self.shuffle_active or not pool:
            return
        while len(self.shuffle_buffer) < SHUFFLE_BUFFER_TARGET:
            pick = random.choice(pool)
            if len(pool) == 1:
                self.shuffle_buffer.append(pick)
                continue
            if self.shuffle_buffer and pick["title"] == self.shuffle_buffer[-1]["title"]:
                continue  # avoid an immediate repeat
            self.shuffle_buffer.append(pick)

    def shuffle_off(self) -> None:
        self.shuffle_active = False
        self.shuffle_buffer = []
        self.shuffle_pool = self.shuffle_key = self.shuffle_from = None

    def shuffle_on(self, tracks: list | None = None, key: str | None = None,
                   source: str | None = None) -> None:
        """Shuffle the songs on the song board (tracks), or the whole library
        when none are given. Turning it on again with a different list
        switches to that list: its songs replace the old shuffle picks."""
        tracks = [t for t in tracks or [] if isinstance(t, dict) and t.get("title")]
        self.shuffle_pool = tracks or None
        self.shuffle_key = (key or None) if tracks else None
        self.shuffle_from = (source or None) if tracks else None
        self.shuffle_active = True
        self.shuffle_buffer = []
        self.refill_shuffle()

    def pop_next(self) -> dict | None:
        """The next song that can play now. A phone song with no phone keeps
        its place (it plays once the phone connects) and doesn't hold up
        the drive songs behind it."""
        for tier in (self.manual, self.shuffle_buffer if self.shuffle_active else []):
            if tier is self.shuffle_buffer:
                # Shuffle picks are random anyway: drop any the phone left behind.
                tier[:] = [t for t in tier if self.can_play(t)]
                self.refill_shuffle()
            for i, track in enumerate(tier):
                if self.can_play(track):
                    return tier.pop(i)
        return None

    def upcoming(self, limit: int = 30) -> list[dict]:
        return (self.manual + self.shuffle_buffer)[:limit]


SHUFFLE_AUTOPLAY_DELAY_S = 4.0
RECONNECT_AUTOPLAY_DELAY_S = 1.5


async def try_autoplay(bus: Bus, q: Queue, log, delay: float = 0.0) -> None:
    if delay:
        await asyncio.sleep(delay)
    if q.held:
        return
    next_track = q.pop_next()
    if next_track:
        log.info("autoplay: %s", next_track["title"])
        await play_track(bus, q, next_track)
    await publish_queue(bus, q)


async def play_track(bus: Bus, q: Queue, track: dict) -> None:
    """Tell the track's source to play it. If another source was playing,
    it's paused (the phone) or stopped (a one-song source, or one that can't
    pause, such as records) first: one at a time."""
    source = source_of(track)
    if source != q.active and q.playing:
        await bus.publish(cmd_topic(q.active), {"action": leave_action(q.active)})
    q.active = source
    await bus.publish(cmd_topic(source),
                      {"action": "play_item", "item_path": track["item_path"], "title": track["title"]})
    q.expected_title = track["title"]
    q.playing = True
    q.doctor.picked(track, time.monotonic())


async def source_action(bus: Bus, q: Queue, action: str) -> None:
    """stop / pause / play (resume), to whichever source is playing."""
    await bus.publish(cmd_topic(q.active), {"action": action})


async def shuffle_autoplay(bus: Bus, q: Queue, log) -> None:
    """A few seconds after shuffle turns on, start it playing rather than
    waiting for whatever's already playing to end on its own -- gives
    immediate feedback that shuffle mode actually did something. No-ops if
    there's no phone to play through (a "connect device" notice already
    went out when shuffle was requested); the queue is left intact so it
    plays automatically once a phone actually connects (see the
    "connected" handler)."""
    await asyncio.sleep(SHUFFLE_AUTOPLAY_DELAY_S)
    # Something may have started in the meantime (e.g. a keypad pick right
    # after turning shuffle on) -- don't replace it.
    if not q.shuffle_active or q.playing:
        return
    await try_autoplay(bus, q, log)


async def publish_queue(bus: Bus, q: Queue) -> None:
    await bus.publish(
        "jukebox/jb-core/queue",
        {"shuffle_active": q.shuffle_active, "shuffle_key": q.shuffle_key,
         "shuffle_from": q.shuffle_from, "upcoming": q.upcoming()},
        retain=True,
    )


async def publish_entry_events(bus: Bus, events, log) -> None:
    """Selection entry output -> bus. The kiosk turns a selected slot into
    the track currently shown there (it owns the board's page and sort) and
    sends it back as a normal "select" command."""
    for e in events:
        if isinstance(e, EntryChanged):
            await bus.publish("jukebox/jb-core/entry", e.payload(), retain=True)
        elif isinstance(e, Selection):
            log.info("keypad selection: %s (slot %d)", e.slot, e.index)
            await bus.publish("jukebox/jb-core/selection", e.payload())
        elif isinstance(e, Rejected):
            await bus.publish("jukebox/jb-core/rejected", e.payload())


POWER_COMMANDS = {"reboot": ["systemctl", "--no-ask-password", "reboot"],
                  "shutdown": ["systemctl", "--no-ask-password", "poweroff"]}


async def publish_power(bus: Bus, state: str, **extra) -> None:
    """jukebox/jb-core/power (retained): the UI shows the menu while
    state == "menu"; "rebooting" / "shutting_down" while going down."""
    await bus.publish("jukebox/jb-core/power", {"state": state, **extra}, retain=True)


async def skip_song(bus: Bus, q: Queue, log, by: str) -> None:
    """Cancels the song and plays what's next, or stops if nothing is
    queued. `by`: "reset" (Reset held) or "phone" (the Helper app's Skip)."""
    q.expected_title = None
    # The button lights blink Reset twice for this.
    await bus.publish("jukebox/jb-core/skipped", {"by": by})
    next_track = q.pop_next()
    if next_track:
        log.info("skip (%s): cancelling the song; next: %s", by, next_track["title"])
        await play_track(bus, q, next_track)
    else:
        log.info("skip (%s): cancelling the song; nothing queued, stopping", by)
        q.doctor.forget()
        # "stop", not "pause": the song is done with, and shows as
        # nothing playing (jb-source-phone keeps the phone paused).
        await source_action(bus, q, "stop")
        q.playing = False
    await publish_queue(bus, q)


async def apply_power(bus: Bus, q: Queue, actions: list, log) -> None:
    """Carries out what PowerMenu decided (see power.py for the meanings)."""
    for act in actions:
        if act == "skip":
            await skip_song(bus, q, log, "reset")
        elif act == "pause":
            await source_action(bus, q, "pause")
        elif act == "open":
            q.held = True
            await publish_power(bus, "menu", until=time.time() + MENU_TIMEOUT_S)
        elif act == "close":
            q.held = False
            await publish_power(bus, "idle")
        elif act == "resume":
            log.info("power menu cancelled: resuming")
            await source_action(bus, q, "play")
        elif act == "clear":
            q.manual = []
            q.shuffle_off()
            await publish_queue(bus, q)
        elif act == "setup_wifi":
            # jb-netwatch turns the hotspot on (shared/setup_net.py).
            log.warning("power menu: set up Wi-Fi")
            try:
                setup_net.request("start")
            except OSError as e:
                log.error("can't start setup mode: %s", e)
        elif act in POWER_COMMANDS:
            log.warning("power menu: %s", act)
            q.doctor.forget()
            await source_action(bus, q, "pause")
            await publish_power(bus, "rebooting" if act == "reboot" else "shutting_down")
            await asyncio.sleep(1.5)  # let the screen say so
            proc = await asyncio.create_subprocess_exec(*POWER_COMMANDS[act], stderr=asyncio.subprocess.PIPE)
            _, err = await proc.communicate()
            if proc.returncode:
                log.error("%s failed: %s", act, err.decode().strip())
                await publish_power(bus, "idle", error=f"couldn't {act}")


async def power_ticks(bus: Bus, q: Queue, menu: PowerMenu, log) -> None:
    while True:
        await apply_power(bus, q, menu.tick(time.monotonic()), log)
        await asyncio.sleep(0.5)


async def entry_timeouts(bus: Bus, entry: Entry, log) -> None:
    while True:
        await publish_entry_events(bus, entry.tick(time.monotonic()), log)
        await asyncio.sleep(ENTRY_TICK_S)


async def stop_after_last_song(bus: Bus, q: Queue, guard: EndGuard, log) -> None:
    """With nothing queued, stop the playing song just before it ends, so
    iOS never moves on to a song nobody chose (end_guard.py)."""
    while True:
        await asyncio.sleep(0.1)
        title = guard.due(time.monotonic(), queue_empty=not q.upcoming() and not q.shuffle_active)
        if title and not one_song(q.active):   # a one-song source just stops; only the phone moves on
            log.info("last song ending, stopping: %s", title)
            await source_action(bus, q, "stop")
            q.playing = False
            q.expected_title = None


PICK_CHECK_S = 1.0
FAILED_PICK_PAUSE_S = 2.0   # a breath before the next song after one fails


async def autoplay_after_failure(bus: Bus, q: Queue, log) -> None:
    await asyncio.sleep(FAILED_PICK_PAUSE_S)
    if not q.playing:          # something was picked meanwhile
        await try_autoplay(bus, q, log)


async def report_pick(bus: Bus, q: Queue, verdict: dict, log) -> None:
    """A pick went wrong: say why on the screen and the keypad, keep a record
    (retained, for the admin), and if a reconnect could fix it, put the song
    back at the front of the queue so it plays when the phone is back.
    A new pick drops it again (drop_retries): what was picked last wins."""
    if not verdict.get("note"):
        log.warning("pick problem: %r: %s", verdict.get("title"), verdict["problem"])
        if verdict.get("retry"):
            q.manual.insert(0, {**verdict["track"], "retry": True})
            q.expected_title = None
            q.playing = False
            await publish_queue(bus, q)
        await bus.publish("jukebox/jb-core/pick-log", {"problems": q.doctor.log}, retain=True)
    await bus.publish("jukebox/jb-core/pick-problem", {k: v for k, v in verdict.items() if k != "track"})


async def explain_wait(bus: Bus, q: Queue, track: dict | None, log) -> None:
    """A pick that can't play yet keeps its place; say why on the screen.
    No phone: "connect a device". The song list being read: the screen
    already shows its overlay, and the pick plays when it's done. The wrong
    app (Messages): how to fix it. A song from the helper app that's out of
    reach: open the app."""
    if source_of(track) == HELPER:
        if not q.helper_connected:
            headline, advice = HELPER_ADVICE["no_answer"]
            await report_pick(bus, q, {"title": (track or {}).get("title"), "artist": (track or {}).get("artist"),
                                       "problem": "no_answer", "headline": headline, "advice": advice,
                                       "retry": False, "note": True}, log)
        else:
            log.info("holding %r until the helper app's library is read", (track or {}).get("title"))
    elif not q.phone_connected:
        await bus.publish("jukebox/jb-core/notice", {"type": "connect_device"})
    elif q.phone_sync == "wrong_app":
        q.doctor.warned_app = None
        note = q.doctor.connected(q.doctor.phone)
        if note:
            await report_pick(bus, q, {**note, "title": (track or {}).get("title")}, log)
    else:
        log.info("holding %r until the phone's song list is read", (track or {}).get("title"))


def drop_retries(q: Queue, log) -> None:
    """A song put back to retry (report_pick) gives way to a new pick: the
    owner has moved on (2026-10-19: "Dissolve" picked, the retried "Take My
    Breath" played instead)."""
    dropped = [t["title"] for t in q.manual if t.get("retry")]
    if dropped:
        log.info("new pick: dropping the retry of %s", ", ".join(dropped))
        q.manual = [t for t in q.manual if not t.get("retry")]


async def apply_choice(bus: Bus, q: Queue, actions: list, log) -> None:
    """Carries out what PhoneChoice decided: publish it, stop the old
    phone's song and drop its queued ones, connect a Bluetooth phone."""
    changed = False
    for action in actions:
        if action[0] == "changed":
            changed = True
        elif action[0] == "switched":
            old, new = action[1], action[2]
            log.info("the jukebox's phone: %s -> %s", old and old["name"], new and new["name"])
            if old:
                kind = HELPER if old["kind"] == "helper" else PHONE
                theirs = (lambda t: str(t.get("item_path", "")).startswith(old["id"] + "/")) if kind == HELPER \
                    else (lambda t: source_of(t) == PHONE)
                if q.playing and q.active == kind:
                    await source_action(bus, q, "stop")
                    q.playing = False
                    q.expected_title = None
                q.manual = [t for t in q.manual if not theirs(t)]
                q.shuffle_buffer = [t for t in q.shuffle_buffer if not theirs(t)]
                if q.active == kind:
                    q.active = HELPER if new and new["kind"] == "helper" else PHONE
                await publish_queue(bus, q)
        elif action[0] == "connect_bluetooth":
            await bus.publish("jukebox/jb-source-phone/cmd", {"action": "switch", "mac": action[1]})
    if changed:
        await bus.publish("jukebox/jb-core/source", q.choice.state(), retain=True)


async def choice_ticks(bus: Bus, q: Queue, log) -> None:
    await asyncio.sleep(SETTLE_S)
    await apply_choice(bus, q, q.choice.settled(time.monotonic()), log)
    while True:
        await asyncio.sleep(5)
        await apply_choice(bus, q, q.choice.tick(time.monotonic()), log)


async def check_picks(bus: Bus, q: Queue, log) -> None:
    while True:
        await asyncio.sleep(PICK_CHECK_S)
        verdict = q.doctor.check(time.monotonic())
        if verdict:
            await report_pick(bus, q, verdict, log)


async def main() -> None:
    log = jb_logging.setup(SERVICE_NAME)
    cfg = config.load(SERVICE_NAME)
    q = Queue()

    async with Bus(SERVICE_NAME, host=cfg["mqtt_host"], port=cfg["mqtt_port"]) as bus:
        log.info("connected to bus at %s:%s", cfg["mqtt_host"], cfg["mqtt_port"])
        messages = await bus.subscribe("jukebox/#")
        asyncio.create_task(bus.run_heartbeat())
        await publish_queue(bus, q)
        q.choice.sharing = sharing_wanted()
        await bus.publish("jukebox/jb-core/sharing", {"on": q.choice.sharing}, retain=True)
        entry = Entry(ENTRY_TIMEOUT_MS, selection_format())
        await bus.publish("jukebox/jb-core/entry", {"state": "idle", "letter": None, "reason": None}, retain=True)
        asyncio.create_task(entry_timeouts(bus, entry, log))
        menu = PowerMenu()
        await publish_power(bus, "idle")
        asyncio.create_task(power_ticks(bus, q, menu, log))
        guard = EndGuard()
        asyncio.create_task(stop_after_last_song(bus, q, guard, log))
        asyncio.create_task(check_picks(bus, q, log))
        asyncio.create_task(choice_ticks(bus, q, log))

        async for topic, payload in messages:
            if topic == "jukebox/jb-admin/changed":
                # The owner may have changed the selection format (the
                # controls step): the keys follow it at once.
                fmt = selection_format()
                if fmt.spec != entry.fmt.spec:
                    log.info("selection format: %s", fmt.describe())
                    await publish_entry_events(bus, entry.set_format(fmt), log)

            elif topic == "jukebox/jb-input/key":
                # Keypad letters and digits -> slot selections (letter first).
                await publish_entry_events(bus, entry.key(payload["key"], time.monotonic()), log)

            elif topic == "jukebox/jb-input/gesture":
                # Reset: a click cancels a waiting letter (the board mark and the
                # button lights both follow jukebox/jb-core/entry) or the power
                # menu; holding it cancels the song or opens the menu (power.py).
                if payload.get("control") == "reset":
                    gesture, now = payload.get("gesture"), time.monotonic()
                    if gesture == "click":
                        await apply_power(bus, q, menu.reset_click(), log)
                        await publish_entry_events(bus, entry.cancel(now), log)
                    elif gesture == "hold":
                        await apply_power(bus, q, menu.hold(now, q.playing), log)
                    elif gesture == "long_hold":
                        await apply_power(bus, q, menu.long_hold(now, q.playing), log)

            elif topic == "jukebox/jb-library/tracks":
                q.library_tracks = payload.get("tracks", [])
                if q.drop_thumbs_down():   # a thumbs down just given
                    await publish_queue(bus, q)

            elif topic == "jukebox/jb-source-phone/phones":
                q.choice.bluetooth_phones(payload.get("phones") or [])

            elif topic == "jukebox/jb-source-phone/forgotten":
                if payload.get("mac"):
                    await apply_choice(bus, q, q.choice.forgotten(payload["mac"], time.monotonic()), log)

            elif topic == "jukebox/jb-core/source":
                q.choice.restore(payload, time.monotonic())   # ours, retained: after a restart

            elif topic == "jukebox/jb-source-phone/connected":
                await apply_choice(bus, q, q.choice.bluetooth(payload, time.monotonic()), log)
                was_connected = q.phone_connected
                had_controls = q.doctor.phone.get("controls") is not False
                q.phone_connected = bool(payload.get("connected"))
                note = q.doctor.connected(payload)
                if note:
                    # Connected, but presenting Messages (say) instead of Music.
                    log.info("phone connected presenting %r, not Music", payload.get("app"))
                    await report_pick(bus, q, note, log)
                # Back with controls after an audio-only spell (Bluetooth
                # turned off and on at the phone) counts as coming back.
                back = q.phone_connected and payload.get("controls") is not False and (
                    not was_connected or not had_controls)
                # Don't fight whatever's already playing on a fresh
                # (re)connect -- re-establish baseline on the next
                # now-playing update instead of treating it as an
                # unexpected change to override.
                q.expected_title = None
                q.last_seen_title = None
                # If something got queued up while disconnected (a manual
                # pick, or shuffle turned on with nothing to play through),
                # start it now that a phone actually exists to play it on.
                # (Not over a drive song that's playing: it plays on.)
                if back and not q.playing and (
                    q.manual or (q.shuffle_active and q.shuffle_buffer)
                ):
                    asyncio.create_task(try_autoplay(bus, q, log, delay=RECONNECT_AUTOPLAY_DELAY_S))

            elif topic in PLAY_ERRORS:
                # The commanded track never actually started (e.g. a stale
                # item_path from a library snapshot crawled before the last
                # AVRCP reconnect) -- don't sit believing it's "now playing"
                # forever. Drop the expectation and try the next queued track.
                log.warning("play_item failed on the bus, advancing queue: %r", payload.get("item_path"))
                q.expected_title = None
                q.playing = False
                verdict = q.doctor.failed(payload, time.monotonic())
                if q.doctor.stuck:
                    # Song after song failing: stop, rather than feed a phone
                    # that won't play anything the whole shuffle (2026-10-18:
                    # 3,000 songs in two minutes, and Reset couldn't get a
                    # word in). Manual picks keep their place.
                    log.warning("%d picks failed in a row: stopping, shuffle off", q.doctor.in_row)
                    q.shuffle_off()
                    await report_pick(bus, q, q.doctor.stuck_verdict(), log)
                    await publish_queue(bus, q)
                else:
                    if verdict:
                        await report_pick(bus, q, verdict, log)
                    if not (verdict and verdict.get("retry")):
                        asyncio.create_task(autoplay_after_failure(bus, q, log))

            elif topic == "jukebox/jb-source-phone/sync":
                # The song list is read: whatever waited for it plays now.
                was_ready = q.phone_ready
                q.phone_sync = payload.get("state")
                if q.phone_ready and not was_ready and not q.playing and (
                    q.manual or q.shuffle_active
                ):
                    log.info("phone's song list is ready: playing what waited")
                    asyncio.create_task(try_autoplay(bus, q, log, delay=RECONNECT_AUTOPLAY_DELAY_S))

            elif topic in ("jukebox/jb-source-helper/connected", "jukebox/jb-source-helper/sync"):
                # The Juk3box Helper app: whatever waited for it plays once
                # it's reachable with its library read.
                was_ready = q.helper_ready
                if topic.endswith("/connected"):
                    q.helper_connected = bool(payload.get("connected"))
                    await apply_choice(bus, q, q.choice.helper(payload, time.monotonic()), log)
                else:
                    q.helper_sync = payload.get("state")
                if q.helper_ready and not was_ready and not q.playing and (
                    q.manual or q.shuffle_active
                ):
                    log.info("the helper app is ready: playing what waited")
                    asyncio.create_task(try_autoplay(bus, q, log, delay=RECONNECT_AUTOPLAY_DELAY_S))

            elif topic == "jukebox/jb-source-phone/pick-problem":
                note = q.doctor.source_says(payload, time.monotonic())
                if note:
                    await report_pick(bus, q, note, log)

            elif topic == "jukebox/jb-audio/state":
                q.doctor.audio = payload

            elif topic == "jukebox/jb-core/pick-log":
                # Our own record, retained: pick it back up after a restart.
                if not q.doctor.log:
                    q.doctor.log = list(payload.get("problems") or [])

            elif topic == "jukebox/analysis/audio/fast":
                q.doctor.sound(time.monotonic())

            elif topic in SOURCE_READY:
                # A source that says when it can play (records: not while
                # the 440 is in Program mode). Whatever waited plays once
                # it's ready.
                sid = SOURCE_READY[topic]
                was_ready = q.source_ready.get(sid, False)
                q.source_ready[sid] = bool((payload or {}).get("ready"))
                if q.source_ready[sid] and not was_ready and not q.playing and (q.manual or q.shuffle_active):
                    log.info("%s is ready: playing what waited", sid)
                    asyncio.create_task(try_autoplay(bus, q, log, delay=RECONNECT_AUTOPLAY_DELAY_S))

            elif topic in ONE_SONG_NOW_PLAYING:
                # A one-song source (a drive song, the helper app, a record).
                # When it ends, it just stops (no auto-advance to fight):
                # play what's next, if anything.
                source = ONE_SONG_NOW_PLAYING[topic]
                if q.active != source:
                    if payload.get("ended"):
                        log.info("%s song ended, but another source is playing", source)
                    continue
                q.doctor.heard(payload.get("title"), payload.get("status"), time.monotonic())
                q.playing = payload.get("status") == "playing"
                if payload.get("ended"):
                    log.info("%s song ended (%d queued)", source, len(q.upcoming()))
                    q.playing = False
                    q.expected_title = None
                    await try_autoplay(bus, q, log)
                    await publish_queue(bus, q)

            elif topic == "jukebox/jb-source-phone/now-playing":
                # While a drive song plays the phone sits paused; what it
                # reports then doesn't matter.
                if q.active != PHONE:
                    continue
                now_m = time.monotonic()
                title = payload.get("title")
                # The song that was playing stopped at its very end, and
                # it's no song of ours on its way in (a pick or a skip):
                # the phone reached the end of its own list and stopped
                # there, so no title change will come to take over from.
                # What's waiting plays now (2026-11-01: a pick waited six
                # minutes behind a song the owner had played in Music).
                stopped_at_end = (q.playing and payload.get("status") in ("paused", "stopped")
                                  and guard.near_end(now_m) and title in (None, q.last_seen_title)
                                  and q.expected_title in (None, q.last_seen_title))
                guard.update(payload, now_m)
                q.playing = payload.get("status") == "playing"
                q.doctor.heard(title, payload.get("status"), now_m)
                if stopped_at_end and not q.held and q.upcoming():
                    log.info("the phone stopped at the end of %r: playing what's next", q.last_seen_title)
                    q.expected_title = None
                    await try_autoplay(bus, q, log)
                    continue
                if not title:
                    continue
                if q.last_seen_title is None:
                    # First observation since startup/reconnect: just
                    # establish the baseline, nothing to override yet.
                    q.last_seen_title = title
                    q.expected_title = title
                    continue
                if title == q.last_seen_title:
                    continue
                q.last_seen_title = title
                if q.expected_title is not None and title == q.expected_title:
                    continue  # our own commanded change taking effect
                # The track changed without our say-so (iOS auto-advanced
                # on its own) -- take over if we have anything queued.
                # While the power menu is open nothing new should play.
                next_track = None if q.held else q.pop_next()
                if next_track:
                    log.info("overriding auto-advance with queued track: %s", next_track["title"])
                    await play_track(bus, q, next_track)
                else:
                    # Nothing queued -- a jukebox with nothing left to play
                    # should stop, not silently keep going with whatever
                    # iOS auto-advanced to on its own (that's exactly the
                    # "iOS's queue is never used" principle this whole
                    # service exists to enforce).
                    # "stop", not "pause": the song iOS jumped to was never
                    # chosen, so it's paused AND cleared -- the screen shows
                    # nothing playing, as when Reset cancels the last song.
                    log.info("queue empty, stopping instead of letting iOS auto-advance run")
                    await source_action(bus, q, "stop")
                    q.playing = False
                    q.expected_title = None
                await publish_queue(bus, q)

            elif topic == "jukebox/jb-core/cmd":
                action = payload.get("action")
                if action == "select":
                    track = payload.get("track")
                    if track:
                        drop_retries(q, log)
                        q.manual.append(track)
                        q.doctor.in_row = 0       # a fresh try
                        log.info("queued manual selection: %s", track.get("title"))
                        if not q.can_play(track):
                            await explain_wait(bus, q, track, log)
                            await publish_queue(bus, q)
                        elif not q.playing:
                            # Idle jukebox: a selection starts playing now,
                            # rather than waiting for a track to end.
                            await try_autoplay(bus, q, log)
                        else:
                            await publish_queue(bus, q)
                elif action == "select_album":
                    # Picking an album queues its songs in album order (the
                    # user's design); like a single pick, they start now if
                    # nothing is playing, else wait their turn.
                    # Thumbed-down songs are left out (marked "via" album, so
                    # one thumbed down later goes too); a pick of the song
                    # on its own still plays it.
                    tracks = [{**t, "via": "album"} for t in payload.get("tracks") or []
                              if isinstance(t, dict) and not q.thumbs_down(t)]
                    if tracks:
                        drop_retries(q, log)
                        q.manual.extend(tracks)
                        q.doctor.in_row = 0
                        log.info("queued album %r: %d songs", payload.get("album"), len(tracks))
                        if not q.can_play(tracks[0]):
                            await explain_wait(bus, q, tracks[0], log)
                            await publish_queue(bus, q)
                        elif not q.playing:
                            await try_autoplay(bus, q, log)
                        else:
                            await publish_queue(bus, q)
                elif action == "shuffle_on":
                    # tracks: the songs on the song board (the kiosk sends
                    # them when it shows a list: an Apple Music playlist, an
                    # artist, Top 100 ...); none = the whole library.
                    q.shuffle_on(payload.get("tracks"), payload.get("key"), payload.get("from"))
                    log.info("shuffle on: %s (%d songs)", q.shuffle_from or "whole library",
                             len(q.shuffle_pool or q.library_tracks))
                    await publish_queue(bus, q)
                    if q.shuffle_buffer:   # something it can play (sources.playable)
                        asyncio.create_task(shuffle_autoplay(bus, q, log))
                    else:
                        await explain_wait(bus, q, None, log)
                elif action == "shuffle_off":
                    q.shuffle_off()
                    await publish_queue(bus, q)
                elif action == "skip":
                    # The Helper app's Skip (jb-source-helper passes it on).
                    # Only while a song plays, and not while the power menu
                    # holds the jukebox.
                    if q.playing and not q.held:
                        await skip_song(bus, q, log, str(payload.get("by") or "phone"))
                elif action == "power":
                    await apply_power(bus, q, menu.choose(payload.get("choice", "")), log)
                elif action == "use_source" and isinstance(payload.get("id"), str):
                    # The cabinet's Sources button, the offer popup, or the admin.
                    await apply_choice(bus, q, q.choice.use(payload["id"], time.monotonic()), log)
                elif action == "decline_source":
                    await apply_choice(bus, q, q.choice.decline(), log)
                elif action == "set_sharing":
                    # Admin Sources "Sharing" toggle: remember it, tell everyone,
                    # and re-settle (a guest with the jukebox is handed off when
                    # sharing turns off).
                    on = bool(payload.get("on"))
                    remember_sharing(on)
                    await bus.publish("jukebox/jb-core/sharing", {"on": on}, retain=True)
                    await apply_choice(bus, q, q.choice.set_sharing(on, time.monotonic()), log)
                else:
                    log.warning("unknown jb-core command: %r", action)


if __name__ == "__main__":
    asyncio.run(main())
