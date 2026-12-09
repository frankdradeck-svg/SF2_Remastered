from mpf.core.custom_code import CustomCode
from mpf.core.delays import DelayManager


class MBison(CustomCode):
    """M. Bison fighter mode: lit jackpot, the two VUK holds and the kickouts.

    Lane lights are in lane_lights.py. Slides, sounds, lamps, the multiball
    and the 10 second timer are in modes/mbison/config/mbison.yaml.

    Events posted:
        mbison_lit                 first lane completion, both VUKs are lit
        mbison_vuk_started         first VUK hit, 10 second timer starts
        mbison_vuk_started_left    ...which one (same for right)
        mbison_jackpot             second VUK hit in time
        mbison_failed              time ran out
        mbison_base_started        back to base play (after either one)
        mbison_left_vuk_alert      kickout warning (same for right)
    """

    # Jackpot = completed lane sets x this.
    JACKPOT_BASE = 80000000

    # Alert flashes this long before a held ball kicks out.
    ALERT_MS = 1000

    # The jackpot ends when its video does. If Godot never reports that,
    # the balls are let go after this long anyway.
    JACKPOT_MAX_MS = 15000

    def on_load(self):
        self.delay = DelayManager(self.machine)

        # None (mode not running), "base", "vuk" or "jackpot"
        self.state = None
        self.completions = 0
        self.first_vuk = None

        # VUKs that should keep their ball, and the ejects waiting on us.
        self.holding = set()
        self.waiting_ejects = []

        for event, handler in (
            ("mode_mbison_started", self._mode_start),
            ("mode_mbison_stopped", self._mode_stop),
            ("mbison_lanes_complete", self._lanes_complete),
            ("timer_mbison_vuk_timer_complete", self._time_up),
            ("mbison_jackpot_video_done", self._jackpot_done),
        ):
            self.machine.events.add_handler(event, handler)

        for side in ("left", "right"):
            self.machine.events.add_handler(
                f"s_{side}_vuk_active", self._vuk_hit, side=side
            )
            self.machine.events.add_handler(
                f"balldevice_bd_{side}_vuk_ball_eject_attempt",
                self._eject_attempt, side=side
            )

    # ---------------------------------------------------------------
    # RULES
    # ---------------------------------------------------------------

    def _mode_start(self, **kwargs):
        self._release()
        self.state = "base"
        self._set_completions(0)

    def _mode_stop(self, **kwargs):
        self.state = None
        self.delay.remove("jackpot")
        self._kick_out()

    def _lanes_complete(self, **kwargs):
        if self.state != "base":
            return

        self._set_completions(self.completions + 1)

        if self.completions == 1:
            self.machine.events.post("mbison_lit")

    def _vuk_hit(self, side, **kwargs):
        if self.state == "base":
            if not self.completions:
                # Not lit: the ball comes straight back out.
                self.machine.events.post(f"mbison_{side}_vuk_alert")
                return

            self.state = "vuk"
            self.first_vuk = side
            self.holding.add(side)
            self.machine.events.post("mbison_vuk_started")
            self.machine.events.post(f"mbison_vuk_started_{side}")

        elif self.state == "vuk" and side != self.first_vuk:
            self.state = "jackpot"
            self.holding.add(side)
            self.machine.game.player["mbison_jackpot_awarded"] = (
                self.completions * self.JACKPOT_BASE
            )
            self.delay.reset(
                name="jackpot",
                ms=self.JACKPOT_MAX_MS,
                callback=self._jackpot_done
            )
            self.machine.events.post("mbison_jackpot")

    def _time_up(self, **kwargs):
        if self.state == "vuk":
            self.machine.events.post("mbison_failed")
            self._back_to_base()

    def _jackpot_done(self, **kwargs):
        if self.state == "jackpot":
            self._back_to_base()

    def _back_to_base(self):
        self.delay.remove("jackpot")
        self.state = "base"
        self._set_completions(0)
        self.machine.events.post("mbison_base_started")
        self._kick_out()

    def _set_completions(self, value):
        self.completions = value
        player = self.machine.game.player
        player["mbison_lane_completions"] = value
        player["mbison_jackpot_value"] = value * self.JACKPOT_BASE

    # ---------------------------------------------------------------
    # BALL HOLDS
    # ---------------------------------------------------------------

    def _eject_attempt(self, side, queue, **kwargs):
        if side in self.holding:
            queue.wait()
            self.waiting_ejects.append(queue)

    def _kick_out(self):
        """Flash the alert on every held VUK, then let the balls go."""
        if not self.holding:
            return

        for side in sorted(self.holding):
            self.machine.events.post(f"mbison_{side}_vuk_alert")

        self.delay.reset(
            name="release", ms=self.ALERT_MS, callback=self._release
        )

    def _release(self, **kwargs):
        self.delay.remove("release")
        self.holding.clear()
        queues, self.waiting_ejects = self.waiting_ejects, []

        for queue in queues:
            queue.clear()
