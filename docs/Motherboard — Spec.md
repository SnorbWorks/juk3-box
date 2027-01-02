# Jukebox motherboard: spec (draft for the owner's check)

One board for the **next** record jukebox, replacing the two boards the 440 uses (the control board with the Pico, and the power board on the Pi). The 440 and the digital cabinet keep their own boards. Drafted 2027-01-02 from the owner's objectives, the two EasyEDA projects ("Rockola Hybrid Control Board"; "Hybrid Power board" in "Sidecar IO Bridge Board"), and the earlier Cuprio spec ("Jukebox Controller Board", spec step only).

## Objectives (owner)

1. **Audio quality comes first.** Whatever the layout needs to keep hum and hiss out, it gets.
2. **One board, everything plugs into it.** The Pi, the HiFiBerry and the Pico plug onto it as daughter cards; every cable in the cabinet ends on it.
3. **Same mechanism as the 440**, so the **same Pico pins** as the running firmware (`rockola440-owner/docs/hardware.md`). No firmware pin changes.
4. **The owner solders only through-hole parts** (plugs, sockets, headers, screw terminals, through-hole capacitors). JLCPCB solders everything else, top side only.
5. **Relays stay off the board**, mounted next to what they switch; the board gives each a plug.
6. **Compact.** No size limit, but as small as the parts allow.
7. **12 V LED strips**, so the LED copper can be thinner and cooler than it would be at 5 V.

## Daughter cards

| Card | How it fits | Notes |
|---|---|---|
| **Raspberry Pi 5** | **Upside down on top** of the motherboard: its own 2x20 header plugs into a 2x20 socket on the board. M2.5 standoffs on the Pi's 58 x 49 mm holes | Flipping the Pi **mirrors its header**: the socket's pin 1 is not where a HAT's would be. The footprint must be mirrored and checked before ordering. Its Ethernet and USB end sits **past the board's edge** (or over a cut-out), so the gap only has to clear the Active Cooler, as a HAT does. Keep the board under the Pi free of tall parts and leave air for the fan. The SD card ends up facing up (easy to reach) |
| **HiFiBerry DAC+ ADC Pro** | Its own 2x20 header elsewhere on the board, right side up as on a Pi, with its own standoffs (it ships with M2.5 x 12 mm spacers) | Pins it uses, per HiFiBerry's GPIO page: GPIO2/3 (pins 3, 5: I2C, "used for configuration"), GPIO18 to 21 (pins 12, 35, 38, 40: the sound interface), pins 27/28 (ID EEPROM, always reserved). No mute, reset or LED pins. Every power pin is connected too (5 V pins 2, 4; 3.3 V pins 1, 17; every GND), as HiFiBerry says a cabled connection needs. It has "three ultra-low-noise linear voltage regulators" and draws under 0.3 W. Sits in the **audio corner** (below). RCA outputs and the input jack face a board edge; exact positions from HiFiBerry's 3D model at layout. HiFiBerry calls anything but direct stacking "not a supported configuration": our short board traces are the same signals, so the risk is low, but it's ours |
| **Raspberry Pi Pico 2** | Two 1x20 sockets | Still linked to the Pi by a short USB cable (the Pi's USB isn't on its header). Powered from the board's 5 V through a Schottky diode into VSYS, so it can't feed back into USB |

## Power

Two supplies in, all grounds common at **one** point:

| In | Feeds | Protection |
|---|---|---|
| **24 V** (servo supply, as the 440's LRS-150-24) | The two servo plugs only | Input fuse, reverse-polarity protection, surge clamp, 2 x 1000 uF 35 V (through-hole) at the servo plugs |
| **12 V** (LED supply, about 300 W) | The 12 V LED outputs, and the on-board 5 V converter | Reverse-polarity protection rated for the full LED current, bulk capacitance, a fuse per output |

**On-board 12 V to 5 V converter, about 8 A**, the only converter on the board: synchronous, switching well above the audio range, shielded inductor, filtered in and out, placed at the far end from the audio corner. It feeds, each on its own fused branch:

| 5 V branch | Fuse |
|---|---|
| The Pi, through its header's 5 V pins, on wide copper | 5 A |
| The keypad LEDs (5 V RGBW single pixels) | 2.5 A |
| The Pico (VSYS via Schottky), level shifters, expander logic | small |
| The four relay plugs | about 1 A shared |
| The HiFiBerry, through its own filter (below) | small |

The Pi's 3.3 V and the Pico's 3.3 V stay separate. The Pi 5 powered through its header needs `usb_max_current_enable=1` (already set on the cabinets).

## Keeping the audio clean

- **Audio corner:** the HiFiBerry header at the opposite end from the 5 V converter and the LED terminals.
- **Its power:** its 5 V through a ferrite and LC filter. Its 3.3 V pins stay on the Pi's 3.3 V: it draws only a few mA there (logic), and its own three low-noise regulators make the audio supplies from 5 V. A separate 3.3 V could mismatch the logic levels with the Pi, so no.
- **LED current never crosses the audio or the Pi.** 12 V LED current runs between the 12 V input and the LED terminals on its own copper, there and back. Servo current does the same between the 24 V input and the servo plugs.
- **One ground join**, near the inputs. No LED or servo return shares copper with the Pi, the Pico or the audio.
- 2 layers, 2 oz copper on the power paths, solid ground pour.

## LED outputs

**Strip: WS2815** (owner, 2027-01-02): 12 V, RGB, one pixel per LED, backup data line (tied to GND at each strip's first pixel). Keypad stays on 5 V RGBW single pixels.

Data from the Pi through a 74AHCT125 level shifter (built in, in place of the Pixel Shifter boards) and a 330 Ohm resistor. Same Pi pins the platform uses now, so no software change.

| Output | Volts | Pixels (estimate, as the 440) | Data | Power |
|---|---|---|---|---|
| Matrix | 12 V | about 594 | GPIO10 | **Three** feed terminals along the matrix, each fused about 5 A; data on the first |
| Right | 12 V | about 170 | GPIO6 | Fused 5 A |
| Upper | 12 V | about 108 | GPIO13 | Fused 3 A |
| Keypad | **5 V** | 31 (RGBW single pixels) | GPIO12 | Fused 2.5 A |

Each output is a pluggable screw terminal rated 10 A, in the order **+, data, GND**. At full white the 12 V strips together draw roughly 15 to 18 A (check against the strip's datasheet); the platform's current caps keep real use well under that.

## Pico side (pins as the running firmware)

| Plug | Pins | Notes |
|---|---|---|
| Gripper servo | +24 V, GP12 (TX), GP13 (RX), GND | Locking Molex Mini-Fit Jr, 4 pins in 2 rows (+24 V and GND end up diagonal) |
| Magazine servo | +24 V, GP8 (TX), GP9 (RX), GND | Mini-Fit Jr, 4 pins in 2 rows |
| Magazine encoder | 3V3, mux channel 0 SDA, SCL, GND | |
| Gripper encoder | 3V3, mux channel 1 SDA, SCL, GND | |
| Rotary knob | 3V3, GP2 (CLK), GP3 (DT), GP4 (SW), GND | |
| Keypad | All 16 expander pins + 3V3 + GND (2x10) | Rows P00 to P04, columns P05 to P07 and P10 to P12, CANCEL P13, P14 to P17 spare |
| Service switch | GP10 (PROGRAM), GP11 (SET), GND | |
| A/B side switch | GP21, GND | |
| Cam switch No. 1 | GP27, GND | |
| Tonearm switch | GP28, GND | |
| **Gripper record switch** (new) | GP17, GND | Microswitch in the gripper arm |
| Turntable relay | +5 V, GP26, GND | |
| Amp relay | +5 V, GP22, GND | |
| **Preamp relay** (new) | +5 V, GP20, GND | |
| **Speaker relays** (new) | +5 V, GP16, GND | Both Valefod modules on this one plug |
| Spare | 3V3, GP7, GP14, GP18, GP19, GND | A small header for later |

**Pin order rule (owner): + first, signals in the middle, GND last**, so power and ground are never side by side. Two-pin switch plugs are signal, GND. The old boards' pin orders don't carry over (the owner makes new cables to fit). Plugs are JST-XH unless noted. Every input from a plug gets a series resistor and ESD protection. Each relay signal gets a 10 kOhm pull-down so no relay clicks on while the Pico boots.

On the board, as chips (JLC solders them): **TCA9548A** I2C mux at 0x70 (RESET on GP6 with pull-up; channel 0 magazine, channel 1 gripper); **PCF8575** expander at 0x20 (address pins tied, so it can't drift; INT on GP5 with pull-up); 4.7 kOhm pull-ups on GP0/GP1.

## Pi side

- **Clock:** RV-3032-C7 on the Pi's I2C with a CR2032 coin cell, from the Pi's 3.3 V (owner: on the board on purpose, so nothing else plugs into the Pi). The Pi 5's own clock needs its battery on a connector that faces the board once the Pi is flipped, and the official cell costs more; a CR2032 there would also need the Pi's charger left off. The board's own clock avoids all that for a dollar or two.
- **Two switch inputs** on a 3-pin plug: GPIO23, GPIO24, GND, with ESD protection.
- GPIO18 to 21 go only to the HiFiBerry. The Pi's I2C is shared by the clock and the HiFiBerry (different addresses).

## Extras (owner: yes)

- **Voltage and current sensing** (INA226, one each on 24 V, 12 V and the 5 V to the Pi) on the Pico's I2C: the jukebox can show LED and servo power, spot a stalled servo, and catch 5 V sags like the digital cabinet's undervoltage events. Firmware to read them comes later.
- **Power-on lights** for 24 V, 12 V and 5 V.
- No test points (owner).

## Silkscreen labels (owner, 2027-01-02)

Top silkscreen names everything so the board can be wired without a drawing:
- Every plug by what goes there (GRIPPER SERVO, TONEARM, LED MATRIX 1 ...), and every daughter card's outline and name (RASPBERRY PI 5, HIFIBERRY DAC+ ADC PRO, PICO 2) with pin 1 marked.
- Every pin's job beside it: +, -, DAT, SDA, SCL, TX, RX, CLK, DT, SW, +5V, +12V, +24V, 3V3, GND.
- Supply inputs with their voltage and polarity; fuses with what they protect.

## What the owner solders

All through-hole parts: the Pi socket, HiFiBerry header, Pico sockets, every JST-XH and Mini-Fit Jr plug, the screw terminals, the keypad and spare headers, the bulk capacitors, the coin-cell holder if it's through-hole. Everything else arrives soldered.

## Dropped from the earlier designs

- Cuprio's **on-board 12 V supply for the LEDs from 24 V**: never in; the LEDs get their own 12 V supply.
- Cuprio's optional Pi-to-Pico UART jumpers on GP16/GP17: those pins are now the speaker relays and the record switch.
- The power board's XT60 5 V input and the Pixel Shifter boards: replaced by the 12 V input with the on-board converter, and the built-in level shifter.

## The board as drawn (EasyEDA, 2027-01-02)

Project **Jukebox Motherboard** in the owner's EasyEDA Pro: schematic `P1` and board `PCB1`. Built by script from `hardware/motherboard/` (see its README).

- **Schematic:** 141 parts, 122 nets, all by LCSC number. Its netlist matches `design.py` pin for pin (512 of 512). The 515 schematic-DRC warnings "wire has multiple net names X, X" are cosmetic: each wire stub carries its net name twice.
- **Board:** 240 x 145.5 mm, 2 layers. Power runs down the left edge (12 V top-left, 5 V converter in the middle, 24 V bottom-left). The Pi sits face down in the middle with its header on the Pi's right long edge and its USB/Ethernet end past the top edge. The HiFiBerry is top-right, the Pico at the bottom centre, the plugs along the bottom edge, and the relay plugs on the right edge. 3.2 mm holes sit in the two bottom corners, with 2.7 mm holes under the Pi and HiFiBerry standoffs. Every plug, pin, card outline and pin 1 is labelled on the top silkscreen.
- **Pi header checked:** Pi pin 1 lands on the inner row at the bottom, 8.4 mm up from the Pi outline's edge; the 5 V pins are on the outer row.
- **Routing:** the power nets were routed first, then widened by script (up to 6 mm on the 12 V trunk to the fuses, 3 mm on the other main power paths), and the signals routed around them. **10 short connections are still unrouted** (the gate nets G12 and G24, FB5, LED24, and six small GND links near U4, U5 and U6). The ground pours are not on yet. Both were in progress when the browser tab froze.

**Before ordering, power paths need hand work.** The autorouter packs power tracks too tightly to widen everywhere. About 90 power segments are still thinner than their current needs. The worst:
- the Pi's 5 V feed (about 0.5 mm over 50 mm);
- each LED output from its fuse to its plug (0.5 mm over 10 to 20 mm);
- Q1 to RS1 on 24 V and Q2 to RS2 on 12 V (0.3 mm necks);
- the 5 V branches from L1.

They are fine electrically but would run hot. The fix is to drag them wider, or to draw copper areas for those nets, in the left power strip.

## Open checks

1. ~~HiFiBerry pins~~: answered 2027-01-02 from HiFiBerry's GPIO page (above). At layout: board outline, hole and jack positions from its 3D model.
2. **The Pi's flipped header:** footprint mirrored and pin 1 checked on the board (above). Still open: the socket height that clears the Active Cooler with air to spare.
3. **The 12 V strip:** WS2815 chosen. Size the 12 V supply (about 300 to 350 W at full white) and fuses from the chosen reel's datasheet.
4. ~~Encoder plug pin order~~: not needed, new cables (owner).
5. **Servo plug:** Mini-Fit Jr 4 circuits, 2 rows, vertical through-hole header (picked: Molex 39281043, LCSC C293502). Pre-crimped Mini-Fit Jr leads avoid buying a crimper.
6. **Power board bug to check on the old design:** its level-bar fuse input is on a net named `5V_IN` while the supply is `5v_IN`; EasyEDA may treat them as two nets. Worth a DRC run on that board if it is ever reordered.
7. **Order with 2 oz copper** (the board's power plan assumes it).
8. **HiFiBerry jack side and hole positions:** placed as a standard HAT (65 x 56 mm, holes 3.5 mm in); check against HiFiBerry's 3D model.
9. **Coin-cell holder BT1 polarity** on the footprint.
10. **Keypad expander address** is now 0x20 (address pins tied low); the old module scanned at 0x27, so the firmware needs the new address.
