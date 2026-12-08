extends Label
## Flashes this label, always starting lit when its carousel slide comes up.

@export var seconds_on: float = 0.6
@export var seconds_off: float = 0.4

var _time: float = 0.0


func _process(delta: float) -> void:
	if not is_visible_in_tree():
		_time = 0.0
		self_modulate.a = 1.0
		return
	_time = fmod(_time + delta, seconds_on + seconds_off)
	self_modulate.a = 1.0 if _time < seconds_on else 0.0
