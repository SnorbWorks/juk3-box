"""Holiday Lights: Christmas and winter holiday light shows (shows/*.json,
listed in module.json; jb-lights reads them from the manifest,
docs/contracts/lights.md "Shows") and snow on the screen.

The program's job is the snow (docs/contracts/installed-modules.md,
"Screen effects"): in the Christmas season (the day after Thanksgiving to
New Year's Day), with the owner's "Snow on the screen" on, it asks the
kiosk for its snow effect, retained on jukebox/jb-holiday/screen/effect,
and turns it off again outside it. With Weather installed and "Heavier when
it snows outside" on, it's heavy snow while it's snowing where the jukebox
is. The kiosk shows the snow only while this program's heartbeat is
fresh, so a module that's stopped or removed takes its snow with it.
"""

import asyncio
import datetime
import json
import logging
from pathlib import Path

from shared.bus import Bus
from shared.module_sdk import module_id, settings

MODULE = module_id() or "jb-holiday"
EFFECT_TOPIC = f"jukebox/{MODULE}/screen/effect"
WEATHER_TOPIC = "jukebox/jb-weather/current"
CHANGED_TOPIC = "jukebox/jb-admin/changed"
MANIFEST = json.loads((Path(__file__).parent / "module.json").read_text())
DEFAULTS = {k: v.get("default") for k, v in MANIFEST.get("owner_settings", {}).items()}
SNOW_CODES = {71, 73, 75, 77, 85, 86}        # WMO weather codes for snow (Open-Meteo)
CHECK_S = 15 * 60                            # the date can roll into the season overnight

log = logging.getLogger(MODULE)


def thanksgiving_after(year: int) -> datetime.date:
    """The day after US Thanksgiving (the fourth Thursday of November)."""
    nov1 = datetime.date(year, 11, 1)
    return nov1 + datetime.timedelta(days=(3 - nov1.weekday()) % 7 + 22)


def in_season(today: datetime.date) -> bool:
    """The day after Thanksgiving to New Year's Day, both included."""
    return (today.month, today.day) == (1, 1) or today >= thanksgiving_after(today.year)


def effect(s: dict, today: datetime.date, weather: dict | None) -> dict:
    """What the screen should show."""
    if not s.get("screen-snow", True) or not in_season(today):
        return {"v": 1, "effect": None}
    amount = s.get("snow-amount") if s.get("snow-amount") in ("light", "normal", "heavy") else "normal"
    if s.get("follow-weather", True) and weather and weather.get("code") in SNOW_CODES:
        amount = "heavy"
    return {"v": 1, "effect": "snow", "amount": amount}


async def run() -> None:
    while True:
        try:
            async with Bus(MODULE) as bus:
                heartbeat = asyncio.create_task(bus.run_heartbeat())
                weather: dict | None = None
                last = None
                messages = await bus.subscribe(CHANGED_TOPIC)
                await bus.subscribe(WEATHER_TOPIC)
                wake = asyncio.Event()

                async def listen():
                    nonlocal weather
                    async for topic, payload in messages:
                        if topic == WEATHER_TOPIC and isinstance(payload, dict):
                            weather = payload
                            wake.set()
                        elif topic == CHANGED_TOPIC and f"module:{MODULE}" in (payload.get("what") or []):
                            wake.set()

                listener = asyncio.create_task(listen())
                try:
                    while True:
                        want = effect(settings(DEFAULTS), datetime.date.today(), weather)
                        if want != last:
                            await bus.publish(EFFECT_TOPIC, want, retain=True)
                            log.info("screen: %s", want.get("effect") and f"snow ({want['amount']})" or "no snow")
                            last = want
                        wake.clear()
                        try:
                            await asyncio.wait_for(wake.wait(), CHECK_S)
                        except asyncio.TimeoutError:
                            pass
                finally:
                    heartbeat.cancel()
                    listener.cancel()
        except asyncio.CancelledError:
            raise
        except Exception as e:                      # the bus away: keep trying
            log.warning("bus: %s; retrying", e)
            await asyncio.sleep(5)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(name)s %(levelname)s %(message)s")
    asyncio.run(run())
