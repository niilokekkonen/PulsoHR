from lib.KNOB import knob
from lib.MENU import menu_loader
from lib.start_measure import StartMeasurement
import time


Knob = knob(10, 11, 12)
menu = menu_loader(14, 15)

measurement_obj = StartMeasurement(Knob, menu.display)

conf_f = open("/config/pulsohr_settings", "rb")
settings = conf_f.read()

print(settings)

theme = (settings[0] & 0x80) >> 7
contrast = settings[1]

print(contrast, theme)

menu.display.invert(theme)

menu.display.contrast(255)

selected = 0
dr = (0, 4)
logo = True

settings_menu = ["<- back", f"theme:  {"dark" if theme == 0 else "light"}", f"contrast: {contrast}"]

main_menu = ["MEASURE", "HISTORY", "SETTINGS", "SHUT DOWN", "Menu_1", "Menu_2", "Menu3", "Menu4"]

current_menu = main_menu

menu.draw_menus(current_menu, selected, dr, logo)

while True:
    x = Knob.rot_dir_MStep(5)
    x_press = Knob.is_pressed()
    if (x):
        if (x == -1 and selected < len(current_menu) - 1):
            selected += 1
            if(selected == dr[1]):
                dr = (dr[0] + 1, dr[1] + 1)
        elif (x == 1 and selected > 0):
            if(selected == dr[0]):
                dr = (dr[0] - 1, dr[1] - 1)
            selected -= 1
        menu.draw_menus(current_menu, selected, dr, logo)
    if (x_press):
        if (selected == 0):
            if (current_menu == settings_menu):
                current_menu = main_menu
                selected = 0
                dr = (0, 4)
                logo = True
                menu.draw_menus(current_menu, selected, dr, logo)                
        if (selected == 2):
            if (current_menu == main_menu):
                current_menu = settings_menu
                selected = 0
                dr = (0, 3)
                logo = False
                menu.draw_menus(current_menu, selected, dr, logo)
            elif (current_menu == settings_menu):
                time.sleep(0.5)
                while True:
                    if (Knob.rot_dir() == -1):
                        contrast -= 10
                    elif (Knob.rot_dir() == 1):
                        contrast += 10
                    menu.display.contrast(contrast)
                    settings_menu[2] = f"contrast: {contrast}"
                    menu.draw_menus(settings_menu, selected, dr, logo)
                    if (Knob.is_pressed()):
                        break
        time.sleep(0.2)