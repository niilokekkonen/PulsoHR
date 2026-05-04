def load():
    conf_f = open("/config/pulsohr_settings", "rb")
    settings = conf_f.read()
    conf_f.close()

    theme = (settings[0] & 0x80) >> 7
    scrolldir = (settings[0] & 0x40) >> 6
    scrollspd = (settings[0] & 0x0F)
    contrast = settings[1]

    return (theme, scrolldir, scrollspd, contrast)

def save(theme, scrolldir, scrollspd, contrast):
    byte0 = (theme << 7) | (scrolldir << 6) | (scrollspd & 0x0F)
    byte1 = contrast & 0xFF
    with open("/config/pulsohr_settings", "wb") as f:
        f.write(bytes([byte0, byte1]))
    