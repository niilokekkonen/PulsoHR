"""
MIT License - KNOB.py

Copyright (c) 2026 mikael huupponen

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THEE.

"""

from machine import Pin

class knob:
    def __init__(self, RotA: int, RotB: int, RotSW: int):
        """
        Initialize rotaty knob

        args:
            RotA: RotA pin id
            RotB: RotB pin id        
            RotSW: RotSW pin id
        """
        self.rotA = Pin(RotA, Pin.IN, Pin.PULL_UP)
        self.rotB = Pin(RotB, Pin.IN, Pin.PULL_UP)
        self.rotSW = Pin(RotSW, Pin.IN, Pin.PULL_UP)
        self.state = (self.rotA.value(), self.rotB.value())
        self.prevState = (self.rotA.value(), self.rotB.value())
        self.counter = 0

    def is_pressed(self) -> bool:
        """
        Returns True if RotSW is pressed.
        """

        if (self.rotSW.value() == 0):
            return True
        else:
            return False
        
    def is_not_pressed(self) -> bool:
        """
        Returns True if RotSW is relesed.
        """

        if (self.rotSW.value() == 1):
            return True
        else:
            return False
        
    def in_out(self) -> bool:
        """
        Returns True when RotSW is pressed and released

        """

        if (self.is_pressed()):
            while(not self.is_not_pressed()):
                None
            return True
        else:
            return False
        
    def refresh_state(self):
        """
        Refreshes state of the rotary knob
        """
        self.state = (self.rotA.value(), self.rotB.value())

    def set_prevState(self, State: tuple):
        """
        Sets value for previous state

        args:
            State: Knob state value
        """
        self.prevState = State
        
    def rot_dir(self) -> int:
        """
        Returns 0, -1, 1 (no rotation, left, right)
        """
        self.refresh_state()
        result = 0
        if (self.state == (0, 0)):
            if (self.prevState == (1, 0)):
                result = -1
            elif (self.prevState == (0, 1)):
                result = 1

        elif (self.state == (1, 0)):
            if (self.prevState == (1, 1)):
                result = -1
            elif (self.prevState == (0, 0)):
                result = 1

        elif (self.state == (0, 1)):
            if (self.prevState == (0, 0)):
                result = -1
            elif (self.prevState == (1, 1)):
                result = 1

        elif (self.state == (1, 1)):
            if (self.prevState == (0, 1)):
                result = -1
            elif (self.prevState == (1, 0)):
                result = 1

        self.set_prevState(self.state)

        return result
    
    def rot_dir_MStep(self, StepCount: int) -> int:
        """
        Returns 0, -1, 1 (no rotation, left, right) when StepCount number of steps has been taken
        """
        self.counter += self.rot_dir()

        if (self.counter == StepCount):
            self.counter = 0
            return 1
        elif (self.counter == -1 * StepCount):
            self.counter = 0
            return -1
        else:
            return 0
