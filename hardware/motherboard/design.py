"""Jukebox motherboard: every part, its LCSC number and the net on each pin.

Writes design.json for the EasyEDA placement script. Sections group parts on the
schematic and on the PCB. Net names follow docs/Motherboard — Spec.md.
"""
import json, collections

P = []  # parts


def part(ref, lcsc, value, section, pins, label=None):
    P.append(dict(ref=ref, lcsc=lcsc, value=value, section=section,
                  pins={str(k): v for k, v in pins.items() if v}, label=label))


def R(ref, lcsc, value, a, b, section):
    part(ref, lcsc, value, section, {1: a, 2: b})


def C(ref, lcsc, value, a, b, section):
    part(ref, lcsc, value, section, {1: a, 2: b})


# ---------------------------------------------------------------- parts used
R10K, R4K7, R1K, R330, R33, R75K, R51K, R180K, R100K = (
    'C25804', 'C23162', 'C21190', 'C23138', 'C23140', 'C23242', 'C23196', 'C22827', 'C25803')
C100N, C10U25, C22U25, C4U7, C22N, C150P, C47U10 = (
    'C14663', 'C15850', 'C45783', 'C19666', 'C21122', 'C388033', 'C96123')
C1000U35, C470U25, C220U16 = 'C2960416', 'C46867093', 'C2927891'
LED_G = 'C72043'
SHUNT2M, SHUNT5M, SHUNT10M = 'C695817', 'C393074', 'C5375464'
INA = 'C49851'

# ================================================================ 24 V servo power
S = '24V'
part('J1', 'C441204', '24V IN', S, {1: '+24V_IN', 2: 'GND_SRV'}, '24V IN')
part('D1', 'C113998', 'SMBJ30A', S, {1: '+24V_IN', 2: 'GND_SRV'})
part('U1', 'C2941042', 'LM74700', S, {6: '+24V_IN', 3: '+24V_IN', 2: 'GND_SRV', 5: 'G24', 4: '+24V_P', 1: 'VCAP24'})
C('C1', C100N, '100nF', 'VCAP24', '+24V_IN', S)
part('Q1', 'C67862', 'IRFH7440', S, {1: '+24V_IN', 2: '+24V_IN', 3: '+24V_IN', 4: 'G24',
                                    5: '+24V_P', 6: '+24V_P', 7: '+24V_P', 8: '+24V_P', 9: '+24V_P'})
R('RS1', SHUNT5M, '5mR', '+24V_P', '+24V', S)
part('U2', INA, 'INA226 24V 0x40', S, {1: 'GND', 2: 'GND', 4: 'PICO_SDA', 5: 'PICO_SCL', 6: '+3V3_PICO',
                                       7: 'GND', 8: '+24V', 9: '+24V', 10: '+24V_P'})
C('C2', C100N, '100nF', '+3V3_PICO', 'GND', S)
part('F1', 'C315961', 'RUEF300 GRIPPER', S, {1: '+24V', 2: '+24V_GRIP'})
part('F2', 'C315961', 'RUEF300 MAGAZINE', S, {1: '+24V', 2: '+24V_MAG'})
C('C3', C1000U35, '1000uF 35V', '+24V_GRIP', 'GND_SRV', S)
C('C4', C1000U35, '1000uF 35V', '+24V_MAG', 'GND_SRV', S)
part('J2', 'C293502', 'GRIPPER SERVO', S, {1: '+24V_GRIP', 2: 'GRIP_TX_C', 3: 'GRIP_RX_C', 4: 'GND_SRV'}, 'GRIPPER SERVO')
part('J3', 'C293502', 'MAGAZINE SERVO', S, {1: '+24V_MAG', 2: 'MAG_TX_C', 3: 'MAG_RX_C', 4: 'GND_SRV'}, 'MAGAZINE SERVO')
R('R1', R33, '33R', 'GRIP_TX', 'GRIP_TX_C', S)
R('R2', R33, '33R', 'GRIP_RX', 'GRIP_RX_C', S)
R('R3', R33, '33R', 'MAG_TX', 'MAG_TX_C', S)
R('R4', R33, '33R', 'MAG_RX', 'MAG_RX_C', S)
R('R5', R10K, '10k', '+24V', 'LED24', S)
part('LED1', LED_G, '24V ON', S, {2: 'LED24', 1: 'GND_SRV'})
R('RJ1', SHUNT2M, 'GND JOIN', 'GND_SRV', 'GND', S)   # the servo side's one ground join

# ================================================================ 12 V LED power
S = '12V'
part('J4', 'C98732', '12V IN', S, {2: '+12V_IN', 1: 'GND_LED'}, '12V IN')
part('D2', 'C113988', 'SMBJ15A', S, {1: '+12V_IN', 2: 'GND_LED'})
part('U3', 'C2941042', 'LM74700', S, {6: '+12V_IN', 3: '+12V_IN', 2: 'GND_LED', 5: 'G12', 4: '+12V_P', 1: 'VCAP12'})
C('C5', C100N, '100nF', 'VCAP12', '+12V_IN', S)
part('Q2', 'C67862', 'IRFH7440', S, {1: '+12V_IN', 2: '+12V_IN', 3: '+12V_IN', 4: 'G12',
                                    5: '+12V_P', 6: '+12V_P', 7: '+12V_P', 8: '+12V_P', 9: '+12V_P'})
C('C6', C470U25, '470uF 25V', '+12V_P', 'GND_LED', S)
C('C7', C470U25, '470uF 25V', '+12V_P', 'GND_LED', S)
R('RS2', SHUNT2M, '2mR', '+12V_P', '+12V', S)
part('U4', INA, 'INA226 12V 0x41', S, {1: 'GND', 2: '+3V3_PICO', 4: 'PICO_SDA', 5: 'PICO_SCL', 6: '+3V3_PICO',
                                       7: 'GND', 8: '+12V', 9: '+12V', 10: '+12V_P'})
C('C8', C100N, '100nF', '+3V3_PICO', 'GND', S)
part('F3', 'C5373322', 'RUEF500 MATRIX 1', S, {1: '+12V', 2: '+12V_MX1'})
part('F4', 'C5373322', 'RUEF500 MATRIX 2', S, {1: '+12V', 2: '+12V_MX2'})
part('F5', 'C5373322', 'RUEF500 MATRIX 3', S, {1: '+12V', 2: '+12V_MX3'})
part('F6', 'C5373322', 'RUEF500 RIGHT', S, {1: '+12V', 2: '+12V_RIGHT'})
part('F7', 'C315961', 'RUEF300 UPPER', S, {1: '+12V', 2: '+12V_UPPER'})
part('F8', 'C2760163', 'RUEF400 5V CONV', S, {1: '+12V', 2: '+12V_BUCK'})
part('J5', 'C441205', 'LED MATRIX 1', S, {1: '+12V_MX1', 2: 'DAT_MATRIX', 3: 'GND_LED'}, 'LED MATRIX 1')
part('J6', 'C441204', 'LED MATRIX 2', S, {1: '+12V_MX2', 2: 'GND_LED'}, 'LED MATRIX 2')
part('J7', 'C441204', 'LED MATRIX 3', S, {1: '+12V_MX3', 2: 'GND_LED'}, 'LED MATRIX 3')
part('J8', 'C441205', 'LED RIGHT', S, {1: '+12V_RIGHT', 2: 'DAT_RIGHT', 3: 'GND_LED'}, 'LED RIGHT')
part('J9', 'C441205', 'LED UPPER', S, {1: '+12V_UPPER', 2: 'DAT_UPPER', 3: 'GND_LED'}, 'LED UPPER')
R('R6', R4K7, '4.7k', '+12V', 'LED12', S)
part('LED2', LED_G, '12V ON', S, {2: 'LED12', 1: 'GND_LED'})
R('RJ2', SHUNT2M, 'GND JOIN', 'GND_LED', 'GND', S)   # the LED side's one ground join

# ================================================================ 12 V -> 5 V converter
S = '5V'
part('U5', 'C473372', 'TPS56C215', S, {1: 'BOOT5', 2: '+12V_BUCK', 11: '+12V_BUCK',
                                      3: 'GND', 4: 'GND', 5: 'GND', 8: 'GND', 9: 'GND', 10: 'GND',
                                      6: 'SW5', 7: 'SW5', 12: 'GND', 13: 'FB5', 14: 'SS5', 17: 'VREG5', 18: 'MODE5'})
for i in range(4):
    C(f'C{10+i}', C10U25, '10uF 25V', '+12V_BUCK', 'GND', S)
C('C14', C100N, '100nF', '+12V_BUCK', 'GND', S)
C('C15', C100N, '100nF', 'BOOT5', 'SW5', S)
part('L1', 'C19267547', '1.5uH 13A', S, {1: 'SW5', 2: '+5V'})
for i in range(6):
    C(f'C{16+i}', C22U25, '22uF', '+5V', 'GND', S)
C('C22', C220U16, '220uF 16V', '+5V', 'GND', S)
R('R7', R75K, '75k', '+5V', 'FB5', S)
R('R8', R10K, '10k', 'FB5', 'GND', S)
C('C23', C150P, '150pF', '+5V', 'FB5', S)
R('R9', R180K, '180k', 'VREG5', 'MODE5', S)   # 51k/180k: FCCM, ILIM, 1.2 MHz
R('R10', R51K, '51k', 'MODE5', 'GND', S)
C('C24', C4U7, '4.7uF', 'VREG5', 'GND', S)
C('C25', C22N, '22nF', 'SS5', 'GND', S)
R('R11', R1K, '1k', '+5V', 'LED5', S)
part('LED3', LED_G, '5V ON', S, {2: 'LED5', 1: 'GND'})
# 5 V branches
R('RS3', SHUNT10M, '10mR', '+5V', '+5V_PI_S', S)
part('U6', INA, 'INA226 PI 5V 0x44', S, {1: '+3V3_PICO', 2: 'GND', 4: 'PICO_SDA', 5: 'PICO_SCL', 6: '+3V3_PICO',
                                         7: 'GND', 8: '+5V_PI_S', 9: '+5V_PI_S', 10: '+5V'})
C('C26', C100N, '100nF', '+3V3_PICO', 'GND', S)
part('F9', 'C5373322', 'RUEF500 PI', S, {1: '+5V_PI_S', 2: '+5V_PI'})
part('F10', 'C2760136', 'RUEF250 KEYPAD LED', S, {1: '+5V', 2: '+5V_KEYLED'})
part('F11', 'C20801', '1.1A RELAYS', S, {1: '+5V', 2: '+5V_RLY'})
part('D3', 'C8678', 'SS34 PICO VSYS', S, {2: '+5V', 1: 'PICO_VSYS'})
part('FB1', 'C16902', 'HIFIBERRY 5V FILTER', S, {1: '+5V', 2: '+5V_HB'})
C('C27', C47U10, '47uF', '+5V_HB', 'GND', S)
C('C28', C100N, '100nF', '+5V_HB', 'GND', S)
C('C29', C47U10, '47uF', '+5V_PI', 'GND', S)
C('C30', C47U10, '47uF', '+5V_PI', 'GND', S)

# ================================================================ Raspberry Pi 5 (face down) + HiFiBerry
S = 'PI'
pi = {1: 'PI_3V3', 2: '+5V_PI', 3: 'PI_SDA', 4: '+5V_PI', 5: 'PI_SCL', 6: 'GND', 9: 'GND', 12: 'PI_GPIO18',
      14: 'GND', 16: 'PI_GPIO23', 17: 'PI_3V3', 18: 'PI_GPIO24', 19: 'PI_GPIO10', 20: 'GND', 25: 'GND',
      27: 'PI_ID_SD', 28: 'PI_ID_SC', 30: 'GND', 31: 'PI_GPIO6', 32: 'PI_GPIO12', 33: 'PI_GPIO13', 34: 'GND',
      35: 'PI_GPIO19', 38: 'PI_GPIO20', 39: 'GND', 40: 'PI_GPIO21'}
# The Pi sits face down, flipped about its long axis: its odd row lands on the socket's even row.
mirror = lambda n: n + 1 if n % 2 else n - 1
part('J10', 'C2897421', 'RASPBERRY PI 5 (FACE DOWN)', S, {mirror(n): net for n, net in pi.items()}, 'RASPBERRY PI 5')
hb = {1: 'PI_3V3', 17: 'PI_3V3', 2: '+5V_HB', 4: '+5V_HB', 3: 'PI_SDA', 5: 'PI_SCL', 12: 'PI_GPIO18',
      35: 'PI_GPIO19', 38: 'PI_GPIO20', 40: 'PI_GPIO21', 27: 'PI_ID_SD', 28: 'PI_ID_SC'}
for g in (6, 9, 14, 20, 25, 30, 34, 39):
    hb[g] = 'GND'
part('J11', 'C3012260', 'HIFIBERRY DAC+ ADC PRO', S, hb, 'HIFIBERRY DAC+ ADC PRO')
# LED data level shifter
part('U7', 'C36365', '74AHCT125', S, {1: 'GND', 4: 'GND', 10: 'GND', 13: 'GND', 7: 'GND', 14: '+5V',
                                     2: 'PI_GPIO10', 3: 'DAT_MATRIX_B', 5: 'PI_GPIO6', 6: 'DAT_RIGHT_B',
                                     9: 'PI_GPIO13', 8: 'DAT_UPPER_B', 12: 'PI_GPIO12', 11: 'DAT_KEY_B'})
C('C31', C100N, '100nF', '+5V', 'GND', S)
R('R12', R330, '330R', 'DAT_MATRIX_B', 'DAT_MATRIX', S)
R('R13', R330, '330R', 'DAT_RIGHT_B', 'DAT_RIGHT', S)
R('R14', R330, '330R', 'DAT_UPPER_B', 'DAT_UPPER', S)
R('R15', R330, '330R', 'DAT_KEY_B', 'DAT_KEY', S)
part('J12', 'C441205', 'KEYPAD LED', S, {1: '+5V_KEYLED', 2: 'DAT_KEY', 3: 'GND'}, 'KEYPAD LED 5V')
# clock
part('U8', 'C5366550', 'RV-3032-C7', S, {1: 'VBAT', 2: 'PI_SDA', 4: 'GND', 5: 'GND', 6: 'PI_3V3', 8: 'PI_SCL'})
C('C32', C100N, '100nF', 'PI_3V3', 'GND', S)
part('BT1', 'C964758', 'CR2032', S, {1: 'VBAT', 2: 'GND'})
# Pi switch inputs
part('J13', 'C144394', 'PI SWITCHES', S, {1: 'PI_SW1_C', 2: 'PI_SW2_C', 3: 'GND'}, 'PI SW')
R('R16', R1K, '1k', 'PI_GPIO23', 'PI_SW1_C', S)
R('R17', R1K, '1k', 'PI_GPIO24', 'PI_SW2_C', S)
part('U9', 'C85364', 'SRV05-4', S, {1: 'PI_SW1_C', 2: 'GND', 3: 'PI_SW2_C', 5: 'PI_3V3'})

# ================================================================ Pico 2 and its plugs
S = 'PICO'
pico = {1: 'PICO_SDA', 2: 'PICO_SCL', 3: 'GND', 4: 'KNOB_CLK', 5: 'KNOB_DT', 6: 'KNOB_SW', 7: 'PCF_INT',
        8: 'GND', 9: 'MUX_RST', 10: 'SPARE_GP7', 11: 'MAG_TX', 12: 'MAG_RX', 13: 'GND', 14: 'SVC_PROG',
        15: 'SVC_SET', 16: 'GRIP_TX', 17: 'GRIP_RX', 18: 'GND', 19: 'SPARE_GP14', 21: 'RLY_SPK',
        22: 'SW_GRIPREC', 23: 'GND', 24: 'SPARE_GP18', 25: 'SPARE_GP19', 26: 'RLY_PRE', 27: 'SW_AB', 28: 'GND',
        29: 'RLY_AMP', 31: 'RLY_TT', 32: 'SW_CAM', 33: 'GND', 34: 'SW_TONE', 36: '+3V3_PICO', 38: 'GND',
        39: 'PICO_VSYS'}
part('J14', 'C2897383', 'PICO 2 PINS 1-20', S, {n: pico.get(n) for n in range(1, 21)}, 'PICO 2')
# right socket is placed pin 1 at the top, beside Pico pin 40
part('J15', 'C2897383', 'PICO 2 PINS 21-40', S, {k: pico.get(41 - k) for k in range(1, 21)})
R('R18', R4K7, '4.7k', 'PICO_SDA', '+3V3_PICO', S)
R('R19', R4K7, '4.7k', 'PICO_SCL', '+3V3_PICO', S)
# mux
part('U10', 'C130026', 'TCA9548A 0x70', S, {1: 'GND', 2: 'GND', 21: 'GND', 3: 'MUX_RST', 4: 'ENC_MAG_SDA',
                                           5: 'ENC_MAG_SCL', 6: 'ENC_GRIP_SDA', 7: 'ENC_GRIP_SCL', 12: 'GND',
                                           22: 'PICO_SCL', 23: 'PICO_SDA', 24: '+3V3_PICO'})
C('C33', C100N, '100nF', '+3V3_PICO', 'GND', S)
R('R20', R10K, '10k', 'MUX_RST', '+3V3_PICO', S)
for i, n in enumerate(('ENC_MAG_SDA', 'ENC_MAG_SCL', 'ENC_GRIP_SDA', 'ENC_GRIP_SCL')):
    R(f'R{21+i}', R4K7, '4.7k', n, '+3V3_PICO', S)
part('J16', 'C144395', 'MAGAZINE ENCODER', S, {1: '+3V3_PICO', 2: 'ENC_MAG_SDA', 3: 'ENC_MAG_SCL', 4: 'GND'}, 'MAG ENCODER')
part('J17', 'C144395', 'GRIPPER ENCODER', S, {1: '+3V3_PICO', 2: 'ENC_GRIP_SDA', 3: 'ENC_GRIP_SCL', 4: 'GND'}, 'GRIP ENCODER')
# expander + keypad
kp = ['P00', 'P01', 'P02', 'P03', 'P04', 'P05', 'P06', 'P07', 'P10', 'P11', 'P12', 'P13', 'P14', 'P15', 'P16', 'P17']
pcf_pin = {'P00': 4, 'P01': 5, 'P02': 6, 'P03': 7, 'P04': 8, 'P05': 9, 'P06': 10, 'P07': 11,
           'P10': 13, 'P11': 14, 'P12': 15, 'P13': 16, 'P14': 17, 'P15': 18, 'P16': 19, 'P17': 20}
pcf = {1: 'PCF_INT', 2: 'GND', 3: 'GND', 21: 'GND', 12: 'GND', 22: 'PICO_SCL', 23: 'PICO_SDA', 24: '+3V3_PICO'}
for p in kp:
    pcf[pcf_pin[p]] = 'KP_' + p
part('U11', 'C2863388', 'PCF8575 0x20', S, pcf)
C('C34', C100N, '100nF', '+3V3_PICO', 'GND', S)
R('R25', R10K, '10k', 'PCF_INT', '+3V3_PICO', S)
keyhdr = {1: '+3V3_PICO', 20: 'GND'}
for i, p in enumerate(kp):
    keyhdr[2 + i] = 'KP_' + p
part('J18', 'C9900049144', 'KEYPAD', S, keyhdr, 'KEYPAD')
# switch inputs: series 1k + ESD
ins = [('KNOB_CLK', 'R26'), ('KNOB_DT', 'R27'), ('KNOB_SW', 'R28'), ('SVC_PROG', 'R29'), ('SVC_SET', 'R30'),
       ('SW_AB', 'R31'), ('SW_CAM', 'R32'), ('SW_TONE', 'R33'), ('SW_GRIPREC', 'R34')]
for net, ref in ins:
    R(ref, R1K, '1k', net, net + '_C', S)
esd = [n + '_C' for n, _ in ins]
for u, chunk in zip(('U12', 'U13', 'U14'), (esd[0:4], esd[4:8], esd[8:9])):
    pins = {2: 'GND', 5: '+3V3_PICO'}
    for pin, net in zip((1, 3, 4, 6), chunk):
        pins[pin] = net
    part(u, 'C85364', 'SRV05-4', S, pins)
part('J19', 'C157991', 'ROTARY KNOB', S, {1: '+3V3_PICO', 2: 'KNOB_CLK_C', 3: 'KNOB_DT_C', 4: 'KNOB_SW_C', 5: 'GND'}, 'KNOB')
part('J20', 'C144394', 'SERVICE SWITCH', S, {1: 'SVC_PROG_C', 2: 'SVC_SET_C', 3: 'GND'}, 'SERVICE')
part('J21', 'C158012', 'A/B SIDE', S, {1: 'SW_AB_C', 2: 'GND'}, 'A/B SIDE')
part('J22', 'C158012', 'CAM', S, {1: 'SW_CAM_C', 2: 'GND'}, 'CAM')
part('J23', 'C158012', 'TONEARM', S, {1: 'SW_TONE_C', 2: 'GND'}, 'TONEARM')
part('J24', 'C158012', 'GRIPPER RECORD', S, {1: 'SW_GRIPREC_C', 2: 'GND'}, 'GRIP REC')
# relays
for j, (net, name, r) in enumerate((('RLY_TT', 'TURNTABLE', 'R35'), ('RLY_AMP', 'AMP', 'R36'),
                                    ('RLY_PRE', 'PREAMP', 'R37'), ('RLY_SPK', 'SPEAKERS', 'R38'))):
    part(f'J{25+j}', 'C144394', name + ' RELAY', S, {1: '+5V_RLY', 2: net, 3: 'GND'}, name)
    R(r, R10K, '10k', net, 'GND', S)
part('J29', 'C144397', 'SPARE', S, {1: '+3V3_PICO', 2: 'SPARE_GP7', 3: 'SPARE_GP14', 4: 'SPARE_GP18',
                                   5: 'SPARE_GP19', 6: 'GND'}, 'SPARE')

# ---------------------------------------------------------------- checks
refs = collections.Counter(p['ref'] for p in P)
assert all(v == 1 for v in refs.values()), [k for k, v in refs.items() if v > 1]
nets = collections.defaultdict(list)
for p in P:
    for pin, net in p['pins'].items():
        nets[net].append(f"{p['ref']}.{pin}")
single = {n: v for n, v in nets.items() if len(v) < 2}
json.dump(P, open(__file__.replace('design.py', 'design.json'), 'w'), indent=0)
print(len(P), 'parts,', len(nets), 'nets')
print('single-pin nets:', single)
