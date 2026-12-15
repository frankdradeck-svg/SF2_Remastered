import random

from mpf.core.custom_code import CustomCode


class RandomShot(CustomCode):
    """Random lit shot, running all game except during fighter modes.

    One shot's defeat insert is lit. Hitting it pays BASE_VALUE x (fighter
    modes played + 1), adds that to the bank and lights a different shot.
    After SHOTS_FOR_STANDUPS hits no shot is lit and led_fighter_1/2 flash
    in turn; either right standup then pays the bank, gives a fighter
    letter, resets the count and lights a new random shot.

    Progress (hits, bank, standups lit) is kept in player vars, so it
    carries over between balls and across fighter modes. The lit shot is
    picked again each time the mode starts.

    Events posted:
      random_shot_lit              a new shot was lit (kwarg light)
      random_shot_hit              lit shot collected (score, slide)
      random_shot_standups_lit     the 7th hit, standups now flashing
      random_shot_bank_collected   standup hit (score, slide, fighter letter)
    """

    MODE = "random_shot"

    BASE_VALUE = 2_000_000
    SHOTS_FOR_STANDUPS = 7

    # Lit-shot color, hex. Full green; MPF's named "green" and "purple" are
    # only half brightness (008000, 800080). The chase shows already use a
    # pinky purple (C77FC7) on the Ryu and Dhalsim defeat inserts, so green
    # stands out more. For purple try "8000FF".
    COLOR = "00FF00"
    STANDUP_COLOR = "00FF00"

    # Above every other show in the game (highest today is global's
    # 200 + 801 = 1001).
    PRIORITY = 5000

    # Switch/shot event -> defeat insert at that shot. Same shots as the
    # fight power shots.
    SHOTS = {
        "s_left_vuk_active": "led_honda_defeat",
        "s_right_vuk_active": "led_balrog_defeat",
        "s_chunli_exit_active": "led_chunli_defeat",
        "shot_left_orbit": "led_blanka_defeat",
        "spinner_center_spinner_active": "led_dhalsim_defeat",
        "s_zangief_active": "led_zangief_defeat",
        "s_guile_opto_active": "led_guile_defeat",
        "shot_loop": "led_ryu_defeat",
    }

    # The right ramp is up for the whole junkyard stage, which closes off
    # the Chun-Li ramp, so it isn't picked then. If it's already lit when
    # junkyard starts it stays lit (user's call).
    CHUNLI_SHOT = "s_chunli_exit_active"

    STANDUPS = ("s_right_standup_1_active", "s_right_standup_2_active")

    def on_load(self):
        self.lit_shot = None
        self.last_shot = None
        self.lit_show = None
        self.standup_show = None

        add_handler = self.machine.events.add_handler

        add_handler(f"mode_{self.MODE}_started", self.mode_started)
        add_handler(f"mode_{self.MODE}_stopped", self.mode_stopped)

        for shot in self.SHOTS:
            add_handler(shot, self.shot_hit, shot=shot)

        for standup in self.STANDUPS:
            add_handler(standup, self.standup_hit)

    # -- mode lifecycle ---------------------------------------------------

    def _active(self):
        return self.machine.modes[self.MODE].active

    def mode_started(self, **kwargs):
        if self.machine.game.player["random_shot_standups_lit"]:
            self._start_standups()
        else:
            self.light_new_shot()

    def mode_stopped(self, **kwargs):
        self.unlight_shot()
        self._stop_standups()

    # -- shots ------------------------------------------------------------

    def shot_hit(self, shot, **kwargs):
        if not self._active() or shot != self.lit_shot:
            return

        player = self.machine.game.player
        value = self.BASE_VALUE * (player["fighter_modes_played"] + 1)

        player["random_shot_value"] = value
        player["random_shot_bank"] += value
        player["random_shots_hit"] += 1
        self.machine.events.post("random_shot_hit")
        self.machine.log.info(
            "Random shot hit: %s for %s (%s hit, bank %s)",
            shot, value, player["random_shots_hit"], player["random_shot_bank"]
        )

        if player["random_shots_hit"] >= self.SHOTS_FOR_STANDUPS:
            self.unlight_shot()
            player["random_shot_standups_lit"] = 1
            self._start_standups()
            self.machine.events.post("random_shot_standups_lit")
        else:
            self.light_new_shot()

    def light_new_shot(self):
        self.unlight_shot()

        choices = [shot for shot in self.SHOTS if shot != self.last_shot]
        if self.machine.modes["car_mb2"].active:
            choices = [shot for shot in choices if shot != self.CHUNLI_SHOT]

        self.lit_shot = random.choice(choices)
        light = self.SHOTS[self.lit_shot]
        self.lit_show = self.machine.shows["led_color"].play(
            priority=self.PRIORITY,
            show_tokens={"lights": light, "color": self.COLOR},
        )
        self.machine.events.post("random_shot_lit", light=light)
        self.machine.log.info("Random shot lit: %s -> %s", self.lit_shot, light)

    def unlight_shot(self):
        if self.lit_show:
            self.lit_show.stop()
            self.lit_show = None
        if self.lit_shot:
            # Never light the same shot twice in a row.
            self.last_shot = self.lit_shot
            self.lit_shot = None

    # -- standups ---------------------------------------------------------

    def standup_hit(self, **kwargs):
        if not self._active():
            return

        player = self.machine.game.player
        if not player["random_shot_standups_lit"]:
            return

        player["random_shot_bank_awarded"] = player["random_shot_bank"]
        player["random_shot_bank"] = 0
        player["random_shots_hit"] = 0
        player["random_shot_standups_lit"] = 0
        self._stop_standups()

        self.machine.events.post("random_shot_bank_collected")
        self.machine.log.info(
            "Random shot bank collected: %s", player["random_shot_bank_awarded"]
        )
        self.light_new_shot()

    def _start_standups(self):
        self._stop_standups()
        self.standup_show = self.machine.shows["random_shot_standups"].play(
            priority=self.PRIORITY,
            show_tokens={"color": self.STANDUP_COLOR},
        )

    def _stop_standups(self):
        if self.standup_show:
            self.standup_show.stop()
            self.standup_show = None
