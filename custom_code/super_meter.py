"""Super meter: fill, empty and re-arm.

The counter itself is super_meter_counter in global.yaml. It starts each game
full (starting_count 20), so don't use the counter's own reset() to empty it.

Listens to:
  super_meter_fill    fill it at once (the fast flashing shot in a fight)
  super_meter_empty   use all of it (a parry)
Posts:
  super_meter_qualified_event   full again: shows the "full" slide
  super_meter_unqualified       no longer full: takes that slide away
"""
from mpf.core.custom_code import CustomCode


class SuperMeter(CustomCode):

    FULL = 20

    def on_load(self):
        add = self.machine.events.add_handler
        add("super_meter_fill", self.fill)
        add("super_meter_empty", self.empty)
        add("logicblock_super_meter_counter_updated", self._updated)

    @property
    def _counter(self):
        return self.machine.counters["super_meter_counter"]

    def _ready(self):
        return bool(self.machine.game and self.machine.game.player
                    and self._counter.value is not None)

    def fill(self, **kwargs):
        if not self._ready() or self._counter.value >= self.FULL:
            return
        counter = self._counter
        counter.value = self.FULL
        counter.post_update_event()
        if self.machine.game.player["super_meter_running"] == 1:
            # Double scoring is on: it gets its full time back
            self.machine.timers["super_meter_timer"].restart()
        else:
            counter.complete()

    def empty(self, **kwargs):
        if self._ready():
            self._counter.value = 0
            self._counter.post_update_event()

    def _updated(self, **kwargs):
        if not self._ready() or self._counter.value >= self.FULL:
            return
        # MPF keeps a counter "completed" until it is reset, so without this the
        # full slide came only the first time the meter filled in a game.
        self._counter.completed = False
        if self.machine.game.player["super_meter_qualified"] == 1:
            self.machine.events.post("super_meter_unqualified")
