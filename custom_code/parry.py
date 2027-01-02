"""Perfect parry.

When an opponent attacks (fight timer runs out) and the super meter is full, a
short window opens and the action button flashes blue. Pressing it parries: no
damage, 5M, and the whole super meter is used. The fight timer is not touched.

Posts:
  parry_window_opened / parry_window_closed   action button flash (global.yaml)
  parry_damage_<fight>      first attack lands: show the smaller health bar
  parry_damage_<fight>_2    second attack lands
  parry_started             slide, sound, lights, score (global.yaml)
  parry_started_<fight>     takes the damage back, removes the attack slide
  parry_voice               random voice, once the text has landed
  parry_return_<fight>      plays the standing clip, hidden behind the white
  parry_ended               parry slide fades out
"""
from mpf.core.custom_code import CustomCode
from mpf.core.delays import DelayManager


class Parry(CustomCode):

    # Fights with a parry, and how long the window stays open (ms) from the
    # start of the attack. Both attacks can be parried; the third one is the KO.
    # Both come back to the same clip, assets/<fight>_parry_return.ogv.
    FIGHTS = {
        "vega": 2000,
        "chunli": 2000,
        "blanka": 2000,
        "zangief": 2000,
        "balrog": 2000,
        "ehonda": 2000,
        "sagat": 2000,
        "dhalsim": 2000,
    }

    METER_FULL = 20

    # Timed to assets/parry.ogv, in ms from the button press
    VOICE_MS = 740
    RETURN_MS = 2800    # the slide is almost fully white here
    END_MS = 3000

    def on_load(self):
        self.delay = DelayManager(self.machine)
        self.window_fight = None    # fight whose window is open
        self.damage_event = None    # posted if that attack isn't parried
        self.parry_fight = None     # fight whose parry is playing

        add = self.machine.events.add_handler
        for fight in self.FIGHTS:
            # Before the damage counter and slides, which use the same event
            add(f"timer_{fight}_fight_timer_complete", self._attack,
                priority=10000, fight=fight)
            add(f"finishing_{fight}", self._fight_over, fight=fight)
            add(f"{fight}_losing", self._fight_over, fight=fight)
            add(f"mode_{fight}_stopped", self._fight_over, fight=fight)
        add("s_action_active", self._button, priority=10000)
        # A shot was made, or the meter was spent on something else. Low
        # priority, so the hit counter is up to date.
        add("power_move_event", self._shot_made, priority=-100)
        add("valid_action_button", self._close_and_damage)
        add("timer_super_meter_timer_started", self._close_and_damage)
        add("parry_test_meter", self._test_meter)

    @property
    def _meter(self):
        return self.machine.counters["super_meter_counter"]

    def _meter_full(self):
        player = self.machine.game.player if self.machine.game else None
        return bool(player and self._meter.value >= self.METER_FULL
                    and player["super_meter_running"] != 1)

    def _attack(self, fight, **kwargs):
        # Before this attack is counted: 0 = first attack, 1 = second, 2 = KO
        damage = self.machine.counters[f"{fight}_damage"].value
        if damage > 1:
            return
        self.damage_event = f"parry_damage_{fight}" + ("_2" if damage else "")
        if self._meter_full() and self.machine.counters[f"{fight}_hits"].value < 3:
            self.window_fight = fight
            self.machine.events.post("parry_window_opened", fight=fight)
            self.delay.reset(name="window", ms=self.FIGHTS[fight],
                             callback=self._close_and_damage)
        else:
            self.machine.events.post(self.damage_event)

    def _close(self):
        fight, self.window_fight = self.window_fight, None
        if fight:
            self.delay.remove("window")
            self.machine.events.post("parry_window_closed", fight=fight)
        return fight

    def _close_and_damage(self, **kwargs):
        # No parry: the health bar drops now
        fight = self._close()
        if fight:
            self.machine.events.post(self.damage_event)

    def _button(self, **kwargs):
        if not self.window_fight or not self._meter_full():
            return
        fight = self._close()
        self.parry_fight = fight
        self.machine.log.info("PARRY: %s", fight)
        self._meter.reset()
        self.machine.events.post(f"parry_started_{fight}")
        self.machine.events.post("parry_started", fight=fight)
        self.delay.reset(name="voice", ms=self.VOICE_MS,
                         callback=self._post, event="parry_voice")
        self.delay.reset(name="return", ms=self.RETURN_MS,
                         callback=self._post, event=f"parry_return_{fight}")
        self.delay.reset(name="end", ms=self.END_MS, callback=self._end)

    def _post(self, event):
        self.machine.events.post(event)

    def _end(self):
        self.parry_fight = None
        self.machine.events.post("parry_ended")

    def _shot_made(self, **kwargs):
        # Ryu's own attack clip is up now, so don't cover it with the standing clip
        self.delay.remove("return")
        fight = self.window_fight
        if fight and self.machine.counters[f"{fight}_hits"].value < 3:
            self._close_and_damage()

    def _fight_over(self, fight, **kwargs):
        if self.window_fight == fight:
            self._close()
        if self.parry_fight == fight:
            for name in ("voice", "return", "end"):
                self.delay.remove(name)
            self._end()

    def _test_meter(self, **kwargs):
        # Key O on a keyboard (gmc.cfg): fill the super meter
        if self.machine.game and self._meter.value < self.METER_FULL:
            self._meter.value = self.METER_FULL - 1
            self._meter.count()
