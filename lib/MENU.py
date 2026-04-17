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

    


    

