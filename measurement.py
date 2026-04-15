import micropython
micropython.alloc_emergency_exception_buf(200)

from filefifo import Filefifo
from fifo import Fifo
import time, framebuf
from machine import Pin, ADC, I2C
from ssd1306 import SSD1306_I2C
from piotimer import Piotimer




#Class for the pulse sensor
# Reads the pulse sensor values and saves it in fifo
class PulseSensor:
    def __init__(self, sensor_pin=27):
        self.sensor = ADC(Pin(sensor_pin, Pin.IN))
        #Fifo with 500 samples for analyzing, 12 sample 'buffer window'
        self.samples = Fifo(512, 'i')

    
    #Reading the sensor data    
    def read_sensor(self, p):
        
        #If fifo has space, add the reading
        try:
            adc_reading = self.sensor.read_u16()
            self.samples.put(adc_reading)
        
        #If not, skip
        except RuntimeError:
            pass
        

class Led:
    def __init__(self, pin_num=22):
        self.led = Pin(pin_num, Pin.OUT)
        self.led.off()
        self.off_time = 0
    
    # Timed blinking LED
    # 60 ms, timer
    def blinky(self, duration=60):
        self.led.on()
        self.off_time = time.ticks_add(time.ticks_ms(), duration)
    
    # Updater to shut down the LED
    def update(self):
        if self.led.value() and time.ticks_diff(time.ticks_ms(), self.off_time) >= 0:
            self.led.off()
    
    def off(self):
        self.led.off()
           
# Initializing the oled display and framebuffer           
class OledDisplay:
    def __init__(self):
        self.i2c = I2C(1,
                       scl=15,
                       sda=14,
                       freq=400000)
        
        self.oled_width = 128
        self.oled_height = 64
        self.oled = SSD1306_I2C(self.oled_width, self.oled_height, self.i2c)
        
        # Framebuffer size = 128 * 48 // 8 = 768 bytes, x_max = 128, y_max = 48
        self.framebuffer = framebuf.FrameBuffer(bytearray(128 * 48 // 8), 128, 48, framebuf.MONO_VLSB)
        

# 2. order Butterworth bandpass filter
# y[n] = b0*x[n] + b1*x[n-1] + b2*x[n-2] - a1*y[n-1] - a2*y[n-2]
# coefficients of a and b were counted using SciPy, check Butterwort_settings.ipynb
class Butterworth:
    def __init__(self):
        
        # b0, b1, b2
        self.b = [ 0.05470406, 0, -0.05470406]
        # a0, a1, a2
        self.a = [ 1, -1.88939647,  0.89059187]
        
        # Adding factors to memory
        self.s1 = 0
        self.s2 = 0
        
    def process(self, x):
        # x = input, and y = output of function
        y = (self.b[0] * x) + self.s1
        self.s1 = (self.b[1] * x) - (self.a[1] * y) + self.s2
        self.s2 = (self.b[2] * x) - (self.a[2] * y)
        
        return y
    
class Measurement:
    def __init__(self):

        # Necessary oled abilities
        self.oled_unit = OledDisplay()
        self.oled = self.oled_unit.oled
        self.framebuffer = self.oled_unit.framebuffer
        
        # Input, pin 27
        self.sensor = PulseSensor()
        
        # LED Pin 22
        self.led = Led()
        
        # Buffer for min/max analysis
        self.buffer = []
        
        # Maximum and minimum values from Fifo
        self.min_val = 0
        self.max_val = (2**16)-1  # 65535
        
        # For peak analysis
        self.peak_times = []
        self.ibi_buf = []
        
        # For peak detection
        self.up = False
        
        # Last peak time
        self.last_peak = 0 #ms
        # Cooldown between peaks
        self.peak_cd = 400 # ms
        self.prev_sample = 0
        
        # placeholder Treshold to prevent errors
        self.th_high = 50
        self.th_low = -10
        # Flag for treshold initialization
        self.th_init = False
        self._first_th_init = True
        
    
        # butterworth filter
        self.filter = Butterworth()
    
        
    
            
    # Calculating the treshold and setting min/max values    
    def calc_th(self, sample):
        self.buffer.append(sample)
        if len(self.buffer) >= 250:
            self.max_val = max(self.buffer)
            self.min_val = min(self.buffer)
            self.buffer = []
            
            # Treshold = middle + 0.3 * height
            mid = (self.max_val + self.min_val) / 2
            height = (self.max_val - self.min_val)
            
            # High treshold
            self.th_high = mid + 0.3 * height
            # Low treshold
            self.th_low = mid - 0.3 * height
            self.th_init = True
            if self._first_th_init:
                self.ibi_buf = []
                self.peak_times = []
                self._first_th_init = False
            
    
    # Peak detect based on two points based on the signal 
    def detect_peak(self, sample):
        now = time.ticks_ms()
        # Going up, if prev_sample < treshold and sample >= th High
        if self.prev_sample < self.th_high and sample >= self.th_high:
            self.up = True
        # Checking last state and if now going down
        elif self.up and sample < self.th_low:
            # Debounce based on time
            if time.ticks_diff(now, self.last_peak) > self.peak_cd:
                
                # Take the last_peak time in ms and place it in a list for analysis
                self.last_peak = now
                self.peak_times.append(self.last_peak)
                self.led.blinky()
                
                # Limiting peak time buffer
                if len(self.peak_times) > 4:
                    self.peak_times.pop(0)
                    
                # The first 4 samples are noisy    
                if len(self.peak_times) == 4:
                    self.calc_hr()
            
            self.up = False
        self.prev_sample = sample
        
        
    # To calculate IBI and BPM
    def calc_hr(self):
        
        # To ensure enough peak times
        if len(self.peak_times) < 3:
            return
        
        # inter beat interval in ms
        ibi_in_ms = self.peak_times[-1] - self.peak_times[-2]
        self.ibi_buf.append(ibi_in_ms)
        
        # limiting the ibi buffer
        if len(self.ibi_buf) > 8:
            self.ibi_buf.pop(0)
            
        if len(self.ibi_buf) >= 3:
            # Avg ibi and avg bpm
            self.avg_ibi = sum(self.ibi_buf) / len(self.ibi_buf)
            self.avg_bpm = 60000 / self.avg_ibi
            
            print(self.avg_bpm, self.avg_ibi)
                

                
    # Scale the signal for plotting        
    def scale(self, signal):
        # Skalar factor 0.02 = signal * 1 / 50
        scaled = int(signal * 0.02)
        
        if scaled > 100:
            scaled = 100
        if scaled < -100:
            scaled = -100
        return scaled
        
    # Method to process signal and control measurement    
    def measure(self):
        # Timer for heartbeat measurement
        self.timer = Piotimer(mode=Piotimer.PERIODIC,
                              freq=250,
                              callback=self.sensor.read_sensor)
        
        # Saving the current time
        start_time = time.ticks_ms()
        countdown = 30000 #ms = 30 seconds of measurement
        
        # To Plot a neat signal
        self.plotter_count = 0
        
        while True:
            
            #30 sec measurement perioid
            elapsed = time.ticks_diff(time.ticks_ms(), start_time)
            if elapsed > countdown:
                print(f"Measurement complete")
                self.led.off()
                break
            
            # Reading fifo when it's not empty
            while not self.sensor.samples.empty():
                sample = self.sensor.samples.get()
                
                  
                # filtered signal    
                filtered = self.filter.process(sample)
                self.plotter_count += 1
                
                self.calc_th(filtered)
                # When treshold is initialized, detect peaks
                if self.th_init:
                    self.detect_peak(filtered)
                if self.plotter_count >= 6:
                    scaled_filter = self.scale(filtered)
                    print(scaled_filter)
                    #print(scaled_filter, self.th_high, self.th_low)
                    self.plotter_count = 0
                
                
                self.led.update()
            
            
                
measure_hr = Measurement().measure()

                
                
        