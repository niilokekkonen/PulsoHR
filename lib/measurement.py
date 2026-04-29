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
        
        #If not, skip and prevent crashing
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
        self.peak_val = 0
        self.peak_index = 0
        # Variable to check if the signal passes the top line for the first
        self.passed = False
        self.hr_cooldown = 75 # 300ms at 250 Hz, T = 1/250 = 0.004s, 75 * 0.004s = 0.3s = 300ms
        self.prev_sample = 0
        
        # placeholder variables to prevent errors
        # And for threshold calculation
        self.th_high = 0
        self.th_low = 0
        
        self.th_count = 0
        self.temp_min = 65535
        self.temp_max = 0
        


    # Calculates treshold parametrs = middle(m0, filtered sample)     
    def calc_th(self, filtered):
        
        if filtered < self.temp_min:    
            self.temp_min = filtered
        if filtered > self.temp_max:
            self.temp_max = filtered
        self.th_count += 1
        if self.th_count >= 250:
            # Temporary height used for dynamic treshold
            temp_height = self.temp_max - self.temp_min
            m0 = (self.temp_min + self.temp_max) // 2
            high_offset = (temp_height * 4) // 10 # 4/10, = 0.4, 40%
            low_offset = (-temp_height) * 15 // 100 # 15/100 = 0.15 15% 
            # Threshold = middle + high/low offset
            self.th_high = m0 + high_offset
            self.th_low = m0 + low_offset
            # Reset height for new round
            self.temp_min = 65535
            self.temp_max = 0
            self.th_count = 0

    
    def detect_peak(self, sample, sample_count, led_obj):
        found_now = 0
    
        # Signal rises above high threshold
        if self.prev_val < self.th_high and sample >= self.th_high:
            if (sample_count - self.prev_sample) > self.hr_cooldown:
                self.above = True
                self.peak_val = sample # Temporary max sample
                self.peak_index = sample_count

        # finding the maximum value while above
        if self.above:
            if sample > self.peak_val:
                self.peak_val = sample
                self.peak_index = sample_count

            # Signal goes below low threshold, proving that the peak is real
            if sample <= self.th_low:
                self.peakIndex = self.peak_index
                led_obj.blinky()
                found_now = self.peak_index # Returning peak
                self.prev_sample = self.peak_index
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
        
        # Initializing ibi_buffer
        self.ibi_buff = []
        self.ibi_count = 0
        self.ibi_index = 0
        self.ibi_in_ms = 0
        self.ibi_sum = 0
        
        # Placeholders
        self.bpm = 0
        self.avg_ibi = 0
        self.sample_count = 0
        self.prev_peak = 0
        self.cur_peak = 0
        self.prev_ibi = 0
        
        
    # For plotting HR on the OLED
    # Updates framebuffer
    def plot_hr(self, scaled_signal):
        # Scrolling to the left
        self.framebuffer.scroll(-1, 0)
        # Refreshing 'ghost' data with a straight line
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
                
                if self.prev_ibi == 0:
                    self.prev_ibi = self.ibi_in_ms
                lower_th = (self.prev_ibi * 8) // 10
                upper_th = (self.prev_ibi * 12) // 10
                
                if lower_th <= self.ibi_in_ms <= upper_th:
                    self.ibi_buff.append(self.ibi_in_ms)
                    self.ibi_sum += self.ibi_in_ms
                    self.ibi_count += 1
                    # Keeping the last 10 samples,
                    if self.ibi_count > 30:
                        ibi_index = len(self.ibi_buff) - 31
                        self.ibi_sum -= self.ibi_buff[ibi_index]
                        self.ibi_count = 30
                    # preventing division by zero
                    if self.ibi_count > 0:
                        # ibi & BPM
                        self.avg_ibi = self.ibi_sum // self.ibi_count #ms
                        self.bpm = 60000 // self.avg_ibi
                self.prev_ibi = self.ibi_in_ms
        
            # Updating the previous peak
            self.prev_peak = cur_peak

                
    # Scale the filtered signal for plotting        
    def scale(self, signal, max_height=44):
        # Scaling the signal
        tiny_signal = (signal - self.signalProcessor.m0) // 40
        scaled = tiny_signal + 24
        if scaled > max_height:
            scaled = max_height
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
        # 30 secs * 250 1/s(Hz) = 7500 samples, in 30 seconds
        time_left = 30
        countdown = 30 * 250
        while True:
            
            # If 7500 samples have been passed, 30 seconds of measurement is complete
            if self.sample_count >= countdown:
                print(f"Measurement complete")
                self.timer.deinit()
                self.led.off()
                #gc.collect()
                break
            
            # Reading fifo when it's not empty
            while not self.sensor.samples.empty():
                
                sample = self.sensor.samples.get()
                self.sample_count += 1
                
            
                # filtered signal    
                filtered = self.signalProcessor.average(sample)
                self.signalProcessor.follow_middle(filtered)
                # Threshold calculation
                self.peakDetector.calc_th(filtered)
                
                # Detecting peaks after 1 second of data has passed.
                # Treshold is stable
                if self.sample_count >= 250:
                    self.cur_peak = self.peakDetector.detect_peak(filtered, self.sample_count, self.led)
                    
                # Checking that the current peak is not zero
                if self.cur_peak > 0:
                    self.calc_hr(self.cur_peak)
                
                # Update the led every 6 samples, to only show peaks
                self.led.update()
                if self.sample_count % 6 == 0: # Updating framebuffer every 6 samples
                    scaled_sig = self.scale(filtered)
                    self.plot_hr(scaled_sig)
                    
                # Updating oled once per second 
                if self.sample_count % 250 == 0:
                    self.update_oled = True
                    time_left -= 1
                
            
            # Updating HR, counter and oled
            if self.update_oled:
                self.oled.fill_rect(0, 0, 128, 16, 0)
                self.oled.text(f"HR:{self.bpm:.0f}", 0, 0, 1)
                self.oled.text(f"left:{time_left}s", 65, 0, 1)
                self.oled.blit(self.framebuffer, 0, 16)
                self.oled.show()
                self.update_oled = False