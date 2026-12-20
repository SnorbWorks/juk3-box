"""Holiday Lights: Christmas and winter holiday light shows (shows/*.json,
listed in module.json). The shows are all it brings: jb-lights reads them
from the manifest (docs/contracts/lights.md, "Shows"). The program only
says it's alive (an installed module must heartbeat,
docs/contracts/installed-modules.md), so it stays as small as it can.
"""

import asyncio
import logging

from shared.bus import Bus
from shared.module_sdk import module_id

MODULE = module_id() or "jb-holiday"
log = logging.getLogger(MODULE)


async def run() -> None:
    while True:
        try:
            async with Bus(MODULE) as bus:
                log.info("holiday shows ready")
                await bus.run_heartbeat()
        except asyncio.CancelledError:
            raise
        except Exception as e:                      # the bus away: keep trying
            log.warning("bus: %s; retrying", e)
            await asyncio.sleep(5)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(name)s %(levelname)s %(message)s")
    asyncio.run(run())
