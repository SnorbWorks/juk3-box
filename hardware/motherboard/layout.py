"""Jukebox motherboard: PCB placement plan (mm, origin bottom-left, y up).

Writes layout.json for the EasyEDA placement script. Board 240 x 145.5 mm.
Zones: power on the left (12 V top, 24 V bottom, 5 V converter between),
the Raspberry Pi face down in the middle with its USB/Ethernet end off the
top edge, the HiFiBerry in the top-right audio corner, the Pico and its plugs
along the bottom and right edges.
"""
import json, os

BOARD = (240.0, 145.5)

# Daughter-card areas: nothing but their own header may sit inside.
PI = (92.0, 80.0, 148.0, 165.0)          # Pi 5 footprint, face down, ports up past the edge
HIFI = (173.0, 86.0, 238.0, 142.0)        # HiFiBerry DAC+ ADC Pro (HAT size 65 x 56)
PICO = (94.5, 12.5, 145.5, 33.5)          # Pico 2 on two sockets
KEEPOUT = [PI, HIFI, PICO]

# Parts on a board edge: side (W/E/N/S) and the position along that edge.
EDGE = {
    'J1': ('W', 25), 'J4': ('W', 118),
    'J5': ('N', 10), 'J6': ('N', 25), 'J7': ('N', 37), 'J8': ('N', 52), 'J9': ('N', 68), 'J12': ('N', 84),
    'J2': ('S', 22), 'J3': ('S', 40), 'J18': ('S', 75),
    'J19': ('S', 100), 'J20': ('S', 113), 'J21': ('S', 123), 'J22': ('S', 132), 'J23': ('S', 141),
    'J24': ('S', 150), 'J16': ('S', 162), 'J17': ('S', 176), 'J29': ('S', 194),
    'J25': ('E', 14), 'J26': ('E', 26), 'J27': ('E', 38), 'J28': ('E', 50), 'J13': ('E', 72),
}

# Fixed centres (mm) and the pad test that sets their rotation.
FIXED = {
    # Pi header: 3.5 mm in from the Pi's right long edge; footprint pin 2 (Pi pin 1) inner-bottom
    'J10': (144.5, 112.5, 'pi'),
    'J11': (205.5, 138.5, 'hat'),
    'J14': (120.0, 14.0, 'row'), 'J15': (120.0, 31.78, 'row'),
    'U5': (26.0, 88.0, None), 'L1': (38.0, 88.0, None),
    'F3': (52.0, 130.0, None), 'F4': (52.0, 125.0, None), 'F5': (52.0, 120.0, None),
    'F6': (52.0, 115.0, None), 'F7': (52.0, 110.0, None), 'F8': (52.0, 104.0, None),
    'F1': (34.0, 36.0, None), 'F2': (34.0, 42.0, None),
    'RS3': (70.0, 100.0, None), 'F9': (82.0, 100.0, None), 'F10': (84.0, 130.0, None), 'F11': (222.0, 64.0, None),
    'U7': (72.0, 118.0, None), 'BT1': (76.0, 66.0, None), 'U8': (76.0, 76.0, None),
    'U10': (168.0, 24.0, None), 'U11': (78.0, 30.0, None),
    'U12': (104.0, 44.0, None), 'U13': (132.0, 44.0, None), 'U14': (150.0, 44.0, None), 'U9': (226.0, 76.0, None),
    'Q2': (31.0, 120.5, None), 'Q1': (20.0, 24.0, None),
}

ANCHOR = {
    'D1': 'J1', 'U1': 'Q1', 'C1': 'U1', 'RS1': 'Q1', 'U2': 'RS1', 'C2': 'U2', 'C3': 'J2', 'C4': 'J3',
    'R1': 'J2', 'R2': 'J2', 'R3': 'J3', 'R4': 'J3', 'R5': 'RS1', 'LED1': 'R5', 'RJ1': 'J1',
    'D2': 'J4', 'U3': 'Q2', 'C5': 'U3', 'C6': 'Q2', 'C7': 'Q2', 'RS2': 'Q2', 'U4': 'RS2', 'C8': 'U4',
    'R6': 'RS2', 'LED2': 'R6', 'RJ2': 'J4',
    'C10': 'U5', 'C11': 'U5', 'C12': 'U5', 'C13': 'U5', 'C14': 'U5', 'C15': 'U5',
    'C16': 'L1', 'C17': 'L1', 'C18': 'L1', 'C19': 'L1', 'C20': 'L1', 'C21': 'L1', 'C22': 'L1',
    'R7': 'U5', 'R8': 'U5', 'C23': 'U5', 'R9': 'U5', 'R10': 'U5', 'C24': 'U5', 'C25': 'U5',
    'R11': 'L1', 'LED3': 'R11', 'U6': 'RS3', 'C26': 'U6', 'D3': 'J15',
    'FB1': 'J11', 'C27': 'J11', 'C28': 'J11', 'C29': 'J10', 'C30': 'J10',
    'C31': 'U7', 'R12': 'U7', 'R13': 'U7', 'R14': 'U7', 'R15': 'U7',
    'C32': 'U8', 'R16': 'J13', 'R17': 'J13',
    'R18': 'U10', 'R19': 'U10', 'C33': 'U10', 'R20': 'U10', 'R21': 'U10', 'R22': 'U10', 'R23': 'U10', 'R24': 'U10',
    'C34': 'U11', 'R25': 'U11',
    'R26': 'U12', 'R27': 'U12', 'R28': 'U12', 'R29': 'U12', 'R30': 'U12',
    'R31': 'U13', 'R32': 'U13', 'R33': 'U13', 'R34': 'U14',
    'R35': 'J25', 'R36': 'J26', 'R37': 'J27', 'R38': 'J28',
}

# Silkscreen: connector names and the job of each pin, from its net.
NAME = {
    'J1': '24V IN (SERVOS)', 'J4': '12V IN (LEDS)', 'J2': 'GRIPPER SERVO', 'J3': 'MAGAZINE SERVO',
    'J5': 'LED MATRIX 1', 'J6': 'MATRIX PWR 2', 'J7': 'MATRIX PWR 3', 'J8': 'LED RIGHT', 'J9': 'LED UPPER',
    'J12': 'KEYPAD LED 5V', 'J18': 'KEYPAD', 'J19': 'KNOB', 'J20': 'SERVICE', 'J21': 'A/B SIDE', 'J22': 'CAM',
    'J23': 'TONEARM', 'J24': 'GRIP REC', 'J16': 'MAG ENC', 'J17': 'GRIP ENC', 'J29': 'SPARE',
    'J25': 'TURNTABLE', 'J26': 'AMP', 'J27': 'PREAMP', 'J28': 'SPEAKERS', 'J13': 'PI SW',
}
POWER_PLUGS = {'J1', 'J4', 'J2', 'J3', 'J5', 'J6', 'J7', 'J8', 'J9', 'J12'}


def pin_label(ref, net):
    if net.startswith('GND'):
        return '-' if ref in POWER_PLUGS else 'GND'
    for p, l in (('+24V', '+24V'), ('+12V', '+12V'), ('+5V', '+5V'), ('+3V3', '3V3'), ('PI_3V3', '3V3')):
        if net.startswith(p):
            return '+' if ref in POWER_PLUGS and ref not in ('J2', 'J3') else l
    table = {'DAT_': 'DAT', '_TX_C': 'TX', '_RX_C': 'RX', '_SDA': 'SDA', '_SCL': 'SCL', 'KNOB_CLK': 'CLK',
             'KNOB_DT': 'DT', 'KNOB_SW': 'SW', 'SVC_PROG': 'PROG', 'SVC_SET': 'SET', 'PI_SW1': 'GP23',
             'PI_SW2': 'GP24', 'RLY_': 'SIG', 'SW_': 'SIG'}
    for k, l in table.items():
        if k in net:
            return l
    if net.startswith('SPARE_'):
        return net[6:]
    return ''


here = os.path.dirname(os.path.abspath(__file__))
design = json.load(open(os.path.join(here, 'design.json')))
labels = {}
for p in design:
    if p['ref'] in NAME:
        labels[p['ref']] = {pin: pin_label(p['ref'], net) for pin, net in p['pins'].items()}
labels['J18'] = {}   # 20 pins: one summary line instead
plan = dict(board=BOARD, keepout=KEEPOUT, edge=EDGE, fixed=FIXED, anchor=ANCHOR, name=NAME, pinlabels=labels)
missing = [p['ref'] for p in design if p['ref'] not in EDGE and p['ref'] not in FIXED and p['ref'] not in ANCHOR]
assert not missing, missing
json.dump(plan, open(os.path.join(here, 'layout.json'), 'w'))
print('ok', len(EDGE), 'edge', len(FIXED), 'fixed', len(ANCHOR), 'anchored')
