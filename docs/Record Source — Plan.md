# Record Source: Plan

Status: **design**, 2026-11-30; direction updated 2026-12-15; **where we are: 2026-12-31** (below). The machine side is built and bench-tested; the Pi service and the screens are not built yet.

## Where we are (2026-12-31)

Read this first; it updates the Direction section below.

**The four engines** (owner's breakdown, 2026-12-31), and where each lives:

| Engine | Lives in | State |
|---|---|---|
| **Drive**: servos, encoders, every safety rule | The 440's Pico (motion firmware) | Built (v0.6g; v0.6h has an open fault, below) |
| **Play**: fetch, turntable on, record to Play, tonearm switch, put away, turntable off | Steps on the Pico; deciding when to run them in `jb-source-records` on the Pi | Pico side proven unassisted 2026-11-30. Pi service **not started** |
| **Scan/program** ("Learn"): play ~15 s per side, identify, cover art, write the library entry, log the slot | `jb-source-records` | Designed (Learn, below), not built |
| **Source**: one library, one queue, serve whatever source is picked to the kiosk | jb-core, jb-library, jb-ui (exists) | Works for phone, USB, Helper, Apple TV. Needs platform change 1 (sources declared, not hard-coded) so records plug in |

**Pieces outside the four engines** that the platform still needs:

1. **Amp and preamp power are decided by the platform** (jb-audio), not the record source; every source needs the amp. The relays themselves are on the 440's Pico. See "Amp and preamp power" below.
2. **Audio path**: turntable in through the HiFiBerry ADC, mixed, out the DAC; DAC+ADC Pro support, low latency, input gain (platform change 5).
3. **Calibration and loading**, separate from Learn (guided calibration and the service switch, below).
4. **Queue rules for records**: no pause (stop only, ~11 s), keep spinning between back-to-back records, a failed pick skips to the next song (platform changes 2 and 3).
5. **Jaw sensor** (record present): needed so Learn skips empty slots and a play confirms a pickup.
6. **Pico protection** from the wizard's keypad installer, before the wizard ever runs on the 440.
7. **Keypad and knob as a USB keyboard** from the 440's Pico, so jb-input works unchanged.
8. **Per-cabinet LED layouts** (platform change 4). Bench panel notes: `rockola440-owner/docs/led-panels.md`.

**State of each step:**

- Done: the machine side (firmware, 80 slots taught, full play cycle); keypad, knob and keypad LED bench tests (Dec 17 to 20); this plan.
- Wired, not tested: tonearm cartridge to preamp to HiFiBerry DAC+ADC Pro input (owner, 2026-12-31). **Missing: RCA from the HiFiBerry output to the amp.**
- Firmware **v0.6h** startup: faulted on its first run ("leg went nowhere, 0 of 15"), but on 2026-12-31 it passed 3 of 3 (the boot run in PLAY, per `BOOTLOG`, and two `STARTUP`s on request, 5 to 10 s each, Home check OK every time), plus two full plays. Treated as an outlier (owner's read); the service switch can stay on PLAY. Watch item: the park position after each startup crept 28, 26, 24 counts from Home; if it keeps drifting, look at the park target.
- Not started: `jb-source-records`, declared sources, Learn, the Pico USB keyboard, the amp and preamp relays (the amp relay is on the sheet at GP22, not wired yet).

### Next, in order (replaces the list under Direction)

1. **Audio play test**: **passed 2026-12-31** (owner: "a total success"). A1 and A2 each played a full side through the amp, no faults (A2: 213 s, tonearm trip, put away, turntable off, magazine Home). Record A1 played by `play.py` (fetch, turntable, Play, tonearm trip, put away, park: all clean); ALSA loop `alsaloop -C hw:0,0 -P hw:0,0 -f S32_LE -r 48000 -c 2 -t 20000` sent the HiFiBerry input to its output, and the record played through the amp. Measured: input peaks about -14 dBFS (L -13.5, R -15.4) with ADC and PGA at 0 dB, so there is headroom; idle input noise -60 dBFS, 60 Hz only -81 dBFS. Output `Digital` left at -10 dB (187 of 207).
   - **Open: a hum** in the speakers with no record playing, and with the loop stopped (it only changes slightly). It follows the amp's volume knob and **stops completely when the RCA is unplugged from the amp**, so it comes down the RCA from the HiFiBerry, not from inside the amp. The input itself is clean, so a ground loop is the lead suspect (amp mains earth, turntable frame PE to tonearm ground to preamp, preamp to Pi over the 3.5 mm cable, Pi to amp over the RCA shield). Next check: RCA in, 3.5 mm unplugged from the HiFiBerry. Drops = loop through the turntable/preamp grounds (try the tonearm ground off the post, then same outlet); stays = Pi to amp (same outlet for amp and cabinet supply, then an isolator). Other fixes: same outlet for amp, preamp adapter and cabinet supply, tonearm ground on/off the post, a ground loop isolator on the RCA.
   - Still to do in this step: judge the delay by ear and measure it. Original goal: hear a record through the whole chain and measure it.
   - ~~Check the driver and card~~: done 2026-12-31 (see the HiFiBerry facts).
   - Set the input: single-ended inputs, mic bias off, `ADC` gain 0 dB to start. Preamp: low cut on, trim by its clip LED.
   - Record a few seconds from the ADC with a record playing; check the level and both channels (look for clipping and hum).
   - Loop ADC to DAC (PipeWire loopback) and listen through the amp; start the volume low.
   - Measure the in-to-out delay (target well under 30 ms) and find the input gain setting.
   - Write down what worked: overlay, mixer controls, gain, latency.
2. **Amp relay: done 2027-01-01** (GP22, v0.6i, `AMP ON/OFF`; protocol in contracts/audio-power.md). Preamp relay still to wire. Original step: wire the amp and preamp relays (owner), now that the audio test passed: amp on Pico GP22, preamp on Pico GP20 (pin 26), both modules powered from Pico VBUS. Then add `AMP`/`PRE` commands to the firmware.
3. ~~Fix the v0.6h startup fault~~: passed 3 of 3 on 2026-12-31, treated as an outlier; keep an eye on it.
4. ~~Platform change 1 (declared sources)~~: **done 2027-01-01** (`shared/sources.py`, the `source` object in each source's module.json, docs/contracts/modules.md Sources). jb-core routes picks by declared prefix, stops sources that can't pause, holds `ready: topic` sources until `<id>/ready`; jb-library stores `library: whole` sources (phone_mac `source:<id>`); jb-audio, the analyzer, the display, netwatch, the screen and the admin's update check follow every declared source's now-playing. The records module declares `{"prefix": "record:", "one_song": true, "pause": false, "ready": "topic", "library": "whole"}`. Next: the `jb-source-records` skeleton: owns the serial port, publishes `machine`, plays a `record:` pick end to end. Most of this can be built and tested off the cabinet.
5. Amp and preamp power per [contracts/audio-power.md](contracts/audio-power.md): jb-audio decides (on when anything plays or a pick starts, off after 10 idle minutes, preamp first on and last off), `jb-source-records` sends it to the Pico. Until then: `python3 ~/pico/owner.py AMP ON` by hand.
6. The 440 Pico as a USB keyboard, and the 440 key map for jb-input.
7. Record tracks in the library (manual entries first), `source` and `decade` sorts, mixed genre playlists.
8. Changes 2 and 3 (no pause, record next), service switch behaviour, guided calibration.
9. Audio path in the platform (DAC+ADC Pro detection, loopback, admin gain), then Learn (needs the jaw sensor for empty slots).
10. Per-cabinet LED layouts.
11. Merge and release; wipe and flash the hybrid Pi; set it up through the wizard.
12. **Gripper record sensor (owner, added 2027-01-01).** The owner is working out how to sense a record in the gripper (the technical problem and three options are in `rockola440-owner/docs/hardware.md`). Then confirm a pin: GP17 is pencilled in for an on/off sensor; an analog one needs an ADC pin, and all three are taken today. Learn (step 9) needs it.
13. **New control board (added 2027-01-01).** One board with everything as it now stands: the record sensor, the preamp and speaker relays, the amp and turntable relays, the keypad expander, knob, encoders' mux, both servo UARTs and the switches. Designed from `rockola440-owner/docs/hardware.md`, the single list of parts and pins, once the record sensor is settled.

### Amp and preamp power

**Protocol: [contracts/audio-power.md](contracts/audio-power.md)** (2027-01-01): jb-audio publishes the wanted state on `jb-audio/power`, `jb-source-records` applies it to the Pico (`AMP`/`PRE`) and reports `jb-source-records/power-switched`.

**Amp relay wired and tested 2027-01-01** (firmware v0.6i): GP22, active high, `AMP ON`/`AMP OFF` switch the amp, held off from the Pico's boot, saved in slots.json. An abort, fault or STARTUP no longer turns it off (only the turntable). Same day the owner earthed the mechanism frame and the 24 V minus (0 V star) to mains earth. Preamp relay on GP20: not wired yet.

**The amp: Fosi TB10D** (owner says "TD10D"; Fosi's model is the TB10D): TI TPA3255 class-D, DC input 18 to 48 V, ships with a 32 V 5 A adapter, RCA in, 2 to 8 Ohm speakers, bridged (BTL) outputs: never join a speaker minus to ground or to the other channel.
- **Power-on pop (2027-01-01):** pops at switch-on even with the RCA unplugged, so it's the amp's own power-up, not our signal or order. Plan: a **speaker relay** on a spare Pico pin (GP16 suggested), in the speaker + leads (one SPDT per channel, contacts 10 A; switch only the + leads), switched by the same protocol: on = preamp, amp, then speakers about 2 s later; off = speakers first, then amp, then preamp. An off-the-shelf speaker protection board also works but needs its own 12 to 24 V supply that follows the amp.
- **Hum:** still there after earthing the mechanism and the 24 V minus. Lead suspect now: the amp's adapter earths its DC minus (3-prong input), giving a second earth path to the cabinet ground through the RCA shield. Check: meter continuity (all unplugged) from the amp's RCA input shell to the adapter cord's earth pin. If earthed: a ground loop isolator on the RCA, or an adapter with a 2-prong input.
- **Noise source narrowed (2027-01-01):** not a hum from the record side: it stays with the preamp unplugged from the HiFiBerry and with nothing playing, and goes away with the RCA unplugged at the amp. The Pi fan running at full speed adds an audible sound, so the HiFiBerry output picks up noise from the Pi's 5 V / ground. Next: the owner's ground loop isolator on the RCA; then, if needed, a cleaner 5 V for the Pi (official USB-C supply, or a filter after the buck) and the fan's supply.
- **Prime suspect: the 24 to 5 V buck (owner's read, 2027-01-01).** The digital cabinet (Pi 5, DAC Pro, 552 LEDs all on one Mean Well LRS-150F-5 5 V supply) has no noise at all, so a shared 5 V with LEDs is not the problem. The hybrid's Pi is fed by the buck, off the same 24 V rail and 0 V as the servo drivers. Plan: power the 440's Pi, LEDs and Pico from a **Mean Well LRS-200-5** (40 A, set about 5.25 V, the Pi on its own pair from the terminals) and drop the buck; servos stay on the LRS-150-24. Both supplies' -V join the one 0 V star (it's already bonded to earth once, through the 24 V supply's -V); each supply's FG (case) goes to earth for safety, which is not a second 0 V bond. Cheap test first: power the Pi from a Pi 5 USB-C supply with the buck disconnected from pins 2/4 (never both at once). Other differences from the digital cabinet, in case the buck isn't it: HiFiBerry DAC+ADC Pro vs RPi DAC Pro, the servo drivers on the shared 0 V, a different amp.
- **Earthing the mechanism frame made the tonearm switch read closed (2027-01-01):** with the frame earthed (and the 0 V bonded), GP28 read closed all the time and `play.py` aborted ("tonearm switch still closed 20 s after the record landed"). Header unplugged = open; frame earth removed = correct again (A2 played a full side). So the switch's signal (NO/GP28) side touches the frame somewhere, or the earth went on a lug in the switch circuit. **Owner's diagnosis (2027-01-01):** one terminal of the tonearm switch is tied to the mechanism frame, and GP28 was on that terminal (GND on the floating one). To do: meter which terminal has continuity to the frame (power off), put GND on that one and GP28 on the isolated one; check the A/B (GP21), cam (GP27) and service switches the same way before the frame is earthed again. **Before re-earthing the frame** (it must be earthed: 120 VAC motor and relay inside): power off, header unplugged, GP28 wire to frame must read open; then earth at bare frame (chassis bolt, paint scraped, star washer). Bond 0 V to earth at **one** point only: done 2027-01-01, the owner ran a ~3 in jumper from Mean Well -V to the cabinet's common AC earth point (where the Mean Well's FG and every other AC earth land). Electrically the same as -V to FG. No other 0 V to earth link anywhere.
- **Gripper driver missed at boot twice (2027-01-01),** both right after a Pico-only restart: STARTUP skipped, `gripper driver didn't answer ON` latched; CLEAR then STARTUP passed each time. To do: retry the gripper ON a few times at boot before faulting.
- The Pico shows up as a USB sound card ("USB-Audio - Pico 2", CircuitPython's default USB MIDI), which can push the HiFiBerry from card 0 to card 1 between boots. Address the card by name (`sndrpihifiberry`), or turn USB MIDI off in the Pico's `boot.py` (`usb_midi.disable()`).

**Decision (2026-12-31):** when the amp and preamp are on is a platform decision, made by **jb-audio**, not by `jb-source-records`. Any source starting to play turns them on; they go off after an idle delay. Order: on = preamp, then amp; off = amp, then preamp, so the speakers don't thump. The admin gets a manual on/off and the idle delay.

**Wiring (owner, 2026-12-31; matches the wiring sheet rev. Nov 17, 2026):** the relays hang off the **440's Pico**, wired like the turntable relay that already works:

| Relay | Module DC+ | DC- | IN | Switches |
|---|---|---|---|---|
| Turntable (working) | Pico VBUS, pin 40 (the Pi's USB 5 V) | GND | **GP26** | 120 VAC to the motor (G3MB-202P SSR) |
| Amp | Pico VBUS, pin 40 | GND | **GP22** (Pico pin 29) | The amp's supply |
| Preamp (new, not on the sheet) | Pico VBUS, pin 40 | GND | **GP20** (Pico pin 26) | The ART DJ PRE II's adapter, low-voltage side; **mechanical relay** (see the preamp section) |

So jb-audio decides, and `jb-source-records` (sole owner of the Pico's serial port) carries it out: jb-audio publishes the wanted state, the service sends the Pico `AMP ON|OFF` and `PRE ON|OFF` (new commands, plain outputs, no logic, like `TT`). On the 440 the record service always runs, so phone and Apple TV songs still get sound. Another cabinet can switch the same jb-audio state some other way.

Notes for the relays:
- The sheet's modules are **AC-only SSRs** (G3MB-202P, 2 A). On a DC load they switch on and never off. A 120 VAC amp under 2 A can use one; a DC amp board needs a MOSFET module or a mechanical relay.
- The preamp's adapter is a tiny load. SSR leakage (about 1 mA) can keep a small adapter half alive with the relay off, so a **mechanical relay** module is the safer pick for the preamp.
- Use Pico pins, not the PCF8575's spare P14 to P17: the expander barely sources current, so it can't drive a module input high reliably.
- Bench checks from the sheet still apply: a 3.3 V GPIO triggers the module; its IN isn't pulled up to 5 V; it stays off while the Pico boots (10 kOhm pull-down on IN if not). Never pull-ups on GP22/GP26.
- Preamp pin chosen 2026-12-31: GP20 (lockbar never used; no firmware touches it), pin 26, beside GND pin 28 and the amp's GP22 pin 29 so both relay leads run together. Not GP15: the sheet calls it spare but the firmware still reads it as `home_sw`. Pico spares after the preamp: GP7, GP14, GP16 to GP19 (jaw sensor, status LED, 24 V kill).

### The Pi's header (hybrid Pi, Pi 5)

From the wiring sheet plus HiFiBerry's docs (checked 2026-12-31):

| BCM | Header pin | Used by |
|---|---|---|
| GPIO 0, 1 | 27, 28 | HAT ID EEPROM (reserved on every Pi) |
| GPIO 2, 3 | 3, 5 | I2C: HiFiBerry setup. Keep other devices off it |
| GPIO 18, 19, 20, 21 | 12, 35, 38, 40 | I2S audio, HiFiBerry only |
| GPIO 10 | 19 | LED data (level bar on SPI) if fitted |
| GPIO 12 | 32 | LED data, keypad buttons chain (in use) |
| GPIO 13 | 33 | LED data (accent) if fitted |
| 5 V, GND | 2, 6 | From the 24 to 5 V buck |
| USB-A | | The 440's Pico (power and data) |

The DAC+ ADC Pro has no mute, reset or LED pins on the header (HiFiBerry's GPIO page lists extra pins only for other boards). Everything else on the header is free, as long as the HAT's header gives access to it: HiFiBerry doesn't say whether this board passes the pins through, so check the board for a stacking header before counting on any pin.

### The preamp: ART DJ PRE II (owner, 2026-12-31)

From ART's spec sheet and manual:
- Phono (MM) in, RIAA, **RCA line out, unbalanced**, low impedance. Max output **+6 dBu (1.4 Vrms)**; max gain 45 dB; max input 40 mVrms.
- **Gain trim** on the front with a signal/clip LED. ART's setting: turn up until the LED flashes red only on the loudest parts.
- **Low cut** switch (-3 dB at 22 Hz, rumble). Turn it on: a 45 in a cabinet with a gripper nearby is exactly the rumble case.
- **Cartridge loading** switch: 47 kOhm with 100 or 200 pF. Pick the one the cartridge's spec sheet asks for.
- **Ground post**: the tonearm's ground wire goes here (as on the wiring sheet).
- **Power: 7 to 12 V DC or 9 to 12 V AC at 150 mA**, external adapter, **no power switch**. So the relay is its only on/off. Read the label on the adapter it came with (AC or DC, volts) before choosing the relay.
  - At 150 mA it's far too small a load for the G3MB-202P SSR: SSR leakage can keep it half on. Use a **mechanical relay module**.
  - Simplest: switch the adapter's low-voltage lead (cut the barrel lead, relay in series with one wire). A mechanical relay switches AC or DC alike, and no mains wiring is added.

**Preamp relay module (owner's pick, 2026-12-31):** Valefod VA-0166, a 1-channel 5 V relay module with optocoupler and a High/Low trigger jumper; screw terminals, NO and NC contacts, 10 A at up to 250 V, minimum 1.5 V switched. Fine for a 150 mA adapter, AC or DC. Setup:
- DC+ to Pico VBUS (pin 40), DC- to GND, IN to **GP20** (Pico pin 26).
- **Jumper on H (high-level trigger).** On L, a 3.3 V "high" from the Pico may not turn the 5 V optocoupler fully off, so the relay can stay on or chatter. On H, the pin high = on, low = off.
- Switch through **COM and NO**, so the preamp is off whenever the Pico isn't driving the pin.
- Bench check: the relay stays off while the Pico boots (pins float until the firmware sets them). If it clicks on, add a 10 kOhm pull-down from IN to GND.
- The same kind of module also works for the amp if the amp turns out to be a DC board (check its current against the contacts).

Gain staging for the test: set the preamp's trim by ART's LED rule with a loud record, then set the HiFiBerry `ADC` gain so peaks sit a few dB under full scale. With +6 dBu out of the preamp, expect the ADC near 0 dB or below, not up toward +32.

### HiFiBerry DAC+ ADC Pro facts (for the audio test)

- **Driver: checked on the hybrid Pi 2026-12-31.** No `dtoverlay` line is needed: the HAT's ID EEPROM loads the right driver by itself (card 0 `snd_rpi_hifiberry_dacplusadcpro`, kernel 6.18). The wiring sheet's `hifiberry-dacplusadc` line is wrong (that's the non-Pro board) and must not be added. If the EEPROM ever fails, the manual line is `dtoverlay=hifiberry-dacplusadcpro`.
- State found 2026-12-31: inputs already single-ended (`VINL1[SE]`/`VINR1[SE]`), `ADC` 0 dB, PGA 0 dB, `Digital` 100% (0 dB), **mic bias was on: turned off and saved** (`alsactl store`). No PipeWire or Juk3box services running yet, so the test uses plain ALSA.
- The hybrid Pi's Wi-Fi is marginal in the cabinet (signal 52%); it dropped off the network once on 2026-12-31. Ethernet or a better Wi-Fi spot before relying on it.
- **Input gain is in software:** ALSA control `ADC`, -12 dB to +32 dB. The preamp gives line level, so start low (0 dB) and raise it until peaks sit a few dB under clipping.
- **Input select:** `ADC Left Input` / `ADC Right Input`: the single-ended choice (`VINL1[SE]` / `VINR1[SE]`) for the preamp's unbalanced line out.
- **Mic bias off:** the `ADC Mic Bias` control (default off) and the two mic bias jumpers left open. Bias on a line input adds DC and noise.
- Output volume: control `Digital`.
- The input header J4 is balanced-capable: R- 1, R+ 2, GND 3 and 4, L+ 5, L- 6. For an unbalanced feed use R+ and L+ with GND, and leave the minus pins as the board's docs say for single-ended use.

## Direction and next steps (2026-12-15, owner)

Read this first; it overrides anything below that disagrees.

**The 440 becomes a Juk3box like the 435.** The keypad, knob, LEDs and the rest of the new 440 cabinet are run by the Juk3box platform. The vinyl magazine and player come in as a **source module** (`jb-source-records`).

**A record is just a song.** Once a record's two sides are learned, each side is an ordinary track in the merged library (title, artist, album, genre, year, cover). Its magazine slot is used **only to fetch it**, the way an MP3's folder path is only used to open the file. The song board never follows the magazine: record A3 does not have to sit at board code A3.

- Records, iPhone songs, Apple TV, Apple Music and USB songs mix freely in one library and one queue. A magazine of 80 records can hold any mix of genres and artists.
- The owner browses by **genre, artist, album, decade, or source** (vinyl, iPhone, Apple TV, USB), and the board is built from what that pick returns, across every source. "Only vinyl" is the same thing with source = vinyl.
- The board already works this way (`services/jb_ui/engine/js/board.js`: sorts plus a drill-down filter over the merged library, and the slot code maps to whatever song sits there). **To add:** a `source` sort/filter, a `decade` sort/filter, and record tracks in jb-library with genre and year filled in by Learn. A genre pick that fills the board and the playlist from every source at once is the target behaviour.
- `item_path` stays `record:<slot>` (e.g. `record:A3` = slot 3, side A). Only jb-source-records reads the slot out of it.

**Built and installed before any setup wizard runs.** The wizard's keypad step reflashes any Pico that isn't running our keypad program. On the 440 that would wipe the motion firmware. So jb-source-records, the 440's keypad/knob handling and the Pico protections are finished and part of the platform **before** the 440 ever runs the wizard. Safety measures to build:
- The wizard and jb-admin recognise the 440's Pico (its USB name or id, and the motion firmware's `PING` answer) and **never** offer to install or update the keypad program on it. Covered by tests.
- The 440 Pico's keypad side is part of the motion firmware (a USB keyboard beside the serial ports). jb-input reads it unchanged with a 440 key map; the wizard only *teaches* it.
- Firmware for the 440 Pico is installed only by jb-source-records' own, explicit update path (copy to CIRCUITPY, verify, `PING` the version), never by the keypad installer.

**Test on the hybrid Pi first, then merge, then a clean install.** Until a full install is trusted:
1. The hybrid Pi (`hybridjukepi`, now a **Pi 5 4 GB**, the Pi 4 card moved over) is the testing ground. The service and platform changes are run and proven there by hand.
2. Then the service merges into the Juk3box platform formally (repo, release, tests).
3. Then the hybrid Pi's card is wiped and the released, integrated Juk3box is flashed and installed on it, and set up through the wizard.

**Platform changes this needs** (found 2026-12-15):
1. **Sources declared, not hard-coded** (done 2027-01-01, see step 4 of the 2026-12-31 list). jb-core (`sources.py` and its topic lists), jb-library and the screen (`sources.js`) name phone, local and helper in code (about 20 files know `drive:`). Each source should declare its `item_path` prefix and its topics in `module.json`; core and library then listen to any source (`jukebox/+/now-playing`, `+/library`, `+/play-error`). Records plug in through that, and so will later sources.
2. **A source that can't pause.** Leaving a record means `stop` (about 11 s of gripper return, then the turntable spins down). jb-core should send `stop` rather than `pause` to sources that say they can't pause (a manifest flag, as `ONE_SONG` does today).
3. **"A record is next."** So the turntable keeps spinning between records back to back, jb-core tells the playing source what comes next (or jb-source-records watches `jb-core/queue`; the latter needs no core change).
4. **LED layouts the owner can change.** The 440 has the same main parts as the 435 (the level bar matrix, the footlights, the upper section) arranged differently, with pixel counts not known yet. jb-lights reads one built-in fixture file (`fixtures/juk3box-cabinet.json`) today, and the Pi 5 PIO driver's pixel counts are fixed in `config.txt`. Needed: a per-cabinet fixture file the owner can make and edit (the admin's LED wizard the lights contract already plans: chains, pins, counts, roles, layouts), and the PIO overlays written from it. Shows aim at roles, not pixels, so they carry over.
5. **The HiFiBerry DAC+ADC Pro.** The platform expects the Raspberry Pi DAC Pro. Needed: detect the DAC+ADC Pro, a low-latency input-to-output path for the turntable (target well under 30 ms), and an input gain in the admin. The analyzer records the output (`pw-record` on the sink), so once the turntable goes into the output the light shows and Learn hear vinyl with no other change.

**Next, in order** (2026-12-15; superseded by the 2026-12-31 list above):
1. **Keypad test** on the next boot of the hybrid Pi: is the PCF8575 there (0x27 on the bench, 0x20 on the sheet), then press each key with a live monitor to map rows, columns and CANCEL, then check INT (GP5) and the knob.
2. The 440 Pico as a USB keyboard beside its serial ports (keypad via the expander, knob on GP2-4), and a 440 key map for jb-input (the "160" layout: A-V without I and O, 1-8).
3. Put the Juk3box platform on the hybrid Pi for testing (by hand, not the wizard) with the Pico protected.
4. Platform change 1 (declared sources), then the jb-source-records skeleton: owns the serial port, publishes `machine`, plays a `record:` pick end to end.
5. Record tracks in the library (manual entries first), the `source` and `decade` sorts, mixed genre playlists across sources.
6. Changes 2 and 3 (no pause, record next), service switch behaviour, guided calibration.
7. Audio path on the DAC+ADC Pro, then Learn.
8. Owner-editable LED layouts, once the 440's LED parts and pixel counts are known.
9. Merge and release; wipe and flash the hybrid Pi; set it up through the wizard.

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

Settled 2026-11-30: the 440 has **its own Pi** running the Juk3box platform with `jb-source-records` beside the usual sources (phone, Helper app, Apple TV / AirPlay). It is the hybrid Pi (`hybridjukepi`), a **Pi 5 4 GB** since 2026-12-15 (the Pi 4 card moved over); it's the testing ground until the clean install (see Direction). The Pico connects to it by USB.

## The audio path

Settled 2026-11-30:

```
tonearm magnetic cartridge -> preamp -> HiFiBerry DAC+ADC Pro (ADC in)
                                              |
            iPhone / Apple TV / AirPlay -> mixed on the Pi
                                              |
                              HiFiBerry DAC out -> amp -> speakers
```

- The record's audio goes **through the Pi**, so the Pi mixes it with the other sources and everything leaves by one output. The same capture feeds **Learn** (the 15 s clip), the **analyzer and lights** (vinyl drives the light shows like any song) and the Sidecar-style check.
- Consequences to design for: records are only heard while the Pi's audio is up (the record source should report `no_audio` if the capture or output fails); the ADC-to-DAC path must stay low-latency (target well under 30 ms) so it never sounds late against the tonearm; the input level needs a gain/trim setting in the admin.
- The **amp and preamp relays** switch with the audio: on when anything plays, off after an idle delay. jb-audio decides; the Pico switches them (amp GP22, preamp a spare pin; see "Amp and preamp power" at the top). Not wired yet.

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
- **Preamp, HiFiBerry DAC+ADC Pro and amp** (audio path above).
- **Jaw sensor** (gripper record sensor) for record present (above; options in `rockola440-owner/docs/hardware.md`).
- **New control board** with every current part (step 13 of the 2026-12-31 list). Parts and pins: `rockola440-owner/docs/hardware.md`.

## Open decisions

1. **Recognition service** for Learn: ACRCloud is the pick; no trial until Learn is being built.
2. **Which key sits on which row/column** of the 5 x 6 matrix (found on the bench with a key monitor, as the switches were), and what CANCEL and the knob do (draft: CANCEL clears an entry / ends a record early; knob = volume, push = pause menu).
3. **Mixing policy** when a record and a phone song overlap (the queue plays one source at a time, so this is mainly fades and announcements).
4. **Printed title strips** from the learned library, as well as the on-screen song board (nice to have).

## Build order

Replaced 2026-12-15 by **Next, in order** under Direction at the top.
