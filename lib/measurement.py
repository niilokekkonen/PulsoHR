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
        self.sensor = ADC(Pin(sensor_pin))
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
        

# 4. order bandpass biquad filter, using Direct Form II Transposed
# y[n] = b0*x[n] + b1*x[n-1] + b2*x[n-2] - a1*y[n-1] - a2*y[n-2]
# coefficients of a and b were calculated using SciPy, check Butterworth_settings.ipynb
class Butterworth:
    def __init__(self):
        # first biquad (b1) coefficients
        # b0, b1, b2, a0, a1, a2
        # a0 = 1, so it's an useless variable to keep
        self.b1b0 = 0.00801714      
        self.b1b1 =  0.01603429
        self.b1b2 = 0.00801714
        self.b1a1= -1.74151056
        self.b1a2= 0.77409684    
        # second biquad (b2) coefficients
        # b0, b1,b2 a0, a1, a2
        self.b2b0 = 1
        self.b2b1 = -2
        self.b2b2 = 1
        self.b2a1 = -1.9859283   
        self.b2a2 = 0.98603847
        # Keeping track of data
        self.s1 = 0
        self.s2 = 0
        self.s3 = 0
        self.s4 = 0
    
    # The only difference is that this goes through
    # Two stages of filtering
    def process(self, x):
        # x = input, and y = output of function
        y = (self.b1b0 * x) + self.s1
        self.s1 = (self.b1b1 * x) - (self.b1a1 * y) + self.s2
        self.s2 = (self.b1b2 * x) - (self.b1a2 * y)
        
        processed = self.second_biquad(y)
        return processed
    
    def second_biquad(self, x):
        # X = input from Process function
        y = (self.b2b0 * x) + self.s3
        self.s3 = (self.b2b1 * x) - (self.b2a1 * y) + self.s4
        self.s4 = (self.b2b2 * x) - (self.b2a2 * y)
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
        self.peak_index = 0
        self.prev_peak = 0
        self.ibi_buf = []
        self.ibi_count = 0
        self.ibi_in_ms = 0

        
        # For peak detection
        self.above = False
        self.sample_count = 0
        # Variable to check if the signal passes the top line for the first
        self.first_pass = False
        self.hr_cooldown = 0
        
        # placeholder variables to prevent errors
        self.th_high = 0
        self.th_low = 0
        self.height = 0
        
        
        # butterworth filter
        self.filter = Butterworth()
    
    # FIX: Shorter treshold, reseting the buffer delays the beat detection too much        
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
            
            # High treshold, middle + 40% of height
            self.th_high = mid + 0.4 * self.height
            # Low treshold, middle - 10% of height 
            self.th_low = mid - 0.10 * self.height
            
    
    # Peak detect based on two points based on the signal 
    def detect_peak(self, sample):
        if self.sample_count < self.hr_cooldown:
            return
        
        # When sample is above high treshold
        if sample >= self.th_high and not self.above:
            self.above = True
            self.start_time = self.sample_count
            self.first_pass = False
       
        # When the sample goes below treshold, the peak is in between
        if sample < self.th_high and not self.first_pass:
            self.end_time = self.sample_count
            self.first_pass = True # Passed the high treshold.
           
        # When going below treshold, the peak is recognized as a real peak
        if sample <= self.th_low and self.first_pass and self.above:
            self.above = False
            self.pulse_width = self.end_time - self.start_time
            # The peak is almost a parabola, so the peak is between treshold points
            # Due to the parabolas symmetrical nature
            self.peak_index = self.start_time + (self.pulse_width / 2)
            # Setting the new cooldown
            self.hr_cooldown = self.sample_count + 50 # 200ms Debounce
            self.led.blinky()
            #print(self.peak_index)
            self.calc_hr(self.peak_index)


            
        
    # To calculate IBI and BPM
    def calc_hr(self, cur_peak):
        
        if self.prev_peak == 0:
            self.prev_peak = cur_peak
            return
        
        if cur_peak > 0:
            # peak difference in samples
            peak_diff = cur_peak - self.prev_peak
            
            # Difference in ms, ibi_in_ms = peak_diff * (1000/250)
            self.ibi_in_ms = peak_diff * 4
            self.ibi_count += 1
            self.ibi_buf.append(self.ibi_in_ms)
            # ibi & BPM
            self.ibi = self.ibi_in_ms #ms
            self.bpm = 60000 / self.ibi
            
            #print(self.bpm, self.ibi)
            self.prev_peak = cur_peak        

                
    # Scale the signal for plotting        
    def scale(self, signal):
        # Preventing division by 0
        if self.height <= 0:
            return 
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
        # 30 secs * 250 Hz = 7500 samples, in 30 seconds
        countdown = 30 * 250
        
        
        while True:
            # If 7500 samples have been passed, 30 seconds of measurement is complete
            if self.sample_count >= countdown:
                print(f"Measurement complete")
                self.timer.deinit()
                self.led.off()
                return self
            
            # Reading fifo when it's not empty
            while not self.sensor.samples.empty():
                sample = self.sensor.samples.get()
                self.sample_count += 1
                #print(sample)
            
                # filtered signal    
                filtered = self.filter.process(sample)
                # Calculate treshold, from filtered signal
                self.calc_th(filtered)
                print(filtered)
                
                # Detecting peaks after 2 seconds of data has passed.
                # Treshold is stable
                if self.sample_count >= 500:
                    self.detect_peak(filtered)
                
                self.led.update()
            
            
                
measure_hr = Measurement().measure()

                
                
        