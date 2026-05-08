from lib.KNOB import knob
from lib.MENU import menu_loader
from lib.start_measure import start_measure, StartMeasurement
import time
import lib.ManageConf as MC
from lib.LoadDataFile import LoadDataFile, CreateDataFile, LoadDataFileList
from lib import Kubios_finale as KF
import lib.profiles as Profiles



Knob = knob(10, 11, 12)
menu = menu_loader(14, 15)

profile = Profiles.ProfileApp(menu.display)

selected_user = profile.selected_user

KF.USER = selected_user

KF.connect_wlan()
mqtt_client = KF.connect_mqtt()

(theme, scrolldir, scrollspd, contrast) = MC.load(selected_user)

menu.display.invert(not theme)

menu.display.contrast(255)

selected = 0
dr = (0, 4)
logo = True

settings_menu = [("<- Back", "BUTTON"), ("Dark Mode", "BOOL"), ("Contrast", "SLIDE_256"), ("Scroll SPD", "SLIDE_16"), ("Scroll INV", "BOOL")]

main_menu = ["MEASURE", " HISTORY ", "SETTINGS", "Log Out"]

history_menu = []

current_menu = main_menu

menu.draw_menus(current_menu, selected, dr, logo)

while True:
    mqtt_client.check_msg()
    x = Knob.rot_dir_MStep(16 - scrollspd)
    x_press = Knob.is_pressed()
    if (x):
        Knob.counter = 0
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
        if (current_menu == history_menu):

            if (selected == 0):
                current_menu = main_menu
                selected = 0
                dr = (0, 4)
                logo = True
                menu.draw_menus(current_menu, selected, dr, logo) 
            else:
                offsett = 0
                hr, readiness, age, stress, rmssd, pns, sns, sdnn = LoadDataFile(selected_user, current_menu[selected])
                menu.list_measurements(current_menu[selected], hr, readiness, age, stress, rmssd, pns, sns, sdnn, offsett)
                while (Knob.is_pressed()):
                    None
                while True:
                    if Knob.is_pressed():
                        break
                    knobrot = Knob.rot_dir_MStep(2)
                    if (knobrot):
                        Knob.counter = 0
                        if (knobrot == 1 - (scrolldir * 2) and offsett < 17):
                            offsett += 1
                        elif (knobrot == -1 + (scrolldir * 2) and offsett > 0):
                            offsett -= 1
                        menu.list_measurements(current_menu[selected], hr, readiness, age, stress, rmssd, pns, sns, sdnn, offsett)
                menu.draw_menus(current_menu, selected, dr, logo)
                
                


        elif (selected == 0):
            if (current_menu == settings_menu):

                #EXIT SETTINGS

                MC.save(theme, scrolldir, scrollspd, contrast, selected_user)
                current_menu = main_menu
                selected = 0
                dr = (0, 4)
                logo = True
                menu.draw_menus(current_menu, selected, dr, logo) 
                
            elif (current_menu == main_menu):

                #START MEASURE

                while(Knob.is_pressed()):
                    None
                measurement_data = start_measure(menu.display, Knob)
                 if measurement_data != 0:
                    KF.send_kubios_request(
                        mqtt_client,
                        measurement_data["data"]
                    )

                    while KF.kubios_data is None:
                        mqtt_client.check_msg()
                        time.sleep(0.1)

                    KF.save_if_ready()

                while(not Knob.is_pressed()):
                    None
                menu.draw_menus(current_menu, selected, dr, logo) 

        if (selected == 1):
            if (current_menu == settings_menu):
                theme = not theme
                menu.display.invert(not theme)
                menu.draw_settings_menu(current_menu, selected, dr, [0, theme, contrast, scrollspd, scrolldir])  

            elif (current_menu == main_menu):
                history_menu = LoadDataFileList(selected_user)
                current_menu = history_menu
                logo = False
                if len(history_menu) < 4:
                    dr = (0, len(history_menu))
                else:
                    dr = (0, 4)
                selected = 0
                menu.draw_menus(current_menu, selected, dr, logo)
                while (Knob.is_pressed()): 
                    None


                             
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

            elif (current_menu == main_menu):
                while (Knob.is_pressed()):
                    None
                profile.run()
                selected_user = profile.selected_user
                (theme, scrolldir, scrollspd, contrast) = MC.load(selected_user)
                menu.display.invert(not theme)

                menu.display.contrast(255)

                menu.draw_menus(current_menu, selected, dr, logo) 


        if (selected == 4):
            if (current_menu == settings_menu):
                scrolldir = not scrolldir
                menu.draw_settings_menu(current_menu, selected, dr, [0, theme, contrast, scrollspd, scrolldir])                 

        while(Knob.is_pressed()):
            None
        