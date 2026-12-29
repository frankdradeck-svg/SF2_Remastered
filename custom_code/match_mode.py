import asyncio
import random

from mpf.modes.match.code.match import Match


class MatchMode(Match):
    """End of game match, after the last bonus and before attract.

    Built on MPF's match mode, which compares the last two digits of each
    score with a random number. Changes from MPF's version:
      - The match percentage is the chance that anyone matches, however many
        players there are. MPF's own math makes 2 or more different numbers
        match nearly every time.
      - Numbers run 00-99 (slings and pop bumper score a value ending in 1).
      - One of CHARACTERS is picked at random for the slide.
      - The mode stays up for spin_seconds + result_seconds
        (modes/match/config/match.yaml).

    Events posted (all with winner_number, winners, match_number0-3,
    match_number0_won-3_won, match_character, spin_seconds):
      match_spin        the numbers start spinning (slide)
      match_has_match   the number has landed, at least one player has it
      match_no_match    the number has landed, nobody has it
    """

    # Names match assets/match/match_<name>.webp and slides/match.gd.
    CHARACTERS = ("ryu", "akuma", "mbison")

    # Chance that someone matches, unless Match Percentage has been changed in
    # the service menu (Standard tab). Has to be one of the menu's choices:
    # 0, 2, 5, 10, 15, 30 or 50.
    DEFAULT_PERCENTAGE = 50

    __slots__ = []

    def __init__(self, *args, **kwargs):
        """Use our default for MPF's match percentage setting (MPF has 10)."""
        super().__init__(*args, **kwargs)
        settings = self.machine.settings
        for setting in settings.get_settings():
            if setting.name == "match_percentage":
                settings.add_setting(setting._replace(default=self.DEFAULT_PERCENTAGE))

    def _get_winner_number(self, match_numbers, match_percentage) -> int:
        """Pick the number. Any player's number wins match_percentage of the time."""
        if random.random() * 100 < match_percentage:
            return random.choice(match_numbers)
        return random.choice([n for n in range(100) if n not in match_numbers])

    async def _run(self) -> None:
        """Run the match, then let the game end."""
        if not self.machine.game or not self.machine.game.player_list:
            return

        settings = self.config.get("mode_settings", {})
        spin_seconds = float(settings.get("spin_seconds", 5))
        result_seconds = float(settings.get("result_seconds", 5))

        numbers = self._get_match_numbers()
        winner = self._get_winner_number(
            numbers, self.machine.settings.get_setting_value("match_percentage"))
        winners = numbers.count(winner)
        self.machine.variables.set_machine_var("match_number", winner)

        args = {
            "winner_number": winner,
            "winners": winners,
            "match_character": random.choice(self.CHARACTERS),
            "spin_seconds": spin_seconds,
        }
        for i in range(self.machine.game.max_players):
            playing = i < len(numbers)
            args["match_number{}".format(i)] = numbers[i] if playing else ""
            args["match_number{}_won".format(i)] = playing and numbers[i] == winner

        self.info_log("MATCH: number %02d, players %s, winners %s, %s",
                      winner, numbers, winners, args["match_character"])

        await self.machine.events.post_async("match_spin", **args)
        await asyncio.sleep(spin_seconds)
        await self.machine.events.post_async(
            "match_has_match" if winners else "match_no_match", **args)
        await asyncio.sleep(result_seconds)
