import random

from mpf.core.custom_code import CustomCode


class JunkyardShots(CustomCode):
    """Car Multiball 2 build phase: one random lit shot at a time.

    Posts car_junkyard_shot_hit each time the lit shot is collected, then
    lights a different one, until the build timer runs out. The Chun-Li ramp
    is left out because the right ramp stays up for the whole mode.

    The flashing lights reuse the power_shot_selected_* and
    power_shot_flash_stop_* shows that already live in global.yaml.
    """

    MODE = "car_mb2"

    SHOTS = {
        "s_left_vuk_active": "led_honda_double",
        "s_right_vuk_active": "led_balrog_double",
        "s_left_orbit_rollover_active": "led_blanka_double",
        "spinner_center_spinner_active": "led_dhalsim_double",
        "s_zangief_active": "led_zangief_double",
        "s_guile_opto_active": "led_guile_double",
        "spinner_loop_spinner_active": "led_ryu_double",
    }

    # One ball rolls through both of these on a loop, so never light one
    # straight after the other (it would collect itself).
    SAME_PATH = {
        "spinner_loop_spinner_active": "s_left_orbit_rollover_active",
        "s_left_orbit_rollover_active": "spinner_loop_spinner_active",
    }

    def on_load(self):
        self.lit_shot = None
        self.last_shot = None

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
        self.lit_shot = None
        self.last_shot = "s_left_vuk_active"

    def build_start(self, **kwargs):
        if self.machine.modes[self.MODE].active:
            self.light_new_shot()

    def build_stop(self, **kwargs):
        self.unlight_shot()

    def shot_hit(self, shot, **kwargs):
        if shot != self.lit_shot:
            return

        self.machine.events.post("car_junkyard_shot_hit")
        self.light_new_shot()

    def light_new_shot(self):
        self.unlight_shot()

        # Never repeat the last shot, or one on the same ball path.
        blocked = (self.last_shot, self.SAME_PATH.get(self.last_shot))
        self.lit_shot = random.choice(
            [shot for shot in self.SHOTS if shot not in blocked]
        )

        light = self.SHOTS[self.lit_shot]
        self.machine.events.post(f"power_shot_selected_{light}")
        self.machine.log.info("Junkyard shot lit: %s -> %s", self.lit_shot, light)

    def unlight_shot(self):
        if not self.lit_shot:
            return

        light = self.SHOTS[self.lit_shot]
        self.machine.events.post(f"power_shot_flash_stop_{light}")
        self.last_shot = self.lit_shot
        self.lit_shot = None
