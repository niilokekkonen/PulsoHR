from KNOB import knob
from machine import Pin, I2C
import ssd1306

Knob = knob(10, 11, 12)


"""
ascii_letters = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ'
ascii_lowercase = 'abcdefghijklmnopqrstuvwxyz'
ascii_uppercase = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
digits = '0123456789'
hexdigits = '0123456789abcdefABCDEF'
octdigits = '01234567'
printable = '0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ!"#$%&\'()*+,-./:;<=>?@[\\]^_`{|}~ \t\n\r\x0b\x0c'
punctuation = '!"#$%&\'()*+,-./:;<=>?@[\\]^_`{|}~'
whitespace = ' \t\n\r\x0b\x0c'
"""

printable = [abcdefghijklmnopqrstuvwxyz0123456789]

punctuation = [ABCDEFGHIJKLMNOPQRSTUVWXYZ!"#$%&\'()*+,-./:;<=>?@[\\]^_`{|}~]

class typeknob:
    def __init__(self, SDA_PIN, SCL_PIN):
        self.i2c = I2C(1, sda=Pin(SDA_PIN), scl=Pin(SCL_PIN))
        self.display = ssd1306.SSD1306_I2C(128, 64, self.i2c)

        self.display.text("printable text", 0, 0)
        self.display.show()
    

    def kirjain(self):
        pass

x = typeknob(14, 15)
x.kirjain()

'''
to-do
tee lista kijraimista, mieti mitä kirjaimia, numeroita ja merkkejä tarvitsen näytölle, a-z, A-Z, 0-9, välilyönti,ja esim. piste, kysymysmerkki
toiminto jolla voin mennä edestakaisin listassa
miten pyykiä kirjaimia? ensimmäisestä kirjaimesta eli a:sta vasemmalle on backspace pyyhkiminen
miten vaihtaa iso ja pieni kirjain? Esim. pidä pohjassa 2s. Tai capslock nappi vaan rullan kirjainten seassa niinkuin pleikkarissa. Tai samanalienn kuin backspace mietin tähän :D
'''  


