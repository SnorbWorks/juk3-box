# Contract: audio power (amp and preamp)

Status: **contract**, 2027-01-01. The 440's switch side (Pico firmware v0.6i) is built and bench-tested; the jb-audio decision logic and the jb-source-records switcher are not built yet.

## Who owns what

| Part | Owner | Does |
|---|---|---|
| **When** the amp and preamp are on | **jb-audio** | Decides from what's playing, publishes the wanted state, sequences on and off |
| **Switching** them | a **power switcher**: on the 440, `jb-source-records` (sole owner of the Pico's serial port) | Applies the wanted state to the hardware, reports what it actually did |
| The relays | the 440's Pico (`AMP`, `PRE` commands) | Plain outputs. No logic, no timers |

jb-audio never talks to hardware, and the switcher never decides. A cabinet with no switcher still gets `jb-audio/power` (it just stays informational), and another cabinet can bring its own switcher (a Pi GPIO, a smart plug) without any change to jb-audio.

Audio power is **not** a record-source feature: every source (phone, Helper app, Apple TV, USB, records) needs the amp.

## The decision (jb-audio)

**On** as soon as anything is about to play:
- a source's now-playing `status` becomes `playing` (any `jukebox/+/now-playing`), or
- jb-core sends a pick to a source (`jb-core/selection`, or a `play_item` on a source's `cmd`), so the amp is warm before the first note, or
- `jb-source-records/machine` `state` becomes `fetching` (a record takes about 15 s to reach the platter: plenty of warm-up), or
- the owner turns it on by hand (`jb-audio/cmd` `power` `on`).

**Off** after `idle_minutes` (default **10**, admin setting) with nothing playing and nothing queued; straight away on shut-down or reboot (`jb-core/power`) and on `power` `off`.

**Order** (no thump in the speakers):
- On: preamp, then **0.5 s** later the amp.
- Off: amp, then **1 s** later the preamp.

jb-audio does the ordering by publishing the wanted state in two steps; a switcher applies whatever it is sent, at once.

## Topics

| Topic | Kind | Payload |
|---|---|---|
| `jb-audio/power` | R state | The wanted state: `amp` (bool), `preamp` (bool), `mode` (`auto`, `on`, `off`), `reason` (`playing`, `starting`, `idle`, `manual`, `shutdown`, `boot`), `off_at` (epoch seconds when the idle timer switches it off, or null), `idle_minutes`, `switched` (the last `*/power-switched` seen, or null: no switcher) |
| `jb-audio/cmd` | command | adds `power` with `mode`: `auto` (the default), `on` (stays on), `off` (stays off); and `power_idle` with `minutes` (1 to 120) |
| `<switcher>/power-switched` | R state | What the hardware is actually doing: `amp`, `preamp` (bool, or null if unknown), `at` (epoch seconds), `error` (text or null). On the 440: `jb-source-records/power-switched` |

Rules:
- `mode` `on`/`off` is the owner's override in the admin; `auto` goes back to following the music. The mode survives a restart (jb-audio's settings file); the amp itself always starts **off**.
- A switcher applies `jb-audio/power` on every change and once when it starts (the topic is retained), then publishes `power-switched`. If the hardware refuses (Pico fault, no port), it reports `error`, and jb-audio shows it in the admin; it does not retry faster than every 30 s.
- A switcher declares itself in its `module.json`: `"provides": ["audio_power"]`, so the admin knows the amp can be switched on this cabinet.

## The 440's switch (Pico, over USB serial)

| Command | Reply | Notes |
|---|---|---|
| `AMP ON` / `AMP OFF` | `OK AMP ON` / `OK AMP OFF` | GP22 (Pico pin 29). Module powered from Pico VBUS. Active high, bench-checked 2027-01-01 |
| `PRE ON` / `PRE OFF` | `OK PRE ON` / `OK PRE OFF` | GP20 (Pico pin 26). Not wired yet: replies `ERR trigger level unknown` until bench-tested with `PIN pre LOW/HIGH` and `SET relay.pre.active_high 1` (saved in slots.json) |
| `STATUS` | `... amp=ON|OFF pre=ON|OFF` | At the end of the line. `?(float)` = not driven (level unknown) |

- Both are held **off from the Pico's boot**.
- An abort (`!`), a motor fault or `STARTUP` turns the **turntable** off, never the amp or preamp: a magazine fault must not cut a phone song.
- If the Pico resets, both go off; the switcher sees `amp=OFF` in STATUS, re-applies the wanted state and reports it.

On the 440, `jb-source-records` is therefore the switcher: it subscribes to `jukebox/jb-audio/power`, sends `PRE`/`AMP`, and publishes `jukebox/jb-source-records/power-switched`. Until that service exists, the amp can be switched by hand with `python3 ~/pico/owner.py AMP ON` on the hybrid Pi.
