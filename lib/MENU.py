from machine import Pin, I2C
import ssd1306

def menu_MAIN(display):
    selected = 0
    l = ["Measure", "History", "Settings", "Shut Down"]
    max_lenght = len(max(l, key=len)) * 8
    start = 0
    for i in range(len(l)):
        if selected == i:
            pass
        display.rect(0, start, max_lenght + 6, 13, 1)
        display.text(l[i], int((max_lenght - (len(l[i]) * 8)) / 2) + 3, start + 3, 1)
        start += 15
    display.show()
class menu_handler:
    def __init__(self, SDAPin: int, SCLPin: int):
        """
        """
        self.i2c = I2C(1, sda=Pin(SDAPin), scl=Pin(SCLPin))
        self.display = ssd1306.SSD1306_I2C(128, 64, self.i2c)
        self.curMenu = 0

    def load_menu(self, MenuID: int):
        """
        """
        if (MenuID == 1):
            menu_MAIN(self.display)

x = menu_handler(14, 15)
x.load_menu(1)

    

