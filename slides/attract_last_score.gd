extends Control
## Last game's scores: one big score for one player, a row for two to four.
## last_game_players comes from custom_code/attract_carousel.py.


func _ready() -> void:
	MPF.game.machine_update.connect(_on_machine_update)
	_refresh()


func _on_machine_update(var_name: String, _value: Variant) -> void:
	if var_name == "last_game_players" or var_name.ends_with("_score"):
		_refresh()


func _refresh() -> void:
	var players: int = _number("last_game_players")
	$Single.visible = players < 2
	$Multi.visible = players > 1
	$Single/Score.text = _score(1)
	for i in range(1, 5):
		var column: Control = $Multi/Row.get_node("Player%d" % i)
		column.visible = i <= players
		column.get_node("Score").text = _score(i)


func _score(player: int) -> String:
	var value: int = _number("player%d_score" % player)
	return MPF.util.comma_sep(value) if value >= 1000 else str(value)


# MPF sends null for the players who weren't in the last game
func _number(var_name: String) -> int:
	var value: Variant = MPF.game.machine_vars.get(var_name)
	return 0 if value == null else int(value)
