from lib.KNOB import knob
from lib.MENU import menu_loader

Knob = knob(10, 11, 12)
menu = menu_loader(14, 15)

selected = 0

menus = ["MEASURE", "HISTORY", "SETTINGS", "SHUT DOWN"]

menu.draw_menus(menus, selected)

while True:
    x = Knob.rot_dir_MStep(5)
    if (x):
        if (x == -1 and selected < 3):
            selected += 1
        elif (x == 1 and selected > 0):
            selected -= 1
        menu.draw_menus(menus, selected)