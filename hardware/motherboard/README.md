# Jukebox motherboard: design scripts

The board is drawn in EasyEDA Pro, project **Jukebox Motherboard** (schematic `P1`, board `PCB1`). These files are the source it was built from, so it can be rebuilt or checked.

- `design.py` lists every part (LCSC number, value, section) and every pin's net. Running it writes `design.json` and checks there are no single-pin nets. The schematic was placed and wired from `design.json` by script, then checked against EasyEDA's netlist: 512 of 512 pin connections match.
- `layout.py` is the board plan in mm (origin bottom-left, y up): board size, the keep-out areas for the Pi, HiFiBerry and Pico, which plug sits on which edge, fixed spots for the main parts, the anchor each small part sits beside, and the silkscreen name and pin labels for every plug. Running it writes `layout.json`.
- `place_pcb.js` places the parts from `layout.json` (EasyEDA: Advanced > Run Script, with `globalThis.__L` set to the layout). Right-angle plugs are turned so their bodies face out over the edge.
- `silk.js` writes the silkscreen: plug names, pin labels, daughter-card outlines, pin-1 marks and section names. Labels that found no room were placed by hand afterwards (J1, J2, J3, J8), with a few small parts moved (C3, C4, C8, R4, R5, LED1 and the fuse column).

Power tracks use two design rules set in EasyEDA: `PWR_HEAVY` (2 mm, min 1.5) for the 24 V, 12 V and 5 V main paths and their grounds, `PWR_LIGHT` (0.6 mm) for the smaller 5 V and 3.3 V branches. The bottom and top layers carry three ground pours: GND_SRV (bottom-left, servo side), GND_LED (top-left, LED side) and GND (everything else), joined only through RJ1 and RJ2.
