"""Attract mode: the intro video, then a carousel of slides.

All the settings are in mode_settings in modes/attract/config/attract.yaml.
"""

from mpf.modes.attract.code.attract import Attract


class AttractCarousel(Attract):

    INTRO = "intro"

    def mode_init(self):
        super().mode_init()
        settings = self.config.get("mode_settings", {})
        self.slide_ms = float(settings.get("slide_seconds", 5)) * 1000
        self.intro_every = int(settings.get("intro_every_loops", 3))
        self.loops = 0
        self.intro_playing = False

    def mode_start(self, **kwargs):
        # How many players were in the last game. MPF keeps player1_score to
        # player4_score on disk, and drops the ones the last game didn't use.
        players = 0
        while players < 4 and self.machine.variables.is_machine_var(f"player{players + 1}_score"):
            players += 1
        self.machine.variables.set_machine_var("last_game_players", players)

        self.loops = 0
        self.add_mode_event_handler("attract_intro_done", self._intro_done)
        super().mode_start(**kwargs)

        # No last game yet, so no last score to show
        if not players and "lastscore" in self._items:
            self._items.remove("lastscore")

    def _update_highlighted_item(self, direction):
        """Show the current item and start its timer over."""
        super()._update_highlighted_item(direction)
        self.delay.remove("attract_advance")
        self.intro_playing = self._get_highlighted_item() == self.INTRO
        # Godot posts attract_intro_done when the video ends (11s). The 14s is
        # only a backup so attract can't get stuck if that never arrives.
        self.delay.add(name="attract_advance",
                       ms=14000 if self.intro_playing else self.slide_ms,
                       callback=self._advance)

    def _intro_done(self, **kwargs):
        del kwargs
        if self.intro_playing:
            self._advance()

    def _advance(self):
        """Timer ran out or the video ended: go forward, with the video every few loops."""
        if self._highlighted_item_index == len(self._items) - 1:
            self.loops += 1
            if self.intro_every and self.loops >= self.intro_every:
                self.loops = 0
                self._show(0, "forwards")
                return
        self._step(1)

    def _next_item(self, **kwargs):
        del kwargs
        self._step(1)

    def _previous_item(self, **kwargs):
        del kwargs
        # Either flipper skips the video to the first slide
        self._step(1 if self.intro_playing else -1)

    def _step(self, step):
        """Move one slide, going round the ends without landing on the video."""
        slides = len(self._items) - 1
        if self.intro_playing:
            index = 1
        else:
            index = (self._highlighted_item_index - 1 + step) % slides + 1
        self._show(index, "forwards" if step > 0 else "backwards")

    def _show(self, index, direction):
        self._highlighted_item_index = index
        self._update_highlighted_item(direction)
