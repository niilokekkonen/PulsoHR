from lib.KNOB import knob
from lib.MENU import menu_loader
from lib.start_measure import StartMeasurement
import time


Knob = knob(10, 11, 12)
menu = menu_loader(14, 15)

measurement_obj = StartMeasurement(Knob, menu.display)

conf_f = open("/config/pulsohr_settings", "rb")
settings = conf_f.read()
conf_f.close()

theme = (settings[0] & 0x80) >> 7
scrolldir = (settings[0] & 0x40) >> 6
scrollspd = (settings[0] & 0x0F)
contrast = settings[1]

menu.display.invert(not theme)

menu.display.contrast(255)

selected = 0
dr = (0, 4)
logo = True

settings_menu = [("<- Back", "BUTTON"), ("Dark Mode", "BOOL"), ("Contrast", "SLIDE_256"), ("Scroll SPD", "SLIDE_16"), ("Scroll INV", "BOOL")]

main_menu = ["MEASURE", "HISTORY", "SETTINGS", "SHUT DOWN"]

current_menu = main_menu

menu.draw_menus(current_menu, selected, dr, logo)

while True:
    x = Knob.rot_dir_MStep(16 - scrollspd)
    x_press = Knob.is_pressed()
    if (x):
        if (x == 1 - (scrolldir * 2) and selected < len(current_menu) - 1):
            selected += 1
            if(selected == dr[1]):
                dr = (dr[0] + 1, dr[1] + 1)
        elif (x == -1 + (scrolldir * 2) and selected > 0):
            if(selected == dr[0]):
                dr = (dr[0] - 1, dr[1] - 1)
            selected -= 1

        if (current_menu == settings_menu):
            menu.draw_settings_menu(settings_menu, selected, dr, [0, theme, contrast, scrollspd, scrolldir])
        else:
            menu.draw_menus(current_menu, selected, dr, logo)


    if (x_press):
        if (selected == 0):
            if (current_menu == settings_menu):
                byte0 = (theme << 7) | (scrolldir << 6) | (scrollspd & 0x0F)
                byte1 = contrast & 0xFF
                with open("/config/pulsohr_settings", "wb") as f:
                    f.write(bytes([byte0, byte1]))
                current_menu = main_menu
                selected = 0
                dr = (0, 4)
                logo = True
                menu.draw_menus(current_menu, selected, dr, logo)   

        if (selected == 1):
            if (current_menu == settings_menu):
                theme = not theme
                menu.display.invert(not theme)
                menu.draw_settings_menu(current_menu, selected, dr, [0, theme, contrast, scrollspd, scrolldir])  
                             
        if (selected == 2):
            if (current_menu == main_menu):
                current_menu = settings_menu
                selected = 0
                dr = (0, 4)
                logo = False
                menu.draw_settings_menu(current_menu, selected, dr, [0, theme, contrast, scrollspd, scrolldir])
            elif (current_menu == settings_menu):
                menu.draw_slider_menu("Contrast", contrast, "SLIDE_256")
                while(Knob.is_pressed()):
                    None
                while(not Knob.is_pressed()):
                    rot = Knob.rot_dir_MStep(2)
                    if (rot == 1 and contrast < 255):
                        contrast += 5
                        menu.display.contrast(contrast)
                        menu.draw_slider_menu("Contrast", contrast, "SLIDE_256")
                    elif (rot == -1 and contrast > 0):
                        contrast -= 5
                        menu.display.contrast(contrast)
                        menu.draw_slider_menu("Contrast", contrast, "SLIDE_256")
                menu.draw_settings_menu(current_menu, selected, dr, [0, theme, contrast, scrollspd, scrolldir])

        if (selected == 3):
            if (current_menu == settings_menu):
                menu.draw_slider_menu("Scroll Speed", scrollspd, "SLIDE_16")
                while(Knob.is_pressed()):
                    None
                while(not Knob.is_pressed()):
                    rot = Knob.rot_dir_MStep(4)
                    if (rot == 1 and scrollspd < 15):
                        scrollspd += 1
                        menu.draw_slider_menu("Scroll Speed", scrollspd, "SLIDE_16")
                    elif (rot == -1 and scrollspd > 1):
                        scrollspd -= 1
                        menu.draw_slider_menu("Scroll Speed", scrollspd, "SLIDE_16")
                menu.draw_settings_menu(current_menu, selected, dr, [0, theme, contrast, scrollspd, scrolldir])                        

        if (selected == 4):
            if (current_menu == settings_menu):
                scrolldir = not scrolldir
                menu.draw_settings_menu(current_menu, selected, dr, [0, theme, contrast, scrollspd, scrolldir])                 

        while(Knob.is_pressed()):
            None
        