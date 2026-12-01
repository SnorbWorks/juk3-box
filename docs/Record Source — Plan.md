# Record Source: Plan

Status: **design**, 2026-11-30. The machine side is built and bench-tested; the Pi service and the screens are not built yet.

## The idea

The Rock-Ola 440 conversion (private repo `SnorbWorks/rockola440-owner`, local `~/Desktop/Projects/rockola440-owner`) plays real 45s: the magazine turns to a slot, the gripper takes the record to the turntable on the side asked for, the tonearm (which rides on the gripper) drops, and at the end of the record the tonearm switch closes and the record goes back. As of 2026-11-30 that whole cycle runs unassisted (firmware v0.6g, commit bf2433a, including a power-up check that puts a stray record away and parks on side A).

The plan is to make those records **one more source in Juk3box**, beside the phone, the Helper app, Apple Music and USB drives: they show on the song board with title, artist and cover art, guests pick them the same way, and the lights and screens follow them like any other song.

## Three layers, and who owns what

| Layer | Runs on | Owns | Never does |
|---|---|---|---|
| **Machine firmware** | The 440's Pico 2 (CircuitPython) | Motors, encoders, switches, the turntable relay, and **every safety rule** (interlocks, limits, faults) | Decide what a button press means, keep a queue, talk to the network |
| **`jb-source-records`** | The Pi, as a Juk3box service | The serial link to the Pico (sole user of the port), the play cycle, the record library, Learn, guided calibration, reading the service switch | Bypass a Pico refusal; it reports it instead |
| **Front ends** | Cabinet screen (`jb-ui`), Helper app, admin (`jb-admin`) | Showing state, prompts and buttons | Talk to the Pico directly |

Rules:

- **Safety lives in the Pico only.** Whatever the service or a screen asks, the Pico refuses an unsafe move. The service never re-implements or works around an interlock.
- **Meaning lives in the service.** What a Set tap does, what Learn does next, what a calibration step expects: all in `jb-source-records`, in config where it can change without reflashing (as the keyboard brief does for keys).
- **One brain, two front ends.** The cabinet screen and the Helper app drive the same flows through the service, so they always agree. The physical **Set** button and an app **Confirm** button send the same event.
- **The real lockout is the 24 V.** Hands in the mechanism = 24 V off. No firmware mode replaces that.

## The machine contract (Pico, over USB serial)

The Pico shows up as two serial ports; the command port is the second (`/dev/ttyACM1` today; the service should find it by USB id, not by name). Lines in, one reply line out: `OK <cmd> ...` or `ERR ...`. A `!` anywhere aborts the current move and turns the turntable off.

Commands the service uses:

| Command | What it does |
|---|---|
| `STATUS` | One line of `key=value`: magazine position and fault, gripper angle and fault, `ab`, `grip_home_sw`, `grip_check`, `tonearm`, `tt`, `svc` (PLAY/PROGRAM), `svc_raw`, `set_taps`, `set_holds` |
| `FETCH <slot>` | Magazine to a slot, **on the right side**: A1..V8 (letter pairs share a slot: A = side A, B = side B) or 1..80 (no side). Reply has `side=` and `extra_revs=` |
| `HOME mag` / `HOME grip` | Park |
| `GOTO grip play` | Record to the turntable (tonearm drops at the end of the move) |
| `TT ON` / `TT OFF` | Turntable relay |
| `MOTOR mag ON/OFF`, `MOTOR grip ON/OFF` | Hold or go limp |
| `TEACHSLOT <slot>`, `SETHOME ...`, `DUMP` | Calibration (RAM until `DUMP`) |
| `CLEAR` | Clear a latched fault |
| `GTRACE` | The last gripper move's load profile |

Interlocks the Pico enforces (any front end, any command):

- The magazine never turns unless the gripper-home cam switch says the gripper is home (`INTERLOCK` fault).
- The gripper never leaves Home unless the magazine is parked at a record slot (it binds at the Home gap).
- FETCH checks the A/B switch on arrival; wrong side after one corrective revolution = `SIDE` fault.
- Stall, bind, wrong-way, limit and read failures stop the motor and latch a fault until `CLEAR`.

**To add with the service** (small firmware change): the Pico announces events as they happen, as lines starting `EVT`, so the service doesn't poll for them: `EVT svc PLAY|PROGRAM`, `EVT set tap|hold`, `EVT tonearm closed|open`, `EVT fault <text>`. (Keys and the knob go to the Pi as a USB keyboard instead, below.)

## The source contract (bus)

Module id **`jb-source-records`**, role `source` ([contracts/modules.md](contracts/modules.md)), its own topics like the other sources ([contracts/bus.md](contracts/bus.md)):

| Topic | Kind | Content |
|---|---|---|
| `jb-source-records/library` | R state | `tracks`: one per **side** (A3 and B3 are two songs): `title`, `artist`, `album`, `year`, `duration_ms`, `artwork_key`, `item_path` = `record:<slot>` (e.g. `record:A3`), `learned` (`id`, `manual`, or `needs_look`) |
| `jb-source-records/now-playing` | state | as the phone's (`title`, `artist`, `status`, `position`, `duration`), plus `item_path`, and `ended: true` when the tonearm switch says the record is over |
| `jb-source-records/machine` | R state | `mode` (`play`/`program`), `state` (`parked`, `fetching`, `placing`, `playing`, `returning`, `learning`, `calibrating`, `fault`), `slot`, `side`, `turntable`, `fault` (text or null) |
| `jb-source-records/play-error` | event | `item_path`, `reason`: `program_mode`, `empty_slot`, `wrong_side`, `fault`, `busy`, `not_learned` |
| `jb-source-records/learn` | R state | Learn progress: `running`, `slot`, `side`, `done`, `total`, `needs_look` (list) |
| `jb-source-records/prompt` | R state | the current guided step for both front ends: `text`, `expects` (`set`, `confirm`, `choice`), `step`, `of` |
| `jb-source-records/cmd` | command | `play_item` (`item_path`), `stop` (end early: lift the arm and put the record away), `learn_start`, `learn_stop`, `learn_fix` (`item_path`, `title`, `artist`), `confirm` (same as a Set tap), `calibrate` (`what`), `load_step` (magazine to the next slot), `load_limp` (`on`) |

Notes:

- **`pause` is not supported.** A record can't pause; `pause` gets `play-error` with `reason: not_supported`. `stop` ends the side early (the gripper return lifts the arm). This holds the source role's minimum contract open for a non-pausable source.
- **Queue:** jb-core keeps one queue for every source and sends `record:` picks here, as it sends `drive:` picks to jb-source-local. Between two records in a row the turntable keeps spinning; when no record is next, it stops and the magazine parks Home (the owner's sequence).
- **In PROGRAM mode** guest picks of records get `play-error` `program_mode`; the screen says the jukebox is being serviced.

## The service switch

Wired and mapped 2026-11-30: **PLAY** = neither pin, **PROGRAM** = GP10, **SET** = GP11 (momentary, springs back to PROGRAM, reachable only through PROGRAM). The Pico debounces it (PLAY/PROGRAM must hold 1 s) and counts Set taps (< 2 s) and holds (>= 2 s).

This differs from the wiring sheet's guess (stock On = GP10 = Play, Off = neither = Program, Scan = GP11 = Calibrate jog); the bench mapping and the owner's labels win. One consequence: the sheet chose "neither = Program" so a **broken wire** reads as the safe idle mode. With the bench mapping a broken GP10 wire reads as PLAY. Acceptable (PLAY only plays what's picked, and every interlock still holds), but the admin should show the live switch position so a wrong reading is easy to spot.

| Position | Meaning |
|---|---|
| PLAY | Normal. Keypad, screen and app picks play |
| PROGRAM | Service: guest picks refused; loading, Learn and calibration run. Moving here mid-record lets the record finish and go back first |
| SET (in PROGRAM) | **Confirm / here.** During a guided step: confirms it. Otherwise: tap = magazine to the next slot (loading); hold = magazine limp / holding again, for hand loading (only with the gripper at Home; the gripper keeps holding) |

## Learn ("Add new records")

The owner loads records, switches to PROGRAM and taps **Learn** (screen or app). For each slot, each side:

1. `FETCH` the side, turntable on, gripper to Play.
2. Once the tonearm is down, capture about 15 s of audio.
3. Identify it (below). Then `HOME grip`: the gripper return lifts the tonearm, so no side plays to the end. About 40 s per side, so a full magazine (160 sides) is about 1 to 2 hours.
4. Look up cover art and details, write the library entry, move on.

Unsure or failed IDs go to a **Needs a look** list for the owner to confirm or type in, never a guess on the song board. A single slot can be re-learned after swapping a record.

**Identifying songs:** a recognition service, because the records are by definition unknown. **ACRCloud** is the pick (large catalog, works from the Pi with ~10 to 15 s, good with older and noisy recordings; paid after a trial, and a full Learn is a few hundred lookups). The Sidecar fingerprinter (`~/Desktop/Projects/Sidecar/analyzer/fingerprint.py`) only knows records it was taught, so it's a **check** afterwards ("is the record on the platter the one we expect?"), not the identifier. Unofficial Shazam libraries are out (terms of use).

**Cover art and details:** the Apple Music catalog through the Helper app, as the rest of the platform does ([Apple Music — Plan.md](Apple%20Music%20—%20Plan.md)); Cover Art Archive (MusicBrainz) as the fallback when no subscribed phone is around.

**Empty slots:** the gripper's load profile can't tell a record from an empty grip (they differ by only 0.2 to 0.4 degrees of position error, measured 2026-11-30). A small **jaw sensor** (IR reflective or a lever microswitch on a spare GPIO) is the plan; Learn then skips empty slots and every play confirms a record was picked.

## Guided calibration

One flow for the screen and the app, driven by `jb-source-records/prompt`:

> "Turn the magazine to **A3** and tap **Set**."

The service makes the magazine limp first, the Set tap (or app Confirm) runs `TEACHSLOT`, and it moves to the next step. The same pattern covers magazine Home, gripper Home and Play, the gripper cam-switch edges (with the magazine at a slot, per the rule above) and re-teaching one slot after a repair. Results are saved with `DUMP` only at the end, after a summary the owner accepts.

## The 440's own Pi

Settled 2026-11-30: the 440 has **its own Pi** running the Juk3box platform with `jb-source-records` beside the usual sources (phone, Helper app, Apple TV / AirPlay). Today that's the Pi 4 used for the conversion (`hybridjukepi`); it will likely move to a **Pi 5 with more RAM**. The Pico connects to it by USB.

## The audio path

Settled 2026-11-30:

```
tonearm magnetic cartridge -> preamp -> HiFiBerry DAC+ADC (ADC in)
                                              |
            iPhone / Apple TV / AirPlay -> mixed on the Pi
                                              |
                              HiFiBerry DAC out -> amp -> speakers
```

- The record's audio goes **through the Pi**, so the Pi mixes it with the other sources and everything leaves by one output. The same capture feeds **Learn** (the 15 s clip), the **analyzer and lights** (vinyl drives the light shows like any song) and the Sidecar-style check.
- Consequences to design for: records are only heard while the Pi's audio is up (the record source should report `no_audio` if the capture or output fails); the ADC-to-DAC path must stay low-latency (target well under 30 ms) so it never sounds late against the tonearm; the input level needs a gain/trim setting in the admin.
- The **amp relay** (GP22, wired, not driven yet) switches with the audio: on when anything plays, off after an idle delay.

## Selection keypad and encoder: on the same Pico

Settled 2026-11-30: **no separate keyboard Pico.** The keypad and knob are on the 440's Pico, already wired as the wiring sheet shows (`Rock-Ola 440 Wiring`, rev. Nov 17, 2026):

| Part | Wiring |
|---|---|
| **Keypad**: 28 keys (A to V without I and O, 1 to 8) as a 5 x 6 matrix, no diodes, plus CANCEL | PCF8575 expander on the main I2C bus (GP0 SDA / GP1 SCL, not behind the mux). Rows P00 to P04, columns P05 to P07 and P10 to P12, CANCEL (normally closed) on P13, P14 to P17 spare |
| **Expander INT** | GP5: goes low when a key changes, so the keypad is scanned only on events and a press during a motor move isn't lost |
| **Rotary knob** (KY-040) | Direct Pico pins: CLK GP2, DT GP3, SW GP4 (a fast spin read over I2C would miss steps) |

Address: the sheet says 0x20 (A0 to A2 to GND), but the bench scan on 2026-11-27 found the PCF8575 at **0x27**; firmware should scan for it rather than assume.

**How keys reach the Pi:** as the sheet plans, the Pico also presents itself as a **USB keyboard** (HID, beside the serial port), the same way the 435's JB Keypad does (`firmware/pico-keypad`). Then **`jb-input` works unchanged** with a 440 key map in its config, and the selection-entry module turns letter + digit into a slot. The Pico gives keys no meaning; the motion firmware and the keypad scanner share the chip but not their logic.

Design notes:

- The keypad scan runs only when INT (GP5) fires, and is short, so it never delays the magazine encoder reads on the same I2C bus during a move.
- Spare Pico pins for later parts (the jaw sensor, a status LED, a 24 V servo-power kill): GP7, GP14, GP16 to GP19 (and GP20 if the lockbar is dropped).

## Hardware still to come (owner building, weeks off)

- **Keypad and encoder** (above).
- **Preamp, HiFiBerry DAC+ADC and amp** (audio path above).
- **Jaw sensor** for record present (above).

## Open decisions

1. **Recognition service** for Learn: ACRCloud is the pick; no trial until Learn is being built.
2. **Which key sits on which row/column** of the 5 x 6 matrix (found on the bench with a key monitor, as the switches were), and what CANCEL and the knob do (draft: CANCEL clears an entry / ends a record early; knob = volume, push = pause menu).
3. **Mixing policy** when a record and a phone song overlap (the queue plays one source at a time, so this is mainly fades and announcements).
4. **Printed title strips** from the learned library, as well as the on-screen song board (nice to have).

## Build order (when the hardware is ready)

1. Pico `EVT` lines + `jb-source-records` skeleton: owns the port, publishes `machine`, plays a `record:` pick end to end (today's `tools/play.py` as the reference).
2. Library file + manual entries, so records show on the song board before Learn exists.
3. Service switch behaviour (modes, Set tap/hold, load helper).
4. Guided calibration (screen + app).
5. Learn (needs the audio path and the ID service).
6. Keypad and knob (Pico as a USB keyboard, as the 435's JB Keypad, + a 440 key map in jb-input), audio path and amp relay, jaw sensor as each arrives.
