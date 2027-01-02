import random
import time

from mpf.core.custom_code import CustomCode


class PowerShots(CustomCode):
    """The lit shots of a fight.

    Three random shots flash. Hitting any of them is an attack and lights three
    new ones; the shot just hit is left out of that next set only. After the
    second attack the final shot (left ramp) is lit.

    One shot of every set flashes fast. Hitting that one also fills the super
    meter. It is self.fast_shot, and the log names it ("FAST").
    """

    # Shots lit at a time, and attacks needed before the final shot
    SHOTS_LIT = 3
    HITS_NEEDED = 2

    POWER_SHOTS = [
        ("s_left_vuk_active", "led_honda_double"),
        ("s_right_vuk_active", "led_balrog_double"),
        ("s_chunli_exit_active", "led_chunli_double"),
        ("shot_left_orbit", "led_blanka_double"),
        ("spinner_center_spinner_active", "led_dhalsim_double"),
        ("s_zangief_active", "led_zangief_double"),
        ("s_guile_opto_active", "led_guile_double"),
        ("shot_loop", "led_ryu_double"),
    ]

    FIGHTS = (
        "vega",
        "chunli",
        "blanka",
        "zangief",
        "balrog",
        "ehonda",
        "sagat",
        "dhalsim",
    )

    # Ignore power-shot hits during the fight's opening seconds.
    HIT_PROTECTION_SECONDS = 3

    # Easy difficulty: during a fight the extra ball LED is lit and any center
    # standup spots (collects) one of the lit power shots. Once per fight, and
    # not once both power shots are made (left ramp up for the final shot).
    # Turned on by machine var diff_fight_spot (custom_code/difficulty.py).
    SPOT_SWITCHES = (
        "s_center_standup_1_active",
        "s_center_standup_2_active",
        "s_center_standup_3_active",
    )
    SPOT_LIGHT = "led_extra_ball"
    SPOT_COLOR = "red"
    SPOT_KEY = "power_shot_spot"
    SPOT_PRIORITY = 400  # above the fight modes (300)

    def on_load(self):
        self.active_fight = None
        self.active_targets = {}
        self.fast_shot = None
        self.power_hits = 0
        self.fight_started_at = 0
        self.spot_available = False

        for switch in self.SPOT_SWITCHES:
            self.machine.events.add_handler(switch, self.spot_hit)

        # Register handlers for fight start and stop events.
        for fight in self.FIGHTS:
            self.machine.events.add_handler(
                f"mode_{fight}_started",
                self.fight_started,
                fight=fight
            )

            self.machine.events.add_handler(
                f"mode_{fight}_stopped",
                self.fight_stopped,
                fight=fight
            )

        # Register handlers for all randomized shot switches.
        for switch, light in self.POWER_SHOTS:
            self.machine.events.add_handler(
                switch,
                self.power_shot_hit,
                switch=switch
            )

    def fight_started(self, fight, **kwargs):
        # Record the start time so early switch activations are ignored.
        self.active_fight = fight
        self.fight_started_at = time.monotonic()
        self.power_hits = 0
        self.spot_available = bool(
            self.machine.variables.get_machine_var("diff_fight_spot"))
        if self.spot_available:
            self._spot_light(True)

        self._light_shots()

    def _light_shots(self, leave_out=None):
        # Light a new random set. leave_out is the switch of the shot just hit.
        pool = [(switch, light) for switch, light in self.POWER_SHOTS
                if switch != leave_out]
        selected = random.sample(pool, self.SHOTS_LIT)
        self.active_targets = dict(selected)
        self.fast_shot = random.choice(selected)[0]

        for switch, light in selected:
            fast = "fast_" if switch == self.fast_shot else ""
            self.machine.events.post(f"power_shot_selected_{fast}{light}")

        self.machine.log.info(
            "Power shots for %s: %s",
            self.active_fight,
            ", ".join(
                f"{switch} -> {light}"
                + (" (FAST)" if switch == self.fast_shot else "")
                for switch, light in selected
            )
        )

    def power_shot_hit(self, switch, **kwargs):
        # Ignore hits when no fight is active.
        if not self.active_fight:
            return

        # Ignore switch activations during the opening protection window.
        elapsed = time.monotonic() - self.fight_started_at

        if elapsed < self.HIT_PROTECTION_SECONDS:
            self.machine.log.debug(
                "Ignoring power-shot hit during opening protection: "
                "%s (%.2f seconds elapsed)",
                switch,
                elapsed
            )
            return

        # Only the first two attacks are randomized shots.
        if self.power_hits >= self.HITS_NEEDED:
            return

        # Ignore switches that weren't selected for this fight.
        if switch not in self.active_targets:
            return

        self._collect(switch)

    def spot_hit(self, **kwargs):
        # Center standup: collect one of the lit power shots at random.
        if not self.active_fight or not self.spot_available:
            return

        if time.monotonic() - self.fight_started_at < self.HIT_PROTECTION_SECONDS:
            return

        if self.power_hits >= self.HITS_NEEDED or not self.active_targets:
            return

        switch = random.choice(list(self.active_targets))
        self.spot_available = False
        self._spot_light(False)

        self.machine.log.info(
            "Power shot spotted by center standup: %s", switch)
        self.machine.events.post(
            "power_shot_spotted", switch=switch, fight=self.active_fight)

        self._collect(switch)

    def _spot_light(self, on):
        light = self.machine.lights[self.SPOT_LIGHT]
        if on:
            light.color(self.SPOT_COLOR, priority=self.SPOT_PRIORITY, key=self.SPOT_KEY)
        else:
            light.remove_from_stack_by_key(self.SPOT_KEY)

    def _collect(self, switch):
        # Remove the target immediately to prevent duplicate hits.
        light = self.active_targets.pop(switch)
        fast = switch == self.fast_shot
        self.fast_shot = None

        self.power_hits += 1

        # Stop all three flashes: this set is over.
        for old_light in [light, *self.active_targets.values()]:
            self.machine.events.post(f"power_shot_flash_stop_{old_light}")

        # Preserve the existing fight progression.
        self.machine.events.post("power_move_event")

        # Tell YAML which selected light was hit.
        self.machine.events.post(
            "power_shot_hit",
            switch=switch,
            light=light,
            fight=self.active_fight
        )

        if fast:
            self.machine.log.info("Fast power shot hit: super meter filled")
            self.machine.events.post("super_meter_fill")

        if self.power_hits < self.HITS_NEEDED:
            self._light_shots(leave_out=switch)
            return

        # Last randomized attack: the unused shots go dark.
        for remaining_light in self.active_targets.values():
            self.machine.events.post(
                "power_shot_light_off",
                light=remaining_light
            )

        self.machine.events.post(
            "power_shots_complete",
            fight=self.active_fight
        )

        # No further randomized shots count in this fight.
        self.active_targets.clear()

        # Final shot is lit: no more spotting.
        if self.spot_available:
            self.spot_available = False
            self._spot_light(False)

    def fight_stopped(self, fight, **kwargs):
        # Clear state only when the active fight stops.
        if self.active_fight == fight:
            # Stop all power-shot flashes to prevent lingering shows.
            for switch, light in self.POWER_SHOTS:
                self.machine.events.post(
                    f"power_shot_flash_stop_{light}"
                )

            self.active_fight = None
            self.spot_available = False
            self._spot_light(False)
            self.active_targets.clear()
            self.fast_shot = None
            self.power_hits = 0
            self.fight_started_at = 0
