# ButterWorth based 2nd order bandpass filter
# Check butterworth settings for more in depth details and magic behind math
# Direct Form Transposed II

class Bandpass:
    def __init__(self):
        # Filter coefficients
        self.b0 = 0.06584667
        self.b1 = 0
        self.b2 = -0.06584667
        self.a1 = -1.86688836
        self.a2 = 0.86830667
        
        # Keeping track of the previous calculations
        self.s1 = 0
        self.s2 = 0
        
    # Using the difference equation
    # x = signal, 
    def process(self, x):
        y = (self.b0 * x) + self.s1
        self.s1 = (self.b1 * x) - (self.a1 * y) + self.s2
        self.s2 = (self.b2 * x) - (self.a2*y)
        return y
        