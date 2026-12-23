# IS200 ESP32 cruise control - single source of truth for the schematic and the PCB
# ref: (footprint, value, {pad: net}, description)
FP = {
    'R':   'Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal',
    'C':   'Capacitor_THT:C_Disc_D3.0mm_W1.6mm_P2.50mm',
    'D35': 'Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal',
    'D201':'Diode_THT:D_DO-201AD_P15.24mm_Horizontal',
    'SMB': 'Diode_SMD:D_SMB_Handsoldering',
    'TO92':'Package_TO_SOT_THT:TO-92_Inline_Wide',
    'DIP14':'Package_DIP:DIP-14_W7.62mm_Socket',
    'DIP8':'Package_DIP:DIP-8_W7.62mm_Socket',
    'HDR10':'Connector_PinHeader_2.54mm:PinHeader_1x10_P2.54mm_Vertical',
    'MF6': 'Connector_Molex:Molex_Micro-Fit_3.0_43045-0600_2x03_P3.00mm_Horizontal',
    'MF8': 'Connector_Molex:Molex_Micro-Fit_3.0_43045-0800_2x04_P3.00mm_Horizontal',
    'G5V2':'Relay_THT:Relay_DPDT_Omron_G5V-2',
    'TSR': 'Converter_DCDC:Converter_DCDC_TRACO_TSR-1_THT',
    'ESP': 'lib:ESP32_D1_MINI_inner',
    'MH':  'MountingHole:MountingHole_3.2mm_M3',
}

PARTS = {
 # --- connectors ---
 'J1': ('MF6','X1 pedal', {1:'VPA_IN',2:'VPA2_IN',3:'VPA_OUT',4:'VPA2_OUT',5:'VC',6:'E2'}),
 'J2': ('MF8','X2 12V', {1:'+12V_IN',2:'GND',3:'ST1',4:'STP',5:'CCS',6:'SPD',7:'GND'}),   # 7 = second ground wire
 # --- power ---
 'D1': ('D201','1N5822', {1:'VBAT',2:'+12V_IN'}),            # 1=K, 2=A
 'D4': ('SMB','P6SMB24CA', {1:'VBAT',2:'GND'}),
 'PS1':('TSR','TSR1-2450', {1:'VBAT',2:'GND',3:'5V_DCDC'}),
 'D2': ('D201','1N5822', {1:'+5V',2:'5V_DCDC'}),
 # --- ESP32 D1 mini (inner rows) ---
 'U1': ('ESP','ESP32-D1-MINI', {4:'CCS_ADC',6:'RELAY',8:'SCK_3V',10:'CS_3V',12:'MOSI_3V',16:'+3V3',18:'ST1_ADC',
                                 25:'SCL',27:'SDA',29:'SPD_OUT',31:'STP_OUT',33:'GND',35:'+5V'}),
 # --- DAC + level shifter, powered from the ECU's VC ---
 'U2': ('DIP14','MCP4922-E/P', {1:'VC',3:'CS_5V',4:'SCK_5V',5:'SDI_5V',8:'GND',9:'VC',10:'DAC_B',
                                11:'VC',12:'GND',13:'VC',14:'DAC_A'}),
 'U3': ('DIP14','74AHCT125', {1:'GND',2:'SCK_3V',3:'SCK_5V',4:'GND',5:'MOSI_3V',6:'SDI_5V',7:'GND',
                              8:'CS_5V',9:'CS_3V',10:'GND',12:'GND',13:'GND',14:'VC'}),
 'C1': ('C','100n', {1:'VC',2:'GND'}),
 'C2': ('C','100n', {1:'VC',2:'GND'}),
 'R3': ('R','220', {1:'DAC_A',2:'VPA_DAC'}),
 'R4': ('R','220', {1:'DAC_B',2:'VPA2_DAC'}),
 # --- relay + driver (coil +: ST1-, hardware brake release) ---
 'K1': ('G5V2','G5V-2 12V', {1:'ST1',16:'COIL_N',4:'VPA_OUT',6:'VPA_IN',8:'VPA_DAC',
                              13:'VPA2_OUT',11:'VPA2_IN',9:'VPA2_DAC'}),
 'D3': ('D35','1N4148', {1:'ST1',2:'COIL_N'}),
 'Q1': ('TO92','BC337-40', {1:'COIL_N',2:'RLY_B',3:'GND'}),
 'R1': ('R','1k', {1:'RELAY',2:'RLY_B'}),
 'R2': ('R','100k', {1:'RLY_B',2:'GND'}),
 # --- ST1- sense: tells the firmware that the brake (or a broken wire) has dropped the relay ---
 'R19':('R','100k', {1:'ST1',2:'ST1_ADC'}),
 'R20':('R','27k', {1:'ST1_ADC',2:'GND'}),
 'C8': ('C','100n', {1:'ST1_ADC',2:'GND'}),
 # --- ADC (pedal, VC, E2) ---
 'U5': ('HDR10','ADS1115-M', {1:'+3V3',2:'GND',3:'SCL',4:'SDA',5:'GND',7:'ADC_A0',8:'ADC_A1',9:'ADC_A2',10:'E2'}),
 'R5': ('R','100k', {1:'VPA_IN',2:'ADC_A0'}),
 'R6': ('R','100k', {1:'ADC_A0',2:'GND'}),
 'R7': ('R','100k', {1:'VPA2_IN',2:'ADC_A1'}),
 'R8': ('R','100k', {1:'ADC_A1',2:'GND'}),
 'R9': ('R','100k', {1:'VC',2:'ADC_A2'}),
 'R10':('R','100k', {1:'ADC_A2',2:'GND'}),
 'C4': ('C','100n', {1:'ADC_A0',2:'GND'}),
 'C5': ('C','100n', {1:'ADC_A1',2:'GND'}),
 'C6': ('C','100n', {1:'ADC_A2',2:'GND'}),
 # --- speed and STP: LM393 ---
 'U4': ('DIP8','LM393', {1:'SPD_OUT',2:'VTH',3:'SPD_DIV',4:'GND',5:'STP_DIV',6:'VTH',7:'STP_OUT',8:'+5V'}),
 'C3': ('C','100n', {1:'+5V',2:'GND'}),
 'R11':('R','100k', {1:'SPD',2:'SPD_DIV'}),
 'R12':('R','100k', {1:'SPD_DIV',2:'GND'}),
 'R13':('R','100k', {1:'STP',2:'STP_DIV'}),
 'R14':('R','100k', {1:'STP_DIV',2:'GND'}),
 'R15':('R','100k', {1:'+3V3',2:'VTH'}),
 'R16':('R','100k', {1:'VTH',2:'GND'}),
 # --- steering-column switch ---
 'R17':('R','1k', {1:'+3V3',2:'CCS'}),
 'R18':('R','100k', {1:'CCS',2:'CCS_ADC'}),
 'C7': ('C','100n', {1:'CCS_ADC',2:'GND'}),
}
