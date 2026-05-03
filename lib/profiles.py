from KNOB import knob
from machine import Pin, I2C
import ssd1306
import time

## program has a fault that you can save profiles without a name, which displays as an empty line when selecting a profile

PROFILE_FIELDS = ["Name", "Age"]
PROFILES_FILE  = "profiles.dat"
NAME_CHARS     = ["OK", "DEL"] + list("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ") # seperate list for keyboard in name when creating a profile. typing starts on ok because "ok, "del" are first here
AGE_CHARS      = ["OK", "DEL"] + list("0123456789") # seperate list for keyboard in age when creating a profile. typing starts on "ok" because "ok, "del" are first here
LONG_PRESS_MS  = 800
DEBOUNCE_MS    = 20

## loads profiles from profiles file. returns empty if file doesn't exist yet

def load_profiles():
    profiles = []
    try:
        with open(PROFILES_FILE) as file:
            for line in file:
                values = line.strip().split("|")
                profiles.append(dict(zip(PROFILE_FIELDS, values)))
    except OSError: # checks if file exists
        pass
    return profiles

## saves all profiles to profiles file. one profile per line which contains of name and age fields seperated by line "|"

def save_profiles(profiles):
    with open(PROFILES_FILE, "w") as file:
        for p in profiles:
            file.write("|".join(p.get(k, "") for k in PROFILE_FIELDS) + "\n")

## sets up the display, knob, and loads any saved profiles, then starts the UI loop

class ProfileApp:
    def __init__(self):
        i2c            = I2C(1, sda=Pin(14), scl=Pin(15))
        self.display   = ssd1306.SSD1306_I2C(128, 64, i2c)
        self.knob      = knob(10, 11, 12)
        self.btn_down  = False
        self.btn_time  = 0
        self.profiles  = load_profiles()
        self.run()

## clears the screen, writes the title text, and draws a horizontal line below the title text

    def draw_header(self, title):
        self.display.fill(0)
        self.display.text(title[:16], 0, 0)
        self.display.hline(0, 10, 128, 1)

## sends whatever is drawn on the oled display

    def show(self):
        self.display.show()

## draws a horizontal line and hint text under it at the bottom of the screen

    def footer(self, text):
        self.display.hline(0, 44, 128, 1)
        self.display.text(text[:16], 0, 52)

## figures out if presses are short or long button presses. waits for release before deciding which one it is, so it doesn't trigger twice

    def check_button(self):
        pressed = self.knob.is_pressed()
        now = time.ticks_ms()
        if pressed and not self.btn_down:
            self.btn_down = True
            self.btn_time = now
        elif not pressed and self.btn_down: # 
            self.btn_down = False
            held = time.ticks_diff(now, self.btn_time)
            if held >= LONG_PRESS_MS:
                return "long"
            if held >= DEBOUNCE_MS:
                return "short"
        return None

## waits until the button isn't being pressed anymore, then gives it a moment to settle

    def wait_release(self):
        while self.knob.is_pressed():
            time.sleep_ms(10)
        time.sleep_ms(200)

## blocks until a full press-and-release cycle completes. uses raw knob reads to avoid corrupting check_button state

    def wait_press(self):
        self.wait_release() # start from unpressed
        while not self.knob.is_pressed():
            time.sleep_ms(10) # wait for press
        while self.knob.is_pressed():
            time.sleep_ms(10) # wait for release
        time.sleep_ms(DEBOUNCE_MS)  # button calm down, reset bro

## scrollable selection menu. returns the selected index on short press, cancel on long press (-1)

    def menu(self, title, items):
        sel = 0
        last_sel = -1
        while True:
            d = self.knob.rot_dir_MStep(2)
            if d != 0:
                sel = (sel + d) % len(items)
            if sel != last_sel:
                last_sel = sel
                self.draw_header(title)
                for i in range(4):
                    item_index = sel - 2 + i # center the selected item, show 2 above and 1 below
                    if 0 <= item_index < len(items):
                        self.display.text((">" if item_index == sel else " ") + items[item_index][:14], 0, 13 + i * 12)
                self.show()
            action = self.check_button()
            if action == "short":
                return sel
            if action == "long":
                return -1
            time.sleep_ms(5)

## character wheel input for a single field. returns the typed string, or none if cancelled

    def type_field(self, prompt, chars):
        text = []
        sel  = 0
        needs_redraw = True
        while True:
            d = self.knob.rot_dir_MStep(2)
            if d != 0:
                sel = (sel + d) % len(chars)
                needs_redraw = True
            if needs_redraw:
                needs_redraw = False
                self.draw_header(prompt[:16])
                typed = "".join(text)[-15:] or "_" # if typing field empty, it shows "_". makes it easier to understand to start typing :D
                self.display.text(typed, 0, 14)
                self.display.hline(0, 24, 128, 1)
                slot_w = 25 # 5 slots * 25px = 125px, fits 128px display with a little margin
                for i, offset in enumerate(range(-2, 3)): # show selected +/-2 neighbours
                    ch = chars[(sel + offset) % len(chars)]
                    x  = i * slot_w + (slot_w - len(ch) * 8) // 2
                    if offset == 0:
                        self.display.rect(i * slot_w, 28, slot_w - 1, 14, 1)
                    self.display.text(ch[:3], x, 30)
                self.footer("Long=cancel")
                self.show()
            action = self.check_button()
            if action == "short":
                ch = chars[sel]
                if ch == "DEL":
                    if text: text.pop()
                elif ch == "OK":
                    return "".join(text)
                elif len(text) < 15: # caps characters to max 15, just like screen length
                    text.append(ch)
                needs_redraw = True
            if action == "long":
                return None
            time.sleep_ms(5)

## displays all fields of a profile, scrollable with the knob. any press returns to the menu

    def view_profile(self, profile):
        fields = list(profile.items())
        sel = 0
        while True:
            self.draw_header("Profile")
            for i in range(4):
                field_index = sel + i
                if field_index < len(fields):
                    field_name, field_value = fields[field_index]
                    self.display.text((field_name + ":" + field_value)[:16], 0, 13 + i * 12) # :16 means character max length because screen width 128/8=16. 0 means x edge of the screen. 13 + i * 12 y position for rows
            self.footer("Short=menu")
            self.show()
            delta = self.knob.rot_dir_MStep(2)
            sel = max(0, min(sel + delta, max(0, len(fields) - 4))) # clamp so last row stays visible
            if self.check_button() in ("short", "long"):
                self.wait_release()
                return
            time.sleep_ms(5)

## walks through each profile creation field one by one, then asks to save or discard

    def create_profile(self):
        profile = {}
        for field in PROFILE_FIELDS:
            self.wait_release()
            chars = AGE_CHARS if field == "Age" else NAME_CHARS # comment here? defining character seperation for name and age menus
            value = self.type_field(field, chars)
            if value is None:
                self.wait_release()
                return
            profile[field] = value
        self.draw_header("Save profile?") # top row "title"
        self.display.text(profile.get("Name", "")[:16], 0, 14)
        self.display.text("Short=save", 0, 30)
        self.display.text("Long=discard", 0, 42)
        self.show()
        while True:
            action = self.check_button()
            if action == "short":
                self.profiles.append(profile)
                save_profiles(self.profiles)
                self.draw_header("Profile saved!") # top row "title"
                self.display.text("Short=menu", 0, 20)
                self.show()
                self.wait_press()
                return
            if action == "long":
                self.wait_release()
                return
            time.sleep_ms(5)
## asks for confirmation and then removes the profile from the list and saves to pico

    def delete_profile(self, profile_index):
        self.draw_header("Delete?")
        self.display.text(self.profiles[profile_index].get("Name", "")[:16], 0, 14)
        self.display.text("Short=yes", 0, 30)
        self.display.text("Long=no", 0, 42)
        self.show()
        while True:
            action = self.check_button()
            if action == "short":
                self.profiles.pop(profile_index)
                save_profiles(self.profiles)
                return
            if action == "long":
                self.wait_release()
                return
            time.sleep_ms(5)

## main loop. shows the profile list, routes to view, delete, or create based on selection

    def run(self):
        while True:
            names  = [p.get("Name", "Profile " + str(i)) for i, p in enumerate(self.profiles)]
            choice = self.menu("Profiles", names + ["+ New profile"])
            if choice == len(self.profiles):
                self.create_profile()
            elif choice >= 0:
                sub = self.menu(self.profiles[choice].get("Name", "Profile"), ["View", "Delete"])
                if sub == 0:
                    self.view_profile(self.profiles[choice])
                elif sub == 1:
                    self.delete_profile(choice)

## starts the app

ProfileApp()