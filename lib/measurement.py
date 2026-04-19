import micropython
micropython.alloc_emergency_exception_buf(200)

from fifo import Fifo
import time, framebuf
from machine import Pin, ADC, I2C
from ssd1306 import SSD1306_I2C
from piotimer import Piotimer
import gc
gc.collect()
start_ram = gc.mem_alloc()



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
        
        
        
class Measurement:
    def __init__(self):

        # Necessary oled abilities
        self.oled_unit = OledDisplay()
        self.oled = self.oled_unit.oled
        # Framebuffer size x = 128, y = 48
        self.framebuffer = framebuf.FrameBuffer(bytearray(128* 48 // 8), 128, 48, framebuf.MONO_VLSB, 128)
        self.x = 1
        self.prev_x = 0
        self.prev_y = 48
        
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
        
        
        # Variables for sma
        self.avg_buf = []
        self.avg_window = 10
        
    
    # SMA, moving average filter
    def average(self, sample):
        self.avg_buf.append(sample)
        if len(self.avg_buf) >= self.avg_window:
            self.avg_buf.pop(0)
    
        return sum(self.avg_buf) / len(self.avg_buf)
    
    
    # For plotting HR on the OLED
    def plot_hr(self, scaled_signal):
        print(scaled_signal)
        print(type(scaled_signal), type(self.prev_x), type(self.prev_y), type(self.x))

        self.framebuffer.line(self.prev_x, self.prev_y,self.x, (48 - scaled_signal), 1)
        self.prev_x = self.x
        self.prev_y = 48 - scaled_signal
        self.x += 1
        if self.x >= 127:
            self.x = 0
            self.prev_x = 0
            self.framebuffer.fill(0)

        
        
    # FIXED: Shorter treshold, reseting the buffer delays the beat detection too much        
    # Calculating the treshold and setting min/max values    
    def calc_th(self, sample):
        self.buffer.append(sample)
        # Calculating the treshold every second of data
        if len(self.buffer) >= 250:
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
        # When sample is above high treshold
        if sample > self.th_high and not self.above:
            self.above = True
            self.start_time = self.sample_count
            self.first_pass = False
       
        # When the sample goes below treshold, the peak is in between
        if sample < self.th_high and not self.first_pass and self.above:
            self.end_time = self.sample_count
            self.first_pass = True # Passed the high treshold.
           
        # When going below treshold, the peak is recognized as a real peak
        if sample <= self.th_low and self.first_pass and self.above:
            self.above = False
            self.first_pass = False
            if self.sample_count >= self.hr_cooldown:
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
            return 0
        # Relative scaling
        scaled = int(((signal - self.min_val) * 44) // self.height)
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
                
                # Detecting peaks after 2 seconds of data has passed.
                # Treshold is stable
                if self.sample_count >= 500:
                    self.detect_peak(filtered)
                
                self.led.update()
                if self.sample_count % 10 == 0:
                    scaled_sig = self.scale(filtered)
                    self.plot_hr(scaled_sig)
                    self.oled.blit(self.framebuffer, 0, 16)
                    self.oled.show()
                
            
            
Measurement().measure()
gc.collect()
end_ram = gc.mem_alloc()
print(end_ram - start_ram)
print(gc.mem_free())

