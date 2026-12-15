"""Opening the Juk3box app on an Apple TV from the cabinet.

tvOS freezes an app that isn't on screen (another app opened, or tvOS's
own doing), and an Apple TV has no Bluetooth wake-up like the iPhone's, so
a frozen app never reconnects (owner, 2026-12-14: "the apple tv isnt
showing up as connected"). The cabinet opens it instead, over the Apple
TV's own remote-control protocol (Companion, the iPhone Remote's), with
pyatv: it wakes the Apple TV if it's asleep and brings the app to the
front, taking over whatever was on screen (owner's choice). Opened when the
Apple TV becomes the source and whenever a pick or an Apple Music request
needs the app (source.py, session_for).

The Apple TV has to trust the cabinet first: a one-time pairing where the
TV shows a 4-digit code and the owner types it in the admin (Sources >
App). The credentials are kept in apple-tv.json, per paired device.
"""

import asyncio
import json
import time
from pathlib import Path

from shared.files import write_atomic

BUNDLE_ID = "com.our-millionaireideas.juk3boxhelper"
SCAN_S = 5.0
PAIR_S = 300.0          # a code left unanswered this long is dropped


def is_tv(model) -> bool:
    return isinstance(model, str) and model.startswith("AppleTV")


def plain_ip(ip: str | None) -> str | None:
    """aiohttp's request.remote, as an address pyatv can scan."""
    if not ip:
        return None
    return ip[7:] if ip.startswith("::ffff:") else ip


class TVError(Exception):
    pass


class Pyatv:
    """The parts of pyatv used here (tests replace it). Imported when first
    used: the service starts even if the package is missing."""

    async def find(self, identifier: str | None, address: str | None):
        import pyatv
        loop = asyncio.get_running_loop()
        kw = {"hosts": [address]} if address else {}
        confs = await pyatv.scan(loop, timeout=SCAN_S, **kw)
        if identifier:
            confs = [c for c in confs if identifier in c.all_identifiers]
            if not confs and address:           # it moved: look everywhere
                confs = [c for c in await pyatv.scan(loop, timeout=SCAN_S) if identifier in c.all_identifiers]
        return confs[0] if confs else None

    async def pair_begin(self, conf, name: str):
        import pyatv
        from pyatv.const import Protocol
        pairing = await pyatv.pair(conf, Protocol.Companion, asyncio.get_running_loop(), name=name)
        await pairing.begin()
        return pairing

    async def pair_finish(self, pairing, pin: str) -> str | None:
        try:
            pairing.pin(pin)
            await pairing.finish()
            return pairing.service.credentials if pairing.has_paired else None
        finally:
            await pairing.close()

    async def pair_cancel(self, pairing) -> None:
        await pairing.close()

    async def open_app(self, conf, credentials: str, bundle: str) -> None:
        import pyatv
        from pyatv.const import PowerState, Protocol
        conf.set_credentials(Protocol.Companion, credentials)
        atv = await pyatv.connect(conf, asyncio.get_running_loop())
        try:
            if atv.power.power_state == PowerState.Off:
                await atv.power.turn_on()
            await atv.apps.launch_app(bundle)
        finally:
            atv.close()


class TVWake:
    def __init__(self, data_dir: Path, log, name: str, lib=None):
        self.path = data_dir / "apple-tv.json"
        self.log, self.name = log, name
        self.lib = lib or Pyatv()
        self.tvs: dict = self._load()           # device id -> {identifier, address, credentials, paired_at}
        self.addresses: dict[str, str] = {}     # device id -> where its app last connected from
        self.pairing = None                     # pyatv's, while a code is on the TV
        self.state: dict = {"state": "none"}    # for jukebox/jb-source-helper/tv
        self._opening: dict[str, asyncio.Task] = {}

    def _load(self) -> dict:
        try:
            data = json.loads(self.path.read_text())
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        write_atomic(self.path, json.dumps(self.tvs))

    def can_open(self, device_id: str | None) -> bool:
        return bool(device_id) and device_id in self.tvs

    def saw(self, device_id: str, ip: str | None) -> None:
        ip = plain_ip(ip)
        if ip:
            self.addresses[device_id] = ip
            tv = self.tvs.get(device_id)
            if tv and tv.get("address") != ip:
                tv["address"] = ip
                self._save()

    # -- pairing -----------------------------------------------------------

    async def pair_begin(self, device_id: str, name: str) -> None:
        await self.pair_cancel()
        address = self.addresses.get(device_id) or (self.tvs.get(device_id) or {}).get("address")
        since = time.time()                     # this attempt's, so the admin tells it from the last one
        self.state = {"state": "starting", "device_id": device_id, "name": name, "since": since}
        if not address:
            self.state = {"state": "failed", "device_id": device_id, "name": name, "since": since,
                          "message": f"Open the Juk3box app on {name} once, so the jukebox knows where it is."}
            return
        try:
            conf = await self.lib.find(None, address)
            if not conf:
                raise TVError(f"{name} didn't answer at {address}. Is it on?")
            self.pairing = await self.lib.pair_begin(conf, self.name)
        except Exception as e:
            self.log.warning("pairing with %s: %s", name, e)
            self.state = {"state": "failed", "device_id": device_id, "name": name, "since": since,
                          "message": str(e) if isinstance(e, TVError) else f"{name} wouldn't start pairing: {e}"}
            return
        self.state = {"state": "code", "device_id": device_id, "name": name, "address": address, "since": since,
                      "identifier": conf.identifier, "expires": time.time() + PAIR_S}
        self.log.info("pairing with %s: code on its screen", name)

    async def pair_finish(self, pin: str) -> None:
        s = self.state
        if s.get("state") != "code" or not self.pairing:
            return
        pairing, self.pairing = self.pairing, None
        try:
            credentials = await self.lib.pair_finish(pairing, pin)
        except Exception as e:
            self.log.warning("pairing with %s: %s", s["name"], e)
            credentials = None
        if not credentials:
            self.state = {"state": "failed", "device_id": s["device_id"], "name": s["name"], "since": s["since"],
                          "message": "That code didn't work. Close this and start again for a new one."}
            return
        self.tvs[s["device_id"]] = {"identifier": s["identifier"], "address": s["address"],
                                    "credentials": credentials, "paired_at": time.time()}
        self._save()
        self.state = {"state": "paired", "device_id": s["device_id"], "name": s["name"], "since": s["since"]}
        self.log.info("paired with %s: the jukebox can open the app", s["name"])

    async def pair_cancel(self) -> None:
        if self.pairing:
            pairing, self.pairing = self.pairing, None
            try:
                await self.lib.pair_cancel(pairing)
            except Exception:
                pass
        self.state = {"state": "none"}

    async def expire(self) -> None:
        if self.state.get("state") == "code" and time.time() > self.state.get("expires", 0):
            await self.pair_cancel()

    def forget(self, device_id: str) -> bool:
        if self.tvs.pop(device_id, None) is None:
            return False
        self._save()
        return True

    # -- opening the app -----------------------------------------------------

    async def open_app(self, device_id: str) -> None:
        """Wakes the Apple TV and brings the app to the front. Calls at the
        same time share one attempt."""
        task = self._opening.get(device_id)
        if not task or task.done():
            task = self._opening[device_id] = asyncio.create_task(self._open(device_id))
        await asyncio.shield(task)

    async def _open(self, device_id: str) -> None:
        tv = self.tvs[device_id]
        address = self.addresses.get(device_id) or tv.get("address")
        conf = await self.lib.find(tv["identifier"], address)
        if not conf:
            raise TVError("the Apple TV didn't answer")
        if conf.address and str(conf.address) != tv.get("address"):
            tv["address"] = str(conf.address)
            self._save()
        await self.lib.open_app(conf, tv["credentials"], BUNDLE_ID)
