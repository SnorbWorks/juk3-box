"""The cabinet opens the Juk3box app on a paired Apple TV (tv.py) when the
Apple TV becomes the source and when a pick needs the app."""

import asyncio
import logging

import pytest

from services.jb_source_helper import tv as tvwake
from services.jb_source_helper.phones import Phones
from services.jb_source_helper.tests.test_helper import RecordingBus, connect, run
from services.jb_source_helper.tv import TVWake


class Conf:
    def __init__(self, address="10.0.0.106", identifier="F6:2C"):
        self.address, self.identifier, self.all_identifiers = address, identifier, [identifier]


class FakeLib:
    """pyatv, as a test drives it."""

    def __init__(self, pin="0907", answers=True, opens=True):
        self.pin, self.answers, self.opens = pin, answers, opens
        self.opened = []
        self.on_open = None                 # what "the app came to the front" does in a test

    async def find(self, identifier, address):
        return Conf(address) if self.answers else None

    async def pair_begin(self, conf, name):
        self.paired_as = name
        return "pairing"

    async def pair_finish(self, pairing, pin):
        return "creds" if pin == self.pin else None

    async def pair_cancel(self, pairing):
        pass

    async def open_app(self, conf, credentials, bundle):
        assert credentials == "creds" and bundle == tvwake.BUNDLE_ID
        await asyncio.sleep(0.05)
        if not self.opens:
            raise RuntimeError("refused")
        self.opened.append(conf.address)
        if self.on_open:
            asyncio.create_task(self.on_open())


def test_pairing_keeps_the_credentials_and_a_wrong_code_fails(tmp_path):
    async def go():
        lib = FakeLib()
        t = TVWake(tmp_path, logging.getLogger("t"), "Juk3box", lib)
        await t.pair_begin("tv-1", "Apple TV")
        assert t.state["state"] == "failed" and "Open the Juk3box app" in t.state["message"]   # never connected
        t.saw("tv-1", "::ffff:10.0.0.106")
        await t.pair_begin("tv-1", "Apple TV")
        assert t.state["state"] == "code" and t.state["address"] == "10.0.0.106"
        await t.pair_finish("1111")
        assert t.state["state"] == "failed" and not t.can_open("tv-1")
        await t.pair_begin("tv-1", "Apple TV")
        await t.pair_finish("0907")
        assert t.state["state"] == "paired" and t.can_open("tv-1")
        again = TVWake(tmp_path, logging.getLogger("t"), "Juk3box", lib)        # kept across restarts
        assert again.can_open("tv-1") and again.tvs["tv-1"]["credentials"] == "creds"
        assert again.forget("tv-1") and not again.can_open("tv-1")
    asyncio.run(go())


def test_an_apple_tv_that_doesnt_answer_fails_pairing_with_a_reason(tmp_path):
    async def go():
        t = TVWake(tmp_path, logging.getLogger("t"), "Juk3box", FakeLib(answers=False))
        t.saw("tv-1", "10.0.0.106")
        await t.pair_begin("tv-1", "Apple TV")
        assert t.state["state"] == "failed" and "didn't answer" in t.state["message"]
    asyncio.run(go())


def paired_tv(helper, lib, tmp_path):
    helper.tv = TVWake(tmp_path, logging.getLogger("t"), "Juk3box", lib)
    helper.tv.tvs["tv-1"] = {"identifier": "F6:2C", "address": "10.0.0.106", "credentials": "creds"}
    return helper.phones.add("tv-1", "Apple TV", "AppleTV6,2")


async def tv_app(client, token):
    """The Apple TV's app connecting: welcome, then its library request."""
    app = await connect(client, token, device="tv-1")
    assert (await app.get())["type"] == "welcome"
    return app


def test_choosing_the_apple_tv_opens_its_app_which_then_syncs(tmp_path):
    async def check(client, helper, bus):
        lib = FakeLib()
        token = paired_tv(helper, lib, tmp_path)
        apps = []

        async def comes_up():
            apps.append(await tv_app(client, token))
        lib.on_open = comes_up
        await helper.follow_choice({"active": {"kind": "helper", "id": "helper:tv-1", "name": "Apple TV"}})
        await asyncio.sleep(0.3)
        assert lib.opened == ["10.0.0.106"] and apps
        request = await apps[0].get()
        assert request["type"] == "request_library"
        phone = bus.last("connected")["phones"][0]
        assert phone["tv"] and phone["opens_app"] and phone["awake"]
    run(tmp_path, check)


def test_a_pick_for_a_frozen_apple_tv_app_opens_it_and_then_plays(tmp_path):
    async def check(client, helper, bus):
        lib = FakeLib()
        token = paired_tv(helper, lib, tmp_path)
        helper.active = "tv-1"
        assert helper.reachable("tv-1")                 # no session, no Bluetooth: still here
        apps = []

        async def comes_up():
            apps.append(await tv_app(client, token))
        lib.on_open = comes_up
        pick = asyncio.create_task(helper.command({"action": "play_item", "item_path": "helper:tv-1/i.1",
                                                   "title": "Moon River"}))
        await asyncio.sleep(0.3)
        assert apps
        app = apps[0]
        m = await app.get()
        while m["type"] != "play":                      # its library request comes first
            m = await app.get()
        assert m["payload"] == {"itemId": "i.1", "kind": "song"}
        await app.send("ack", {}, m["id"])
        await pick
        assert lib.opened == ["10.0.0.106"] and bus.last("play-error") is None
    run(tmp_path, check)


def test_two_requests_at_once_open_the_app_once(tmp_path):
    async def check(client, helper, bus):
        lib = FakeLib()
        token = paired_tv(helper, lib, tmp_path)

        async def comes_up():
            await tv_app(client, token)
        lib.on_open = comes_up
        a, b = await asyncio.gather(helper.session_for("tv-1"), helper.session_for("tv-1"))
        assert a is b and lib.opened == ["10.0.0.106"]
    run(tmp_path, check)


def test_an_apple_tv_that_wont_open_the_app_fails_the_pick(tmp_path):
    async def check(client, helper, bus):
        paired_tv(helper, FakeLib(opens=False), tmp_path)
        helper.active = "tv-1"
        await helper.command({"action": "play_item", "item_path": "helper:tv-1/i.1", "title": "Moon River"})
        assert bus.last("play-error")["reason"] == "no_answer"
    run(tmp_path, check)


def test_the_admin_pairs_the_apple_tv_through_commands(tmp_path):
    async def check(client, helper, bus):
        lib = FakeLib()
        helper.tv = TVWake(tmp_path, logging.getLogger("t"), "Juk3box", lib)
        token = helper.phones.add("tv-1", "Apple TV", "AppleTV6,2")
        app = await tv_app(client, token)               # it connected once: the cabinet knows where it is
        await helper.command({"action": "tv_pair", "device_id": "tv-1"})
        assert bus.last("tv")["state"] == "code" and lib.paired_as == "Juk3box"
        await helper.command({"action": "tv_pin", "pin": "0907"})
        assert bus.last("tv")["state"] == "paired"
        assert bus.last("connected")["phones"][0]["opens_app"]
        await helper.command({"action": "tv_forget", "device_id": "tv-1"})
        assert not bus.last("connected")["phones"][0]["opens_app"]
        await app.ws.close()
    run(tmp_path, check)


def test_an_iphone_cant_be_paired_as_an_apple_tv(tmp_path):
    async def check(client, helper, bus):
        helper.tv = TVWake(tmp_path, logging.getLogger("t"), "Juk3box", FakeLib())
        helper.phones.add("dev-1", "Alex's iPhone", "iPhone17,1")
        helper.tv.saw("dev-1", "10.0.0.50")
        await helper.command({"action": "tv_pair", "device_id": "dev-1"})
        assert helper.tv.state == {"state": "none"}
    run(tmp_path, check)
