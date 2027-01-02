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
| **HiFiBerry DAC+ ADC Pro** | Its own 2x20 header elsewhere on the board, right side up as on a Pi, with its own standoffs | Only the pins it uses are connected to the Pi socket: GPIO0/1 (ID chip), GPIO2/3 (I2C), GPIO18 to 21 (I2S), 5 V, 3.3 V, GND. Sits in the **audio corner** (below). Its jacks face a board edge |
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
- **Its power:** its 5 V through a ferrite and LC filter; if it takes 3.3 V from the header, that comes from its own low-noise regulator, not the Pi's 3.3 V (check the board first, see Open checks).
- **LED current never crosses the audio or the Pi.** 12 V LED current runs between the 12 V input and the LED terminals on its own copper, there and back. Servo current does the same between the 24 V input and the servo plugs.
- **One ground join**, near the inputs. No LED or servo return shares copper with the Pi, the Pico or the audio.
- 2 layers, 2 oz copper on the power paths, solid ground pour.

## LED outputs

Data from the Pi through a 74AHCT125 level shifter (built in, in place of the Pixel Shifter boards) and a 330 Ohm resistor. Same Pi pins the platform uses now, so no software change.

| Output | Volts | Pixels (estimate, as the 440) | Data | Power |
|---|---|---|---|---|
| Matrix | 12 V | about 594 | GPIO10 | **Three** feed terminals along the matrix, each fused about 5 A; data on the first |
| Right | 12 V | about 170 | GPIO6 | Fused 5 A |
| Upper | 12 V | about 108 | GPIO13 | Fused 3 A |
| Keypad | **5 V** | 31 (RGBW single pixels) | GPIO12 | Fused 2.5 A |

Each output is a pluggable screw terminal rated 10 A: power, GND, data. At full white the 12 V strips together draw roughly 15 to 18 A (check against the strip's datasheet); the platform's current caps keep real use well under that.

## Pico side (pins as the running firmware)

| Plug | Pins | Notes |
|---|---|---|
| Gripper servo | +24 V, GND, GND, GP12 (TX), GP13 (RX) | Locking Molex Mini-Fit Jr (owner's choice) |
| Magazine servo | +24 V, GND, GND, GP8 (TX), GP9 (RX) | Mini-Fit Jr |
| Magazine encoder | GND, 3V3, mux channel 0 SDA/SCL, GND | Same pin order as the current board |
| Gripper encoder | GND, 3V3, mux channel 1 SDA/SCL, GND | Same pin order as the current board |
| Rotary knob | GND, 3V3, GP4 (SW), GP3 (DT), GP2 (CLK) | Same pin order as the current board |
| Keypad | All 16 expander pins + 3V3 + GND (2x10) | Rows P00 to P04, columns P05 to P07 and P10 to P12, CANCEL P13, P14 to P17 spare |
| Service switch | GP10, GP11, GND | |
| A/B side switch | GND, GP21 | |
| Cam switch No. 1 | GND, GP27 | |
| Tonearm switch | GND, GP28 | |
| **Gripper record switch** (new) | GND, GP17 | Microswitch in the gripper arm |
| Turntable relay | GP26, +5 V, GND | |
| Amp relay | GP22, +5 V, GND | |
| **Preamp relay** (new) | GP20, +5 V, GND | |
| **Speaker relays** (new) | GP16, +5 V, GND | Both Valefod modules on this one plug |
| Spare | GP7, GP14, GP18, GP19, 3V3, GND | A small header for later |

Plugs are JST-XH unless noted. Every input from a plug gets a series resistor and ESD protection. Each relay signal gets a 10 kOhm pull-down so no relay clicks on while the Pico boots.

On the board, as chips (JLC solders them): **TCA9548A** I2C mux at 0x70 (RESET on GP6 with pull-up; channel 0 magazine, channel 1 gripper); **PCF8575** expander at 0x20 (address pins tied, so it can't drift; INT on GP5 with pull-up); 4.7 kOhm pull-ups on GP0/GP1.

## Pi side

- **Clock:** RV-3032-C7 on the Pi's I2C, CR2032 holder, from the Pi's 3.3 V (owner: on the board on purpose, so nothing else plugs into the Pi).
- **Two switch inputs** on a 3-pin plug: GPIO24, GND, GPIO23 (as the power board), with ESD protection.
- GPIO18 to 21 go only to the HiFiBerry. The Pi's I2C is shared by the clock and the HiFiBerry (different addresses).

## Extras (owner: yes)

- **Voltage and current sensing** (INA226, one each on 24 V, 12 V and the 5 V to the Pi) on the Pico's I2C: the jukebox can show LED and servo power, spot a stalled servo, and catch 5 V sags like the digital cabinet's undervoltage events. Firmware to read them comes later.
- **Power-on lights** for 24 V, 12 V and 5 V.
- No test points (owner).

## What the owner solders

All through-hole parts: the Pi socket, HiFiBerry header, Pico sockets, every JST-XH and Mini-Fit Jr plug, the screw terminals, the keypad and spare headers, the bulk capacitors, the coin-cell holder if it's through-hole. Everything else arrives soldered.

## Dropped from the earlier designs

- Cuprio's **on-board 12 V supply for the LEDs from 24 V**: never in; the LEDs get their own 12 V supply.
- Cuprio's optional Pi-to-Pico UART jumpers on GP16/GP17: those pins are now the speaker relays and the record switch.
- The power board's XT60 5 V input and the Pixel Shifter boards: replaced by the 12 V input with the on-board converter, and the built-in level shifter.

## Open checks before the schematic

1. **HiFiBerry DAC+ ADC Pro:** which header pins it really uses, and whether it draws 3.3 V from the header (from its schematic or by meter).
2. **The Pi's flipped header:** mirrored footprint, and the socket height that clears the Active Cooler with air to spare.
3. **The 12 V strip:** type (WS2815 or similar) and its current per pixel, to size the 12 V supply and fuses.
4. **Encoder plug pin order:** which pin is SDA and which SCL on the current board's encoder plugs, so the 440's cables fit.
5. **Servo plug:** Mini-Fit Jr size (2x3 or 2x2 plus a separate signal plug) for 24 V power plus the two UART wires.
6. **Power board bug to check on the old design:** its level-bar fuse input is on a net named `5V_IN` while the supply is `5v_IN`; EasyEDA may treat them as two nets. Worth a DRC run on that board if it is ever reordered.
