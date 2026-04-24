import micropython
micropython.alloc_emergency_exception_buf(200)

from fifo import Fifo
import time, framebuf
from machine import Pin, ADC
from piotimer import Piotimer
from oled_obj import OledDisplay
import array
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
        
# Controls signal processing           
class SignalProcessor:
    def __init__(self):
        # Initialising middle point
        self.m0 = (65535 // 2)
        
        self.avg_window = 10
        # array for calculating average
        # Unsigned short, 16bit unsigned integer
        self.avg_buf = array.array('H', [0] * self.avg_window)
        # Pointer for avg buf
        self.index = 0
        self.current_sum = 0 # running sum
        
        
                # SMA, moving average filter
    def average(self, sample):
        # Taking the old value
        old_val = self.avg_buf[self.index]
        # Changing the sum
        self.current_sum = self.current_sum + sample - old_val
        # Putting the sample into ring buffer
        self.avg_buf[self.index] = sample
        self.index += 1
        # when index reaches size of window, back to start 
        if self.index >= self.avg_window:
            self.index = 0 # Reset pointer
        self.avg = self.current_sum // self.avg_window
        return self.avg
    
    
            # Following the middle (m0) value with Exponential Moving Average
    def follow_middle(self, filt_sample):
        alpha = 0.01
        # Expontial avergae with 1% of the filtered sample and 0.99% old m0 level 
        self.m0 = alpha * filt_sample + (1 - alpha) * self.m0
        return self.m0
    
        
class PeakDetector:
    def __init__(self):    
        # For peak analysis
        self.peakIndex = 0
        self.prev_peak = 0
        self.possible_peak = 0
        self.prev_val = 0
        
                # For peak detection
        self.above = False
        self.sample_count = 0
        # Variable to check if the signal passes the top line for the first
        self.passed = False
        self.hr_cooldown = 0
        
        # placeholder variables to prevent errors
        self.th_high = 0
        self.th_low = 0
        self.temp_min = 65535
        self.temp_max = 0
        

    # Update max/min values            
    def update_min(self, filt_sample):      
        if filt_sample < self.temp_min:
            self.temp_min = filt_sample
        
    def update_max(self, filt_sample, current_count):
        if filt_sample > self.temp_max: 
            self.temp_max = filt_sample
            self.max_index = current_count
  
    # Calculates treshold      
    def calc_th(self, m0):
        # Temporary height used for dynamic treshold
        temp_height = self.temp_max - self.temp_min
        high_offset = temp_height * 0.3
        low_offset = -temp_height * 0.2 
        self.th_high = m0 + high_offset
        self.th_low = m0 + low_offset
        # Reset height for new round
        self.temp_min = 65535
        self.temp_max = 0

    
    # Peak detect based on two points based on the signal
    # prev = sample - 1, cur = sample
    def detect_peak(self, sample, sample_count, led_obj):
        found_now = 0
        # Signal going up, over high threshold
        if self.prev_val < self.th_high and sample >= self.th_high:
            self.above = True # We are above high threshold
        # Signal goes below low threshold
        elif self.above and sample <= self.th_low:
            self.peakIndex = self.sample_count
            led_obj.blinky()
            found_now = sample_count
            self.above = False
        self.prev_val = sample
        return found_now
        
        
# Class that controls the measurement
class Measurement:
    def __init__(self, oled):

        # Necessary oled abilities
        self.oled = oled
        # Framebuffer size x = 128, y = 48
        # Bytearray size = 768 bytes
        self.framebuffer = framebuf.FrameBuffer(bytearray(128 * 48 // 8), 128, 48, framebuf.MONO_VLSB, 128)
        self.prev_y = 47
        self.update_oled = False
        
        # Input, pin 27
        self.sensor = PulseSensor()
        
        # LED Pin 22
        self.led = Led()
        self.signalProcessor = SignalProcessor()
        self.peakDetector = PeakDetector()
        
        # Initializing ibi_buf, to store it in a single memory block
        # 30 sec measurement, max hr = 220, maximum amount of peaks in 30 seconds = 220 / 2 = 110
        self.ibi_buf = []
        self.ibi_count = 0
        self.ibi_index = 0
        self.ibi_in_ms = 0
        self.ibi_sum = 0
        
        # Placeholders
        self.bpm = 0
        self.avg_ibi = 0
        # Counter
        self.sample_count = 0
        self.prev_peak = 0
        self.cur_peak = 0
        
    # For plotting HR on the OLED
    # Updates framebuffer
    def plot_hr(self, scaled_signal):
        # Scrolling to the left
        self.framebuffer.scroll(-1, 0)
        # Refreshing 'ghost' data
        self.framebuffer.line(127, 0, 127, 47, 0)
        
        self.new_y = int(47 - scaled_signal)
        # Drawing the signal
        self.framebuffer.line(126, self.prev_y, 127, self.new_y, 1)
        self.prev_y = self.new_y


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
            # Not accepting beats that have a gap of 300 and 1714 ms
            # 300 ms = 200 BPM and 1714 = 35 BPM
            if 300 <= self.ibi_in_ms <= 1714:
                self.ibi_buf.append(self.ibi_in_ms)
                self.ibi_sum += self.ibi_in_ms
                self.ibi_count += 1
                # Keeping the last 10 samples,
                index = len(self.ibi_buf) - 31
                if len(self.ibi_buf) > 30:
                    self.ibi_sum -= self.ibi_buf[index]
                    self.ibi_count = 30
                # preventing division by zero
                if self.ibi_count > 0:
                    # ibi & BPM
                    self.avg_ibi = self.ibi_sum // self.ibi_count #ms
                    self.bpm = 60000 // self.avg_ibi
    
            # Updating the previous peak
            self.prev_peak = cur_peak

                
    # Scale the filtered signal for plotting        
    def scale(self, signal):
        # Scaling the signal
        tiny_signal = (signal - self.signalProcessor.m0) * 0.02
        scaled = tiny_signal + 26
        if scaled > 40:
            scaled = 40
        if scaled < 0:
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
        # Variable for display
        time_left = 30
        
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
                
            
                # filtered signal    
                filtered = self.signalProcessor.average(sample)
                # Calculate treshold, based on middle point of signal
                self.signalProcessor.follow_middle(filtered)
                self.peakDetector.update_min(filtered)
                self.peakDetector.update_max(filtered, self.sample_count)
                if self.sample_count % 500 == 0:
                    self.peakDetector.calc_th(self.signalProcessor.m0)
                
                # Detecting peaks after 1 second of data has passed.
                # Treshold is stable
                if self.sample_count >= 250:
                    self.cur_peak = self.peakDetector.detect_peak(filtered, self.sample_count, self.led)
                
                if self.cur_peak > 0:
                    self.calc_hr(self.cur_peak)
                
                # Update the led every 60 ms, to only show peaks
                self.led.update()
                if self.sample_count % 6 == 0: # Updating framebuffer every 6 samples
                    scaled_sig = self.scale(filtered)
                    self.plot_hr(scaled_sig)
                    
                # Updating oled once per second 
                if self.sample_count % 50 == 0:
                    self.update_oled = True
                    time_left -= 1
                    gc.collect() # Collecting garbage just tot be sure
                    
            # Updating HR, counter and oled
            if self.update_oled:
                self.oled.fill_rect(0, 0, 128, 16, 0)
                self.oled.text(f"HR:{self.bpm:.0f}", 0, 0, 1)
                self.oled.text(f"left:{time_left}s", 65, 0, 1)
                self.oled.blit(self.framebuffer, 0, 16)
                self.oled.show()
                self.update_oled = False
            
                    
            
oled = OledDisplay().oled

Measurement(oled).measure()