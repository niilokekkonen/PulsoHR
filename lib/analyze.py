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
        
    
    def calc_rmssd(self):
        pass
    
    def calc_sdnn(self):
        pass
    
ibi_buf = m.ibi_buf
ibi_count = m.ibi_count
bpm = m.bpm
test = Analysis(ibi_buf, ibi_count, bpm)
print(test.bpm)
for i in ibi_buf:
    print(i)