
from mpf.core.custom_code import CustomCode
from mpf.core.delays import DelayManager


class LaneLights(CustomCode):

    # M. Bison mode: unhit lanes flash, this long on and this long off.
    FLASH_MS = 200

    # Positions are ordered from left to right.
    LANES = [
        ("s_left_outlane", "led_left_outlane"),
        ("s_left_inlane", "led_left_inlane"),
        ("s_right_inlane", "led_right_inlane"),
        ("s_right_outlane", "led_right_outlane"),
    ]

    def on_load(self):
        # True means the position is currently completed.
        self.lane_states = [False] * len(self.LANES)
        self.completion_posted = False

        # M. Bison mode: None (normal bonus X lanes), "flash" (base play)
        # or "off" (VUK timer and jackpot, lanes don't count).
        self.bison = None
        self.saved_states = None
        self.flash_on = False
        self.delay = DelayManager(self.machine)

        # Lane switches.
        for index, (switch_name, _) in enumerate(self.LANES):
            self.machine.events.add_handler(
                f"{switch_name}_active",
                lambda lane=index, **kwargs: self._lane_hit(lane)
            )

        # Flipper buttons rotate the entire row of statuses.
        self.machine.events.add_handler(
            "s_left_flipper_active", self._shift_left
        )
        self.machine.events.add_handler(
            "s_right_flipper_active", self._shift_right
        )

        # Reset automatically for every new ball.
        self.machine.events.add_handler(
            "ball_starting", self._reset
        )

        # Also allow any mode to request a reset.
        self.machine.events.add_handler(
            "lane_lights_reset", self._reset
        )

        # M. Bison takes over the lanes and gives them back afterwards.
        for event, handler in (
            ("mode_mbison_started", self._bison_start),
            ("mbison_vuk_started", self._bison_off),
            ("mbison_base_started", self._bison_flash),
            ("mode_mbison_stopped", self._bison_stop),
        ):
            self.machine.events.add_handler(event, handler)

        # Start with every light off.
        self._update_lights()

    def _lane_hit(self, lane):
        if self.bison == "off":
            return

        # A completed position stays completed until shifted or reset.
        if self.lane_states[lane]:
            return

        self.lane_states[lane] = True
        self._update_lights()

        # M. Bison counts sets instead of bonus X, and starts over each time.
        if self.bison:
            if all(self.lane_states):
                self.machine.events.post("mbison_lanes_complete")
                self._reset()
            else:
                self.machine.events.post("mbison_lane_hit")
            return

        # Post completion only once per set.
        if all(self.lane_states) and not self.completion_posted:
            self.completion_posted = True
            self.machine.events.post("lane_lights_complete")

    def _shift_left(self, **kwargs):
        # The leftmost status wraps around to the right.
        self.lane_states = self.lane_states[1:] + self.lane_states[:1]
        self._update_lights()

    def _shift_right(self, **kwargs):
        # The rightmost status wraps around to the left.
        self.lane_states = self.lane_states[-1:] + self.lane_states[:-1]
        self._update_lights()

    def _reset(self, **kwargs):
        self.lane_states = [False] * len(self.LANES)
        self.completion_posted = False
        self._update_lights()

    # ---------------------------------------------------------------
    # M. BISON MODE
    # ---------------------------------------------------------------

    def _bison_start(self, **kwargs):
        # Keep the bonus X progress for after the mode.
        self.saved_states = self.lane_states
        self._bison_flash()

    def _bison_flash(self, **kwargs):
        self.bison = "flash"
        self.flash_on = False
        self._reset()
        self._flash_tick()

    def _bison_off(self, **kwargs):
        self.bison = "off"
        self.delay.remove("flash")
        self.flash_on = False
        self._reset()

    def _bison_stop(self, **kwargs):
        if not self.bison:
            return

        self._bison_off()
        self.bison = None
        self.lane_states = self.saved_states
        self._update_lights()

    def _flash_tick(self):
        self.flash_on = not self.flash_on
        self._update_lights()
        self.delay.reset(
            name="flash", ms=self.FLASH_MS, callback=self._flash_tick
        )

    def _update_lights(self):
        for completed, (_, light_name) in zip(
            self.lane_states, self.LANES
        ):
            light = self.machine.lights[light_name]

            if completed or self.flash_on:
                light.on()
            else:
                light.off()
