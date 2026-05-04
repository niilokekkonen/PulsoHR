from KNOB import knob
from machine import Pin, I2C
import ssd1306
import time

Knob = knob(10, 11, 12)

# Character sets
PRINTABLE    = list("abcdefghijklmnopqrstuvwxyz0123456789")
PUNCTUATION  = list('ABCDEFGHIJKLMNOPQRSTUVWXYZ!"#$%&\'()*+,-./:;<=>?@[\\]^_`{|}~')
SPECIAL      = ["DEL", "OK"]

# All selectable characters: printable → punctuation → special actions
ALL_CHARS = PRINTABLE + PUNCTUATION + SPECIAL

# Timing (ms)
LONG_PRESS_MS   = 800
DEBOUNCE_MS     = 20


class typeknob:
    def __init__(self, SDA_PIN, SCL_PIN):
        self.i2c    = I2C(1, sda=Pin(SDA_PIN), scl=Pin(SCL_PIN))
        self.display = ssd1306.SSD1306_I2C(128, 64, self.i2c)

        self.knob       = knob(10, 11, 12)
        self.text       = []          # confirmed characters
        self.sel        = 0           # index in ALL_CHARS
        self.finished   = False

        # Button state tracking
        self._sw_down_t  = 0
        self._sw_was_pressed = False

        self._draw()

    # Drawing

    def _draw(self):
        screen = self.display
        screen.fill(0)

        # Top: typed text (last 15 chars)
        typed = "".join(self.text)
        if len(typed) > 15:
            typed = typed[-15:]
        screen.text(typed if typed else " ", 0, 0)
        screen.hline(0, 11, 128, 1)

        # Middle: character selector — show 5 slots, highlight centre
        # Each slot is 25 px wide; slots at x offsets: 1, 26, 51, 76, 101
        slot_w = 25
        offsets = [-2, -1, 0, 1, 2]
        for i, offset in enumerate(offsets):
            idx = (self.sel + offset) % len(ALL_CHARS)
            label = ALL_CHARS[idx]
            # Truncate long labels like <DEL> → "DEL"
            short = label.strip("<>")[:3]
            x = i * slot_w + (slot_w - len(short) * 8) // 2

            if offset == 0:
                # Highlight box
                screen.rect(i * slot_w, 18, slot_w - 1, 16, 1)
            screen.text(short, x, 21)

        # Current full label centred below selector
        current = ALL_CHARS[self.sel]
        cx = max(0, (128 - len(current) * 8) // 2)
        screen.text(current, cx, 37)

        screen.hline(0, 47, 128, 1)

        # Bottom hint
        screen.text("rotate:sel press:add", 0, 52)

        screen.show()

    def _draw_done(self):
        screen = self.display
        screen.fill(0)
        screen.text("Done!", 40, 8)
        screen.hline(0, 18, 128, 1)
        result = "".join(self.text)
        # wrap at 16 chars per line, max 3 lines
        for i, start in enumerate(range(0, min(len(result), 48), 16)):
            screen.text(result[start:start + 16], 0, 22 + i * 12)
        screen.show()

    # ── Character selection ───────────────────────────────────────────────────

    def _commit(self):
        """Confirm the currently highlighted character."""
        ch = ALL_CHARS[self.sel]
        if ch == "<DEL>":
            if self.text:
                self.text.pop()
        elif ch == "<OK>":
            self.finished = True
            self._draw_done()
            print("Input:", "".join(self.text))
        else:
            self.text.append(ch)

    # ── Button helpers ────────────────────────────────────────────────────────

    def _check_button(self):
        """
        Returns:
            'short'  – short press released
            'long'   – long press (held >= LONG_PRESS_MS)
            None     – nothing actionable yet
        """
        pressed = self.knob.is_pressed()
        now = time.ticks_ms()

        if pressed and not self._sw_was_pressed:
            # Falling edge
            self._sw_down_t = now
            self._sw_was_pressed = True

        elif not pressed and self._sw_was_pressed:
            # Rising edge
            self._sw_was_pressed = False
            held = time.ticks_diff(now, self._sw_down_t)
            if held >= LONG_PRESS_MS:
                return "long"
            elif held >= DEBOUNCE_MS:
                return "short"

        elif pressed and self._sw_was_pressed:
            # Still held — fire long press early
            if time.ticks_diff(now, self._sw_down_t) >= LONG_PRESS_MS:
                self._sw_was_pressed = False   # prevent re-fire
                return "long"

        return None

    # ── Main entry point ──────────────────────────────────────────────────────

    def kirjain(self):
        """
        Blocking loop: run the keyboard until the user confirms input.

        Rotation    → scroll through characters
        Short press → add selected character to text
        Long press  → finish (same as selecting <OK>)

        Returns the typed string.
        """
        while not self.finished:
            # Rotation — use rot_dir() directly for immediate response
            direction = self.knob.rot_dir()
            if direction != 0:
                self.sel = (self.sel + direction) % len(ALL_CHARS)
                self._draw()

            # Button
            action = self._check_button()
            if action == "short":
                self._commit()
                if not self.finished:
                    self._draw()
            elif action == "long":
                self.finished = True
                self._draw_done()
                print("Input:", "".join(self.text))

            time.sleep_ms(5)

        return "".join(self.text)


# Run
x = typeknob(14, 15)
result = x.kirjain()
print("Final text:", result)
