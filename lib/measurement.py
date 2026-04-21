import micropython
micropython.alloc_emergency_exception_buf(200)

from fifo import Fifo
import time, framebuf
from machine import Pin, ADC, I2C
from ssd1306 import SSD1306_I2C
from piotimer import Piotimer
import gc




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
                       freq=600000)
        
        self.oled_width = 128
        self.oled_height = 64
        self.oled = SSD1306_I2C(self.oled_width, self.oled_height, self.i2c)
        
        
        
class Measurement:
    def __init__(self):

        # Necessary oled abilities
        self.oled_unit = OledDisplay()
        self.oled = self.oled_unit.oled
        # Framebuffer size x = 128, y = 48
        self.framebuffer = framebuf.FrameBuffer(bytearray(128* 48 // 8), 128, 48, framebuf.MONO_VLSB, 128)
        self.prev_y = 47
        self.update_oled = False
        
        # Input, pin 27
        self.sensor = PulseSensor()
        
        # LED Pin 22
        self.led = Led()
        
        # Maximum and minimum values from Fifo
        self.min_val = 30000
        self.max_val = 36000 # 65535
        self.buffer = []
            
        # For peak analysis
        self.peak_index = 0
        self.prev_peak = 0
        self.prev_val = 0
        # Initializing ibi_buf, to store it in a single memory block
        # 30 sec measurement, max hr = 220, maximum amount of peaks in 30 seconds = 220 / 2 = 110
        self.ibi_buf = [0] * 120
        self.peak_count = 0
        self.ibi_in_ms = 0
        self.ibi_sum = 0
        # Placeholders
        self.bpm = 0
        self.avg_ibi = 0

        
        # For peak detection
        self.up = False
        self.sample_count = 0
        # Variable to check if the signal passes the top line for the first
        self.passed = False
        self.hr_cooldown = 0
        
        # placeholder variables to prevent errors
        self.th_high = 0
        self.th_low = 0
        self.height = 35500 
        
        
        # Fifo for calculating average
        self.avg_buf = Fifo(11, 'i')
        self.current_sum = 0
        self.avg_window = 10
        self.buf_count = 0

        
    
    # SMA, moving average filter
    def average(self, sample):
        # Adding sample into running sum
        self.current_sum += sample
        # if fifo has space, place sample
        try:
            self.avg_buf.put(sample)
            self.buf_count += 1
        # if fifo is full, remove sample from fifo and average
        except RuntimeError:
            value = self.avg_buf.get()
            self.current_sum -= value # substract the sample that leaves the fifo
            self.avg_buf.put(sample)
        if self.buf_count >= self.avg_window:
            self.buf_count = 10 # MAX window size
        return self.current_sum // self.buf_count
        

    
    # For plotting HR on the OLED
    def plot_hr(self, scaled_signal):
        # Scrolling to the left
        self.framebuffer.scroll(-1, 0)
        # Refreshing 'ghost' data
        self.framebuffer.line(127, 0, 127, 47, 0)
        
        self.new_y = int(47 - scaled_signal)
        # Drawing the signal
        self.framebuffer.line(126, self.prev_y, 127, self.new_y, 1)

        self.prev_y = self.new_y
        

        
        
       
    # Calculating the treshold and setting min/max values
    # Once every 2 seconds
    def calc_th(self, sample):
        self.buffer.append(sample)
        if len(self.buffer) >= 500:
            self.min_val = min(self.buffer)
            self.max_val = max(self.buffer)
            self.buffer = []
            mid = (self.max_val + self.min_val) // 2
            self.height = self.max_val - self.min_val
            if self.height != 0:    
                # High treshold, middle + 30% of height
                self.th_high = mid + 0.3 * self.height
                # Low treshold, middle - 15% of height
                self.th_low = mid - 0.15 * self.height
            
    
    # Peak detect based on two points based on the signal
    # prev = sample - 1, cur = sample
    def detect_peak(self, sample):
        # Start the algorithm when the signal starts rising
        if self.prev_val < sample:
            self.up = True
        # Turn point, peak found
        elif self.prev_val > sample:
            # When sample is above high treshold
            if sample > self.th_high and self.up and not self.passed:
                # Peak is one value behind the current sample
                self.precise_peak = self.sample_count - 1
                self.passed = True # Starting to pass the high treshold
               
        # When going below treshold, the peak is recognized as a real peak
        if sample <= self.th_low and self.passed and self.up:
            self.up = False
            self.passed = False # Starting the low threshold, reset high threshold 'lock'
            if self.sample_count >= self.hr_cooldown:
                self.peak_index = self.precise_peak
                # Setting the new cooldown
                self.hr_cooldown = self.sample_count + 50 # 50 * 4ms = 200ms Debounce
                self.led.blinky()
                #print(self.peak_index)
                self.calc_hr(self.peak_index)
        # Updating the previous value        
        self.prev_val = sample
      

            
        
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
            # Not accepting beats between 300 ms gap and 1714 ms gap
            # 300 ms = 200 BPM and 1714 = 35 BPM
            if 300 <= self.ibi_in_ms <= 1714:
                self.ibi_buf[self.peak_count] = self.ibi_in_ms
                self.peak_count += 1
                self.ibi_sum += self.ibi_in_ms
                if self.peak_count >= 120:
                    self.peak_count = 0
                    self.ibi_sum = 0
                # preventing division by zero
                if self.peak_count > 0:
                    # ibi & BPM
                    self.avg_ibi = self.ibi_sum // self.peak_count #ms
                    self.bpm = 60000 // self.avg_ibi
                
            # Updating the previous peak
            self.prev_peak = cur_peak

                
    # Scale the signal for plotting        
    def scale(self, signal):
        # Preventing division by 0
        if self.height <= 0:
            return 0
        # Relative scaling
        scaled = ((signal - self.min_val) * 44) / self.height
        if scaled >= 44:
            scaled = 44
        if scaled <= 0:
            scaled = 0
        return scaled
        
        
    # Method to process signal and control measurement    
    def measure(self):
        # Timer for heartbeat measurement
        self.timer = Piotimer(mode=Piotimer.PERIODIC,
                              freq=250,
                              callback=self.sensor.read_sensor)
        
        # 30 sec measurement period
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
                filtered = self.average(sample)
                # Calculate treshold, from filtered signal
                self.calc_th(filtered)
                #print(filtered)
                # Detecting peaks after 1 second of data has passed.
                # Treshold is stable
                if self.sample_count >= 250:
                    self.detect_peak(filtered)
                
                # Update the led every 60 ms, to only show peaks
                self.led.update()
                if self.sample_count % 6 == 0: # Updating the framebuffer every 6 samples
                    scaled_sig = self.scale(filtered)
                    self.plot_hr(scaled_sig)
                    
                # Updating oled 20 times a second (250/50) 
                if self.sample_count % 50 == 0:
                    self.update_oled = True
                    # Free the garbage every 50 samples just in case
                    gc.collect()
                    
            if self.update_oled:
                self.oled.fill_rect(0, 0, 128, 16, 0)
                self.oled.text(f"HR {self.bpm:.0f}", 0, 0, 1)
                self.oled.blit(self.framebuffer, 0, 16)
                self.oled.show()
                self.update_oled = False
            
                    
            
            
Measurement().measure()
gc.collect() # Collects garbage




# For checking how much memory is free/used
# Insert into the loop for a while
# micropython.mem_info(1), More indepth memory usage, max_block size 
# How much is free
# print(gc.mem_free())
# How much is being used
# print(gc.mem_alloc())