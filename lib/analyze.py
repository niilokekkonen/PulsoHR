from measurement import Measurement, OledDisplay

# Class for HRV analysis
class Analysis:
    def __init__(self, ibi_buff, ibi_count, bpm, mean_ppi):
        
        # Variables for measured PPI and HR
        self.ibi_buff = ibi_buff
        self.ibi_count = ibi_count
        self.bpm = bpm # Mean bpm, calculated from mean_ppi
        self.mean_ppi = mean_ppi

        # Variables to save analyzed HR
        self.rmssd = 0
        self.sdnn = 0
        
        
    # Uses ibi buffer (list) to calculate rmssd
    def calc_rmssd(self):
        if self.ibi_count < 2:
            return 0
        # Squaring the differences
        sum_of_diff = 0
        for i in range(1, self.ibi_count):
            sum_of_diff += (self.ibi_buff[i] - self.ibi_buff[i-1])**2
            
        if (self.ibi_count - 1) == 0:
            return 0
        else:
            # Mean of the squared differences
            diff_sq_mean = sum_of_diff // (self.ibi_count - 1)
            # root of mean squared differences 
            self.rmssd = int(diff_sq_mean**0.5)
            return self.rmssd
        
   
    def calc_sdnn(self):
        squared_sum = 0
        for x in range(self.ibi_count):
            x = self.ibi_buff[x]
            squared_sum += (x - self.mean_ppi)**2
        # Divided variance
        if (self.ibi_count - 1) == 0:
            return 0
        else:
            variance = squared_sum // (self.ibi_count - 1)
                   
            # SDNN Standard Deviation of NN intervals
            self.sdnn = int(variance**0.5)
            return self.sdnn




""" FOR SAFE KEEPING
oled = OledDisplay().oled
m = Measurement(oled)
m.measure()

ibi_buf = m.ibi_buf
ibi_count = m.ibi_count
bpm = m.bpm
mean_ibi = m.avg_ibi
print(mean_ibi)
test = Analysis(ibi_buf, ibi_count, bpm, mean_ibi)
print(test.calc_rmssd())
print(test.calc_sdnn())
"""

