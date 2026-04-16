from machine import Pin, I2C
import ssd1306

class menu_loader:
    def __init__(self, SDAPin: int, SCLPin: int):
        """
        """
        self.i2c = I2C(1, sda=Pin(SDAPin), scl=Pin(SCLPin))
        self.display = ssd1306.SSD1306_I2C(128, 64, self.i2c)



    def draw_menus(self, Menus, Selected):
        max_lenght = len(max(Menus, key=len)) * 8
        start = 0
        self.display.fill(0)
        for i in range(len(Menus)):
            if Selected == i:
                self.display.text("<", max_lenght + 8, start + 3, 1)
            self.display.rect(0, start, max_lenght + 6, 13, 1)
            self.display.text(Menus[i], int((max_lenght - (len(Menus[i]) * 8)) / 2) + 3, start + 3, 1)
            start += 15
        self.display.show()

    


    

