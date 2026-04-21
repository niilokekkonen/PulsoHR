from measurement import Measurement
m = Measurement()
m.measure()

# Class for HRV analysis
class Analysis:
    def __init__(self, ibi_buff, ibi_count, bpm):
        
        # Variables for measured PPI and HR
        self.ibi_buff = ibi_buff
        self.ibi_count = ibi_count
        self.bpm = bpm
        
        # Variables to save analyzed HR
        self.rmssd = 0
        self.sdnn = 0
        self.mean_ppi = 0
        
        
    def mean_ppi(self, ibi_buff:list):
        if len(ibi_buff) < 2:
            return 0
        self.mean_ppi = sum(ibi_buff) / len(ibi_buff)
        return self.mean_ppi
        
    
    def calc_rmssd(self, ibi_buff:list):
        if len(ibi_buff) < 2:
            return 0
        # Squaring the differences
        sum_of_diff = 0
        for i in range(1, len(ibi_buff)):
            sum_of_diff += (ibi_buff[i] - ibi_buff[i-1])**2
        # Mean of the squared differences
        diff_sq_mean = sum_of_diff / len(ibi_buff) - 1
        # root of mean squared differences 
        self.rmssd = diff_sq_mean**0.5
        
    
    def calc_sdnn(self, mean_ppi, ibi_buff):
        variance = sum((x - mean_ppi)**2 for x in ibi_buff) / len(ibi_buff)
        # SDNN Standard Deviation of NN intervals
        self.sdnn = variance**0.5
        return self.sdnn
    
ibi_buf = m.ibi_buf
ibi_count = m.ibi_count
bpm = m.bpm
test = Analysis(ibi_buf, ibi_count, bpm)
print(test.bpm)
for i in ibi_buf:
    print(i)