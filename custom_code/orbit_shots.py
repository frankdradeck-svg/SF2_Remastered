from mpf.core.custom_code import CustomCode


class OrbitShots(CustomCode):
    """Left orbit, right orbit and loop, as whole shots.

    Events posted:
        shot_left_orbit     left rollover, then right rollover
        shot_right_orbit    right rollover, then left rollover
        shot_loop           the Ryu/Ken loop shot: s_loop_switch, then the
                            left rollover

    Use these instead of the rollover switches for anything that scores.
    An autolaunched ball crosses the rollovers too.
    """

    # Both rollovers have to be hit within this long.
    ORBIT_SECONDS = 1.5

    # s_loop_switch was hit this recently when the left rollover was hit.
    LOOP_SECONDS = 1.0

    # After a ball leaves the shooter lane, orbits don't count for this long.
    LAUNCH_SECONDS = 2.0

    # A second hit on the same rollover this soon is switch bounce.
    BOUNCE_SECONDS = 0.25

    NEVER = -1000

    def on_load(self):
        self._reset()

        for event, handler in (
            ("s_left_orbit_rollover_active", self._left),
            ("s_right_orbit_rollover_active", self._right),
            ("s_loop_switch_active", self._loop_switch),
            ("s_shooter_inactive", self._launch),
            ("ball_starting", self._reset),
        ):
            self.machine.events.add_handler(event, handler)

    def _reset(self, **kwargs):
        self.last_loop_switch = self.NEVER
        self.last_launch = self.NEVER
        self.last_hit = {"left": self.NEVER, "right": self.NEVER}

        # The rollover that may be the start of an orbit, and when it was hit.
        self.first = None
        self.first_at = self.NEVER

    def _now(self):
        return self.machine.clock.get_time()

    def _loop_switch(self, **kwargs):
        self.last_loop_switch = self._now()

    def _launch(self, **kwargs):
        self.last_launch = self._now()
        self.first = None

    def _left(self, **kwargs):
        self._rollover("left", "right")

    def _right(self, **kwargs):
        self._rollover("right", "left")

    def _rollover(self, side, other):
        now = self._now()
        bounce = now - self.last_hit[side] < self.BOUNCE_SECONDS
        self.last_hit[side] = now

        if bounce:
            return

        if side == "left" and now - self.last_loop_switch < self.LOOP_SECONDS:
            self.first = None
            self.last_loop_switch = self.NEVER
            self._post("shot_loop")
            return

        if now - self.last_launch < self.LAUNCH_SECONDS:
            return

        if self.first == other and now - self.first_at < self.ORBIT_SECONDS:
            # Named after the side the ball went in.
            self.first = None
            self._post(f"shot_{other}_orbit")
            return

        self.first = side
        self.first_at = now

    def _post(self, event):
        if self.machine.game:
            self.machine.events.post(event)
