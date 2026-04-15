import micropython
micropython.alloc_emergency_exception_buf(200)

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
        #Fifo with 512 slots for samples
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
    # 60 ms timer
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
        

# 2. order Butterworth bandpass filter, using Direct Form II Transposed
# y[n] = b0*x[n] + b1*x[n-1] + b2*x[n-2] - a1*y[n-1] - a2*y[n-2]
# coefficients of a and b were calculated using SciPy, check Butterworth_settings.ipynb
class Butterworth:
    def __init__(self):
        # b0, b1, b2
        self.b = [ 0.05470406, 0, -0.05470406]
        # a0 = 1, a1, a2
        self.a = [ 1, -1.88939647,  0.89059187]
        
        # Keeping track of data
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
        self.peaks = []
        self.ibi_buf = []
        
        # For peak detection
        self.up = False
        self.prev_sample = 0
        self.sample_count = 0
        
        # placeholder Treshold to prevent errors
        self.th_high = 0
        self.th_low = 0
        self.height = 0
        
        
        # butterworth filter
        self.filter = Butterworth()
    
            
    # Calculating the treshold and setting min/max values    
    def calc_th(self, sample):
        self.buffer.append(sample)
        # Calculating the treshold after 2 seconds of data
        if len(self.buffer) >= 500:
            self.max_val = max(self.buffer)
            self.min_val = min(self.buffer)
            self.buffer = []    
            
            mid = (self.max_val + self.min_val) / 2
            self.height = self.max_val - self.min_val
            
            # High treshold, middle + 15% of height
            self.th_high = mid + 0.15 * self.height
            # Low treshold, middle - 15% of height 
            self.th_low = mid - 0.15 * self.height
            
    
    # Peak detect based on two points based on the signal 
    def detect_peak(self, sample):
        
        # Going up, if prev_sample < treshold and sample >= th High
        if self.prev_sample < self.th_high and sample >= self.th_high:
            self.up = True
        # Checking last state and if now going down
        elif self.up and sample < self.prev_sample:
            # Debounce based on samples
            if not self.peaks or self.sample_count - self.peaks[-1] > 70:
                self.peaks.append(self.sample_count)
                self.led.blinky()
                
                # Limiting peaks buffer
                if len(self.peaks) > 4:
                    self.peaks.pop(0)
    
                # The first 4 samples maybe    
                if len(self.peaks) == 4:
                    self.calc_hr()
            
            self.up = False
        self.prev_sample = sample
        
        
    # To calculate IBI and BPM
    def calc_hr(self):
        
        # To ensure enough peak times
        if len(self.peaks) < 3:
            return
        
        # peak difference in samples
        peak_diff = self.peaks[-1] - self.peaks[-2]
        # Difference in ms, freq = 250
        ibi_in_ms = peak_diff * (1000 / 250)
        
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
        # Preventing division by 0
        if self.height <= 0:
            return 0
        # Scalar factor 0.02 = signal * 1 / 50
        scaled = int((signal - self.min_val) / self.height * 100 - 50)
        return scaled
        
        
    # Method to process signal and control measurement    
    def measure(self):
        # Timer for heartbeat measurement
        self.timer = Piotimer(mode=Piotimer.PERIODIC,
                              freq=250,
                              callback=self.sensor.read_sensor)
        
        # 30 sec measurement perioid
        # 30 secs * 250 Hz = 7500 samples in 30 seconds
        countdown = 30 * 250
        
        # To Plot a neat signal
        self.plotter_count = 0
        
        while True:
            # If 7500 samples have been passed, 30 seconds of measurement is complete
            if self.sample_count > countdown:
                print(f"Measurement complete")
                self.sample_count = 0
                self.timer.deinit()
                self.led.off()
                break
            
            # Reading fifo when it's not empty
            while not self.sensor.samples.empty():
                sample = self.sensor.samples.get()
                self.sample_count += 1
            
                # filtered signal    
                filtered = self.filter.process(sample)
                self.plotter_count += 1
                
                self.calc_th(filtered)
                
                # Detecting peaks after 2 seconds of data has passed.
                # Treshold is stable
                if self.sample_count >= 500:
                    self.detect_peak(filtered)
                
                self.led.update()
            
            
                
measure_hr = Measurement().measure()

                
                
        