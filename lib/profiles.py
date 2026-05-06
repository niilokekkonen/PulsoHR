from KNOB import knob
from machine import Pin, I2C
import ssd1306
import time
import os

### Further development ideas:
### Show which profile is currently active

## known issue: profiles can be saved without a name, which shows as a blank line in the profile selection menu

## root folder for user profile folders will be created
USERS_DIRECTORY = "users"

## characters available when typing. OK confirms input, DEL removes last
## scrolling starts on OK because it is the first entry in the list.
NAME_CHARACTERS = ["OK", "DEL"] + list("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ")

## How long the button must be held in milliseconds before it counts as a long press
LONG_PRESS_MS = 800

## minimum hold time for a press to be registered
## reduces miss clicks
DEBOUNCE_MS = 20


## scans the users directory and returns a list of profile dictionaries, one per user folder found.
## each profile contains only the username read from the folder name.
## returns an empty list if the users directory does not exist yet

def load_all_profiles():
    profile_list = []
    try:
        for folder_name in os.listdir(USERS_DIRECTORY):
            profile_list.append({"Name": folder_name})
    except OSError:
        pass  ## The users directory does not exist yet, so return an empty list
    return profile_list


## creates the folder structure for profiles: users/, users/<username>/, and users/<username>/config/
## no files are written — the folder structure itself represents the profile.
## each level is created separately since MicroPython can only create one folder at a time.

def save_single_profile(username):
    user_folder = USERS_DIRECTORY + "/" + username
    config_folder = user_folder + "/conf"
    config_file = config_folder + "/pulsohr_settings"
    try:
        os.mkdir(USERS_DIRECTORY)
    except OSError:
        pass  ## directory already exists, no action needed
    try:
        os.mkdir(user_folder)
    except OSError:
        pass  ## directory already exists, no action needed
    try:
        os.mkdir(config_folder)
    except OSError:
        pass  ## directory already exists, no action needed
    with open(config_file, "wb") as f:
        f.write(bytearray(b"\x85\xFF"))
        

## removes the config folder and then the user folder
## each level must be removed separately since MicroPython can only delete empty directories
## called when the user confirms deletion of a profile

def delete_profile_from_disk(username):
    config_folder   = USERS_DIRECTORY + "/" + username + "/config"
    user_folder     = USERS_DIRECTORY + "/" + username
    try:
        os.rmdir(config_folder)
    except OSError:
        pass  ## Config folder was already missing or could not be removed
    try:
        os.rmdir(user_folder)
    except OSError:
        pass  ## User folder was already missing or could not be removed


## Sets up the OLED display and rotary knob, loads any previously saved profiles,
## and immediately starts the main UI loop.

class ProfileApp:
    def __init__(self):
        i2c_bus                 = I2C(1, sda=Pin(14), scl=Pin(15))
        self.display            = ssd1306.SSD1306_I2C(128, 64, i2c_bus)
        self.knob               = knob(10, 11, 12)
        self.button_is_held     = False   ## Tracks whether the button is currently being held down
        self.button_press_time  = 0       ## Stores the millisecond timestamp when the button was first pressed
        self.profiles           = load_all_profiles()
        self.run()


    ## Clears the entire screen, draws the title text on the top row,
    ## and draws a horizontal divider line beneath it

    def draw_header(self, title_text):
        self.display.fill(0)
        self.display.text(title_text[:16], 0, 0)
        self.display.hline(0, 10, 128, 1)


    ## Pushes everything currently drawn in the buffer onto the physical OLED screen

    def push_display(self):
        self.display.show()


    ## Draws a horizontal divider line near the bottom of the screen and places
    ## a short hint message beneath it for the user

    def draw_footer(self, hint_text):
        self.display.hline(0, 44, 128, 1)
        self.display.text(hint_text[:16], 0, 52)


    ## Reads the button state on every call to determine whether a short or long press occurred.
    ## Waits for the button to be released before returning a result, so the same press
    ## cannot trigger more than once. Returns "short", "long", or None.

    def check_button(self):
        button_currently_pressed = self.knob.is_pressed()
        current_time = time.ticks_ms()
        if button_currently_pressed and not self.button_is_held:
            ## Button just went down — record the time
            self.button_is_held    = True
            self.button_press_time = current_time
        elif not button_currently_pressed and self.button_is_held:
            ## Button was just released — measure how long it was held
            self.button_is_held = False
            held_duration = time.ticks_diff(current_time, self.button_press_time)
            if held_duration >= LONG_PRESS_MS:
                return "long"
            if held_duration >= DEBOUNCE_MS:
                return "short"
        return None


    ## Waits in a loop until the button is no longer being pressed,
    ## then pauses briefly to let the signal settle before continuing

    def wait_for_button_release(self):
        while self.knob.is_pressed():
            time.sleep_ms(10)
        time.sleep_ms(DEBOUNCE_MS)


    ## Blocks until a complete press-and-release cycle has been observed.
    ## First confirms the button is not already held, then waits for a press,
    ## then waits for the release. Uses direct knob reads to avoid interfering
    ## with the state tracked by check_button.

    def wait_for_full_button_press(self):
        self.wait_for_button_release()          ## Make sure button starts in the released state
        while not self.knob.is_pressed():
            time.sleep_ms(10)                   ## Wait until the button goes down
        while self.knob.is_pressed():
            time.sleep_ms(10)                   ## Wait until the button comes back up
        time.sleep_ms(DEBOUNCE_MS)              ## Brief pause to let the signal settle


    ## Shows a scrollable list of items with a title header.
    ## The currently selected item is centred on screen with a ">" marker.
    ## Turning the knob moves the selection up or down.
    ## A short press confirms the selection and returns its index.
    ## A long press cancels and returns -1.

    def show_menu(self, title_text, item_list):
        selected_index      = 0
        last_drawn_index    = -1
        while True:
            rotation_direction = self.knob.rot_dir_MStep(5)
            if rotation_direction != 0:
                selected_index = max(0, min(len(item_list) - 1, selected_index + rotation_direction))
            if selected_index != last_drawn_index:
                last_drawn_index = selected_index
                self.draw_header(title_text)
                for row_offset in range(4):
                    ## Centre the selected item by showing two rows above and one below it
                    item_index = selected_index - 2 + row_offset
                    if 0 <= item_index < len(item_list):
                        cursor_marker = ">" if item_index == selected_index else " "
                        self.display.text(cursor_marker + item_list[item_index][:14], 0, 13 + row_offset * 12)
                self.push_display()
            button_action = self.check_button()
            if button_action == "short":
                return selected_index
            if button_action == "long":
                return -1
            time.sleep_ms(5)


    ## Shows a character wheel for entering a username.
    ## The wheel displays five characters at a time with the selected character highlighted in a box.
    ## OK confirms and returns the typed string. DEL removes the last character.
    ## A long press cancels and returns None.

    def type_text_field(self, prompt_text):
        typed_characters    = []
        selected_char_index = 0
        needs_redraw        = True
        while True:
            rotation_direction = self.knob.rot_dir_MStep(5)
            if rotation_direction != 0:
                selected_char_index = (selected_char_index + rotation_direction) % len(NAME_CHARACTERS)
                needs_redraw = True
            if needs_redraw:
                needs_redraw = False
                self.draw_header(prompt_text[:16])
                ## Show the typed text, or an underscore placeholder if nothing has been typed yet
                display_text = "".join(typed_characters)[-15:] or "_"
                self.display.text(display_text, 0, 14)
                self.display.hline(0, 24, 128, 1)
                ## Each character slot is 25 pixels wide so five slots fit the 128-pixel display
                slot_width = 25
                for slot_position, wheel_offset in enumerate(range(-2, 3)):
                    ## Wrap the index around the ends of the character list
                    wheel_char  = NAME_CHARACTERS[(selected_char_index + wheel_offset) % len(NAME_CHARACTERS)]
                    ## Centre the character text within its slot
                    char_x      = slot_position * slot_width + (slot_width - len(wheel_char) * 8) // 2
                    if wheel_offset == 0:
                        ## Draw a highlight box around the currently selected character
                        self.display.rect(slot_position * slot_width, 28, slot_width - 1, 14, 1)
                    self.display.text(wheel_char[:3], char_x, 30)
                self.draw_footer("Long=cancel")
                self.push_display()
            button_action = self.check_button()
            if button_action == "short":
                selected_char = NAME_CHARACTERS[selected_char_index]
                if selected_char == "DEL":
                    if typed_characters:
                        typed_characters.pop()
                elif selected_char == "OK":
                    return "".join(typed_characters)
                elif len(typed_characters) < 15:
                    ## Enforce a maximum length of 15 characters to match the screen width
                    typed_characters.append(selected_char)
                needs_redraw = True
            if button_action == "long":
                return None
            time.sleep_ms(5)


    ## Displays the username on screen.
    ## Any button press returns to the previous menu.

    def view_profile(self, profile):
        while True:
            self.draw_header("Profile")
            ## Show the username on the first row below the header
            self.display.text(profile.get("Name", "")[:16], 0, 14)
            self.draw_footer("Short=menu")
            self.push_display()
            if self.check_button() in ("short", "long"):
                self.wait_for_button_release()
                return
            time.sleep_ms(5)


    ## Asks for a username using the character wheel, then shows a YES/NO confirmation screen.
    ## If YES is confirmed, creates the folder structure on disk and adds the profile to memory.
    ## Cancelling during input or choosing NO discards the profile without saving.

    def create_profile(self):
        self.wait_for_button_release()
        entered_username = self.type_text_field("Name")
        if entered_username is None:
            ## User cancelled during name input, discard and return
            self.wait_for_button_release()
            return
        ## Name entered — ask the user whether to save or discard
        selected_option     = 0   ## 0 = YES, 1 = NO
        last_drawn_option   = -1
        while True:
            rotation_direction = self.knob.rot_dir_MStep(5)
            if rotation_direction != 0:
                selected_option = max(0, min(1, selected_option + rotation_direction))
            if selected_option != last_drawn_option:
                last_drawn_option = selected_option
                self.draw_header("Save profile?")
                self.display.text(entered_username[:16], 0, 14)
                ## Draw the YES button on the left side, filled when selected
                if selected_option == 0:
                    self.display.fill_rect(0, 28, 58, 14, 1)
                    self.display.text("YES", 17, 30, 0)
                else:
                    self.display.rect(0, 28, 58, 14, 1)
                    self.display.text("YES", 17, 30, 1)
                ## Draw the NO button on the right side, filled when selected
                if selected_option == 1:
                    self.display.fill_rect(70, 28, 58, 14, 1)
                    self.display.text("NO", 84, 30, 0)
                else:
                    self.display.rect(70, 28, 58, 14, 1)
                    self.display.text("NO", 84, 30, 1)
                self.push_display()
            button_action = self.check_button()
            if button_action == "short":
                if selected_option == 0:
                    ## YES — create the folder structure and add to the in-memory profile list
                    new_profile = {"Name": entered_username}
                    self.profiles.append(new_profile)
                    save_single_profile(entered_username)
                    self.draw_header("Profile saved!")
                    self.display.text(entered_username[:16], 0, 14)
                    self.display.fill_rect(35, 28, 58, 14, 1)
                    self.display.text("OK", 57, 30, 0)
                    self.push_display()
                    self.wait_for_full_button_press()
                else:
                    ## NO — discard the profile without creating anything
                    self.wait_for_button_release()
                return
            time.sleep_ms(5)


    ## Shows a YES/NO confirmation screen before permanently deleting a profile.
    ## If YES is confirmed, the profile is removed from memory and its folders are deleted from disk.
    ## If NO is chosen, nothing changes.

    def delete_profile(self, profile_index):
        selected_option = 0   ## 0 = YES, 1 = NO
        last_drawn_option   = -1
        while True:
            rotation_direction = self.knob.rot_dir_MStep(5)
            if rotation_direction != 0:
                selected_option = max(0, min(1, selected_option + rotation_direction))
            if selected_option != last_drawn_option:
                last_drawn_option = selected_option
                self.draw_header("Delete?")
                self.display.text(self.profiles[profile_index].get("Name", "")[:16], 0, 14)
                ## Draw the YES button on the left side, filled when selected
                if selected_option == 0:
                    self.display.fill_rect(0, 28, 58, 14, 1)
                    self.display.text("YES", 17, 30, 0)
                else:
                    self.display.rect(0, 28, 58, 14, 1)
                    self.display.text("YES", 17, 30, 1)
                ## Draw the NO button on the right side, filled when selected
                if selected_option == 1:
                    self.display.fill_rect(70, 28, 58, 14, 1)
                    self.display.text("NO", 84, 30, 0)
                else:
                    self.display.rect(70, 28, 58, 14, 1)
                    self.display.text("NO", 84, 30, 1)
                self.push_display()
            button_action = self.check_button()
            if button_action == "short":
                if selected_option == 0:
                    ## YES — delete the folders from disk and remove from the in-memory list
                    username = self.profiles[profile_index].get("Name", "")
                    delete_profile_from_disk(username)
                    self.profiles.pop(profile_index)
                else:
                    ## NO — cancel deletion and return without making any changes
                    self.wait_for_button_release()
                return
            time.sleep_ms(5)


## main loop. Rebuilds the profile name list on every iteration so it
## stays in sync after creates or deletes. Routes to view, delete, or create
## depending on what the user selects.

    def run(self):
        while True:
            ## build a display name for every profile, falling back to "Profile N" if the name is blank
            profile_display_names   = [profile.get("Name", "Profile " + str(profile_index)) for profile_index, profile in enumerate(self.profiles)]
            user_choice             = self.show_menu("Profiles", profile_display_names + ["+ New profile"])
            if user_choice == len(self.profiles):
                ## last item in the list is always "New profile" option
                self.create_profile()
            elif user_choice >= 0:
                ## existing profile was selected then show the view/delete submenu
                submenu_choice = self.show_menu(self.profiles[user_choice].get("Name", "Profile"), ["View", "Delete"])
                if submenu_choice == 0:
                    self.view_profile(self.profiles[user_choice])
                elif submenu_choice == 1:
                    self.delete_profile(user_choice)


## calls the app then runs the UI loop

ProfileApp()