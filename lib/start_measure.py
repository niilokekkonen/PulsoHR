from measurement import Measurement
from oled_obj import OledDisplay
from analyze import Analysis
from data_loader import load_data
import micropython, gc

from lib.KNOB import knob

import framebuf, ujson, utime
from machine import Pin
_sw1_pin = const(8)
_sw0_pin = const(9)
_rotA = const(10)
_rotB = const(11)
_rotSW = const(12)


class StartMeasurement:
    def __init__(self, rot, oled, button_pin=_sw1_pin):
        # Making instances of objects
        self.oled = oled
        self.measurement = Measurement(self.oled)
        self.rotary = rot
        self.btn1 = Pin(button_pin, Pin.IN, Pin.PULL_UP)
        self.btn2 = Pin(_sw0_pin, Pin.IN, Pin.PULL_UP)

        self.measuring = False
        
        # Dictionary for JSON saving
        self.last_measurement = {}
    
    # Loop to control measurement
    def start_measurement(self):
        # Starting the measurement loop
        x = 0
        y = 5
        colour = 1
        while not self.measuring:
            self.oled.text("PLACE YOUR", x, y, colour)
            self.oled.text("FINGER ON", x, y + 10, colour)
            self.oled.text("ON THE SENSOR",x, y + 20, colour)
            self.oled.text("THEN PRESS ROT", x, y + 30, colour)
            self.oled.text("sw1 FOR MENU", x, y + 40, colour)
            self.oled.show()
            if self.rotary.is_pressed():
                self.oled.fill(0)
                self.measuring = True
                self.oled.show()
                self.measurement.measure(self.btn2)
                self.oled.fill(0)
                analyse_obj = Analysis(self.measurement.ibi_buff, self.measurement.ibi_count, self.measurement.bpm, self.measurement.avg_ibi)
                analyse_obj.calc_rmssd()
                analyse_obj.calc_sdnn()
                self.oled.show()
                self.save_measurement(analyse_obj)
            elif self.btn1() == 0:
                self.measuring = False
                break
        
    # Save data to a file
    def save_measurement(self, analysis_object):
        gc.collect() # Collecting garbage to be sure
        data_list = load_data()
        micropython.mem_info(1)
        
        # Keeping only the last 3 measurements in JSON file
        if len(data_list) > 3:
            data_list.pop(0)
    
        # Placing values into dictionary
        self.last_measurement['timestamp'] = utime.time()
        self.last_measurement['data'] = analysis_object.ibi_buff
        self.last_measurement['type'] = 'RRI'
        self.last_measurement['bpm'] = analysis_object.bpm
        self.last_measurement['mean_ppi'] = analysis_object.mean_ppi
        self.last_measurement['rmssd'] = analysis_object.rmssd
        self.last_measurement['sdnn'] = analysis_object.sdnn
        data_list.append(self.last_measurement)
        try:
            with open('data.json', 'w') as save_file:
                ujson.dump(data_list, save_file)
                print('data saved succesfully')
                
        except Exception as save_error:
            print('Failed to save measurement data', save_error)
            
        self.last_measurement = {}

def start_measure():
    oled = OledDisplay().oled                
    start_obj = StartMeasurement(rot=knob(_rotA, _rotB, _rotSW), oled=oled)
    play = start_obj.start_measurement()

"""
EXAMPLE OF USAGE!
oled = OledDisplay().oled                
start_obj = StartMeasurement(rot=knob(_rotA, _rotB, _rotSW), oled=oled)
play = start_obj.start_measurement()
"""
