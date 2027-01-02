import random

from mpf.core.custom_code import CustomCode


class JunkyardShots(CustomCode):
    """Car Multiball 2 build phase: two random lit shots at a time.

    Posts car_junkyard_shot_hit when either lit shot is collected, then lights
    two fresh ones, until the build timer runs out. Neither of the two that
    were just lit can come straight back. The Chun-Li ramp is left out because
    the right ramp stays up for the whole mode.

    The flashing lights reuse the power_shot_selected_* and
    power_shot_flash_stop_* shows that already live in global.yaml.
    """

    MODE = "car_mb2"

    # How many shots are lit at once. At most 3: the next set can't repeat
    # any of these, and there are 7 in the pool.
    LIT_COUNT = 2

    SHOTS = {
        "s_left_vuk_active": "led_honda_double",
        "s_right_vuk_active": "led_balrog_double",
        "shot_left_orbit": "led_blanka_double",
        "spinner_center_spinner_active": "led_dhalsim_double",
        "s_zangief_active": "led_zangief_double",
        "s_guile_opto_active": "led_guile_double",
        "shot_loop": "led_ryu_double",
    }

    def on_load(self):
        self.lit_shots = []
        self.last_shots = []

        add_handler = self.machine.events.add_handler

        add_handler("timer_car_junkyard_intro_timer_complete", self.build_start)
        add_handler("timer_car_junkyard_jackpot_timer_complete", self.build_start)
        add_handler("timer_car_junkyard_build_timer_complete", self.build_stop)
        add_handler(f"mode_{self.MODE}_started", self.mode_started)
        add_handler(f"mode_{self.MODE}_stopped", self.build_stop)

        for shot in self.SHOTS:
            add_handler(shot, self.shot_hit, shot=shot)

    def mode_started(self, **kwargs):
        # The intro ball is kicked out of the left VUK, so don't light that first.
        self.lit_shots = []
        self.last_shots = ["s_left_vuk_active"]

    def build_start(self, **kwargs):
        if self.machine.modes[self.MODE].active:
            self.light_new_shots()

    def build_stop(self, **kwargs):
        self.unlight_shots()

    def shot_hit(self, shot, **kwargs):
        if shot not in self.lit_shots:
            return

        self.machine.events.post("car_junkyard_shot_hit")
        self.light_new_shots()

    def light_new_shots(self):
        self.unlight_shots()

        # Never repeat either of the last two.
        self.lit_shots = random.sample(
            [shot for shot in self.SHOTS if shot not in self.last_shots],
            self.LIT_COUNT
        )

        for shot in self.lit_shots:
            self.machine.events.post(f"power_shot_selected_{self.SHOTS[shot]}")

        self.machine.log.info("Junkyard shots lit: %s", ", ".join(self.lit_shots))

    def unlight_shots(self):
        if not self.lit_shots:
            return

        for shot in self.lit_shots:
            self.machine.events.post(f"power_shot_flash_stop_{self.SHOTS[shot]}")

        self.last_shots = self.lit_shots
        self.lit_shots = []
