"""Difficulty presets.

The operator picks a preset in the service menu (Game tab, "Difficulty").
The setting itself is in config/config.yaml under settings:.

At the start of every game this copies the chosen preset into machine vars
called diff_<name>, and the mode configs read those instead of fixed values,
for example:

    active_time: machine.diff_save_base          (seconds)
    shoot_again: machine.diff_save_guile_mb_ms   (milliseconds)
    starting_count: machine.diff_start_guile

The preset is only read when a game starts, so it never changes mid-game.

To tune a preset, change the numbers below. To add a new adjustment, add the
same key to both presets and read machine.diff_<key> in the YAML (or
self.machine.variables.get_machine_var("diff_<key>") in code).
"""

from mpf.core.custom_code import CustomCode

EASY = 0
NORMAL = 1

PRESETS = {
    EASY: {
        # Ball saves (today's values)
        "save_base": 10,                 # secs, base ball save
        "save_akuma_build": 36,          # secs
        "save_chunli_fighter": 50,       # secs
        "save_akuma_mb_ms": 35000,       # ms, multiball shoot_again
        "save_guile_mb_ms": 30000,
        "save_car_mb_ms": 30000,
        "save_car_mb2_ms": 30000,
        "save_mbison_ms": 55000,
        # Starting counts for side-mode qualification
        "start_guile": 3,                # of 5
        "start_torpedo": 2,              # of 7
        "start_combos": 2,               # of 5
        "start_blanka": 75,              # of 200
        "start_center_spinner": 10,      # of 30, also after every fight
        "start_car_loop": 20,            # of 60, also after every bonus stage
        "start_fighter_letters": 2,
        # Fights: center standups spot a power shot (custom_code/power_shots.py)
        "fight_spot": 1,
    },
    NORMAL: {
        "save_base": 6,
        "save_akuma_build": 25,
        "save_chunli_fighter": 35,
        "save_akuma_mb_ms": 25000,
        "save_guile_mb_ms": 20000,
        "save_car_mb_ms": 20000,
        "save_car_mb2_ms": 20000,
        "save_mbison_ms": 40000,
        "start_guile": 2,
        "start_torpedo": 0,
        "start_combos": 0,
        "start_blanka": 0,
        "start_center_spinner": 0,
        "start_car_loop": 0,
        "start_fighter_letters": 0,
        "fight_spot": 0,
    },
}

# HUD player vars that mirror a counter, so the HUD shows the starting count
# before the first hit. player var -> preset key
PLAYER_STARTS = {
    "guile_hits_count": "start_guile",
    "torpedo_hits_count": "start_torpedo",
    "combos_count": "start_combos",
    "blanka_spins": "start_blanka",
    "center_spinner_hits_count": "start_center_spinner",
    "car_loop_spinner_hits_count": "start_car_loop",
    "fighter_letters": "start_fighter_letters",
}


class Difficulty(CustomCode):

    def on_load(self):
        # Set the vars right away so templates never see a missing var.
        self.apply_preset()
        self.machine.events.add_handler("game_will_start", self.apply_preset)
        self.machine.events.add_handler("player_added", self.player_added)

    def preset_number(self):
        try:
            return self.machine.settings.get_setting_value("difficulty")
        except AssertionError:
            return NORMAL

    def apply_preset(self, **kwargs):
        number = self.preset_number()
        preset = PRESETS.get(number, PRESETS[NORMAL])
        for key, value in preset.items():
            self.machine.variables.set_machine_var("diff_" + key, value)
        self.info_log("Difficulty preset %s: %s",
                      "Easy" if number == EASY else "Normal", preset)

    def player_added(self, player, **kwargs):
        for var, key in PLAYER_STARTS.items():
            player[var] = self.machine.variables.get_machine_var("diff_" + key)
