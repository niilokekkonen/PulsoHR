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
            self.oled.text("sw1 FOR MENU", x, y + 50, colour)
            self.oled.show()
            if self.rotary.is_pressed():
                self.oled.fill(0)
                self.measuring = True
                self.oled.show()
                self.measurement.measure(self.btn2)
                self.oled.fill(0)
                analyse_obj = Analysis(self.measurement.ibi_buff, self.measurement.ibi_count, self.measurement.bpm, self.measurement.avg_ibi)
                analyse_obj.calc_rmssd() # HRV analysis
                analyse_obj.calc_sdnn()
                self.oled.text(f'mean_bpm:{analyse_obj.bpm}', x, y, colour)
                self.oled.text(f'mean_ppi:{analyse_obj.mean_ppi}', x, y+10, colour)
                self.oled.text(f'rmssd:{analyse_obj.rmssd}', x, y +20, colour) # Show results
                self.oled.text(f'sdnn:{analyse_obj.sdnn}', x, y+30, colour)
                self.oled.show()
                self.send_measurement(analyse_obj) # Save the measurement to file
            elif self.btn1() == 0:
                self.measuring = False
                break
        
    # Save data to a file
    def send_measurement(self, analysis_object):
        gc.collect() # Collecting garbage to be sure
    
        # Placing values into dictionary
        self.last_measurement['timestamp'] = utime.time()
        self.last_measurement['data'] = analysis_object.ibi_buff
        self.last_measurement['type'] = 'RRI'
        try:
            with open('data.json', 'w') as save_file:
                ujson.dump(self.last_measurement, save_file)
                print('data saved succesfully')
                
        except Exception as save_error:
            print('Failed to save measured data', save_error)
            
        return self.last_measurement # Sending data for further analysis (Kubios)
        
        self.last_measurement = {}

# Start measurement
def start_measure():
    oled = OledDisplay().oled                
    start_obj = StartMeasurement(rot=knob(_rotA, _rotB, _rotSW), oled=oled)
    play = start_obj.start_measurement()
    

start_measure()

"""
EXAMPLE OF USAGE!
oled = OledDisplay().oled                
start_obj = StartMeasurement(rot=knob(_rotA, _rotB, _rotSW), oled=oled)
play = start_obj.start_measurement()
"""
