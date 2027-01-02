# Jukebox motherboard: design scripts

The board is drawn in EasyEDA Pro, project **Jukebox Motherboard** (schematic `P1`, board `PCB1`). These files are the source it was built from, so it can be rebuilt or checked.

- `design.py` lists every part (LCSC number, value, section) and every pin's net. Running it writes `design.json` and checks there are no single-pin nets. The schematic was placed and wired from `design.json` by script, then checked against EasyEDA's netlist: 512 of 512 pin connections match.
- `layout.py` is the board plan in mm (origin bottom-left, y up): board size, the keep-out areas for the Pi, HiFiBerry and Pico, which plug sits on which edge, fixed spots for the main parts, the anchor each small part sits beside, and the silkscreen name and pin labels for every plug. Running it writes `layout.json`.
- `place_pcb.js` places the parts from `layout.json` (EasyEDA: Advanced > Run Script, with `globalThis.__L` set to the layout). Right-angle plugs are turned so their bodies face out over the edge.
- `silk.js` writes the silkscreen: plug names, pin labels, daughter-card outlines, pin-1 marks and section names. Labels that found no room were placed by hand afterwards (J1, J2, J3, J8), with a few small parts moved (C3, C4, C8, R4, R5, LED1 and the fuse column).

- `widen.js` widens power tracks after routing, as far as 0.2 mm clearance to other nets allows (EasyEDA's autorouter stalls when asked to route wide tracks itself).

Routing order that worked: power nets alone at normal width (autoRouting with every other net in `ignoreNets`), then `widen.js`, then everything else with `isKeep`. The router's result only lands after its Confirm button in the hidden auto-router panel is clicked.

Planned, not yet on the board: ground pours on both layers, split into GND_SRV (bottom-left, x 0-60, y 0-45 mm), GND_LED (top-left, x 0-66, y 99-145.5 mm) and GND (the rest), joined only through RJ1 and RJ2.
