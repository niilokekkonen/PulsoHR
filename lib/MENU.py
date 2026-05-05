from machine import Pin, I2C
import ssd1306
import framebuf

class menu_loader:
    def __init__(self, SDAPin: int, SCLPin: int):
        """
        """
        self.i2c = I2C(1, sda=Pin(SDAPin), scl=Pin(SCLPin))
        self.display = ssd1306.SSD1306_I2C(128, 64, self.i2c)
        f = open("/bitmap/pulsohr_logo", "rb")        
        self.logo_bin = bytearray(f.read())
        f.close()
        self.logo_buffer = framebuf.FrameBuffer(self.logo_bin, 32, 24, framebuf.MVLSB)
        self.arrow_buffer_down = framebuf.FrameBuffer(bytearray(b"\xC3\x66\x3C\x00\x00\x00\x00\x00"), 8, 8, framebuf.MONO_HLSB)
        self.arrow_buffer_up = framebuf.FrameBuffer(bytearray(b"\x3C\x66\xC3\x00\x00\x00\x00\x00"), 8, 8, framebuf.MONO_HMSB)




    def draw_menus(self, Menus, Selected, DisplayRange, Logo):
        max_lenght = len(max(Menus, key=len)) * 8
        start = 4
        self.display.fill(0)
        if Logo:
            self.display.blit(self.logo_buffer, 95, 0, 0)
        self.display.blit(self.arrow_buffer_up, int((max_lenght - 8)/2), 0, 1 if DisplayRange[0] == 0 else 0)
        for i in range(DisplayRange[0], DisplayRange[1]):
            if Selected == i:
                self.display.text("<", max_lenght + 8, start + 3, 1)
                self.display.fill_rect(0, start, max_lenght + 6, 13, 1)
                self.display.text(Menus[i], int((max_lenght - (len(Menus[i]) * 8)) / 2) + 3, start + 3, 0)
            else:
                self.display.rect(0, start, max_lenght + 6, 13, 1)
                self.display.text(Menus[i], int((max_lenght - (len(Menus[i]) * 8)) / 2) + 3, start + 3, 1)
            start += 14
        self.display.blit(self.arrow_buffer_down, int((max_lenght - 8)/2), start, 1 if DisplayRange[1] == len(Menus) else 0)
        self.display.show()

    def draw_settings_menu(self, Menus, Selected, DisplayRange, Values):
        max_lenght = 114
        start = 4
        self.display.fill(0)
        self.display.blit(self.arrow_buffer_up, int((max_lenght - 8)/2), 0, 1 if DisplayRange[0] == 0 else 0)
        for i in range(DisplayRange[0], DisplayRange[1]):
            if Menus[i][1] == "BUTTON":
                if Selected == i:
                    self.display.text("<", max_lenght + 7, start + 3, 1)
                    self.display.fill_rect(0, start, max_lenght + 6, 13, 1)
                    self.display.text(Menus[i][0], int((max_lenght - (len(Menus[i][0]) * 8)) / 2) + 3, start + 3, 0)
                else:
                    self.display.rect(0, start, max_lenght + 6, 13, 1)
                    self.display.text(Menus[i][0], int((max_lenght - (len(Menus[i][0]) * 8)) / 2) + 3, start + 3, 1)
            elif Menus[i][1] == "BOOL":
                if Selected == i:
                    self.display.text("<", max_lenght + 7, start + 3, 1)
                    self.display.fill_rect(0, start, max_lenght + 6, 13, 1)
                    self.display.text(Menus[i][0], 3, start + 3, 0)
                    self.display.fill_rect(86, start + 1, max_lenght - 81, 11, 0)

                else:
                    self.display.rect(0, start, max_lenght + 6, 13, 1)
                    self.display.text(Menus[i][0], 3, start + 3, 1)
                    self.display.rect(85, start, max_lenght - 79, 13, 1)
                if Values[i]:
                    self.display.fill_rect(94, start + 2, 17, 9, 1)
                    self.display.fill_rect(104, start + 4, 5, 5, 0)
                else:
                    self.display.rect(94, start + 2, 17, 9, 1)
                    self.display.fill_rect(96, start + 4, 5, 5, 1)
            elif Menus[i][1] == "SLIDE_256":
                if Selected == i:
                    self.display.text("<", max_lenght + 7, start + 3, 1)
                    self.display.fill_rect(0, start, max_lenght + 6, 13, 1)
                    self.display.text(Menus[i][0], 3, start + 3, 0)
                    self.display.fill_rect(86, start + 1, max_lenght - 81, 11, 0)
                else:
                    self.display.rect(0, start, max_lenght + 6, 13, 1)
                    self.display.text(Menus[i][0], 3, start + 3, 1)
                    self.display.rect(85, start, max_lenght - 79, 13, 1)
                self.display.rect(92, start + 3, 21, 7, 1)
                self.display.fill_rect(93, start + 4, int(Values[i] / 255 * 19), 5, 1)
                
            elif Menus[i][1] == "SLIDE_16":
                if Selected == i:
                    self.display.text("<", max_lenght + 7, start + 3, 1)
                    self.display.fill_rect(0, start, max_lenght + 6, 13, 1)
                    self.display.text(Menus[i][0], 3, start + 3, 0)
                    self.display.fill_rect(86, start + 1, max_lenght - 81, 11, 0)

                else:
                    self.display.rect(0, start, max_lenght + 6, 13, 1)
                    self.display.text(Menus[i][0], 3, start + 3, 1)
                    self.display.rect(85, start, max_lenght - 79, 13, 1)
                self.display.rect(92, start + 3, 21, 7, 1)
                self.display.fill_rect(93, start + 4, int(Values[i] / 15 * 19), 5, 1)
            start += 14
        self.display.blit(self.arrow_buffer_down, int((max_lenght - 8)/2), start, 1 if DisplayRange[1] == len(Menus) else 0)
        self.display.show()
    
    def draw_slider_menu(self, Name, Value, Type):
        self.display.fill_rect(10, 10, 107, 44, 0)
        self.display.rect(10, 10, 107, 44, 1)
        self.display.text(Name, 15 + int((12 - len(Name)) / 2 * 8) , 15, 1)
        self.display.rect(20, 35, 87, 10, 1)
        self.display.fill_rect(21, 36, int(Value / (255 if Type == "SLIDE_256" else 15) * 85), 8, 1)
        self.display.show()
    
    def list_measurements(self, date, hr,readiness, age, stress, rmssd, pns, sns, sdnn, offsett):
        self.display.fill(0)
        self.display.text(f"Date: {date}", 0, 0 - offsett, 1)
        self.display.text(f"HR: {hr} BPM", 0, 9 - offsett, 1)
        self.display.text(f"Readiness: {readiness}", 0, 18 - offsett, 1)
        self.display.text(f"Age: {age}", 0, 27 - offsett, 1)
        self.display.text(f"Stress: {stress}", 0, 36 - offsett, 1)
        self.display.text(f"RMSSD: {rmssd}", 0, 45 - offsett, 1)
        self.display.text(f"PNS: {pns}", 0, 54 - offsett, 1)
        self.display.text(f"SNS: {sns}", 0, 63 - offsett, 1)
        self.display.text(f"SDNN: {sdnn}", 0, 72 - offsett, 1)
        self.display.show()



    

