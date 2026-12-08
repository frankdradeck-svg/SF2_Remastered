extends TextureRect

# Bonus stage select: cycles the stage thumbnails until MPF picks one.
# The pick events come from modes/bonus_stage_select/config/bonus_stage_select.yaml

@export var car_mb: Texture2D
@export var car_mb2: Texture2D
@export var barrel: Texture2D

## Seconds each thumbnail is shown while cycling
@export var cycle_time: float = 0.08

var cycling: bool = true
var elapsed: float = 0.0
var index: int = 0

@onready var thumbs: Array[Texture2D] = [car_mb, car_mb2, barrel]


func _ready() -> void:
	texture = thumbs[index]
	MPF.server.add_event_handler("bonus_stage_picked_car_mb", _on_car_mb)
	MPF.server.add_event_handler("bonus_stage_picked_car_mb2", _on_car_mb2)
	MPF.server.add_event_handler("bonus_stage_picked_barrel", _on_barrel)


func _exit_tree() -> void:
	MPF.server.remove_event_handler("bonus_stage_picked_car_mb", _on_car_mb)
	MPF.server.remove_event_handler("bonus_stage_picked_car_mb2", _on_car_mb2)
	MPF.server.remove_event_handler("bonus_stage_picked_barrel", _on_barrel)


func _process(delta: float) -> void:
	if not cycling:
		return

	elapsed += delta
	if elapsed >= cycle_time:
		elapsed = 0.0
		index = (index + 1) % thumbs.size()
		texture = thumbs[index]


func _on_car_mb(_payload: Dictionary = {}) -> void:
	_stop_on(car_mb)


func _on_car_mb2(_payload: Dictionary = {}) -> void:
	_stop_on(car_mb2)


func _on_barrel(_payload: Dictionary = {}) -> void:
	_stop_on(barrel)


func _stop_on(thumb: Texture2D) -> void:
	cycling = false
	texture = thumb

	# Blink the picked thumbnail a few times
	var tween: Tween = create_tween().set_loops(4)
	tween.tween_property(self, "modulate", Color(2, 2, 2), 0.0)
	tween.tween_interval(0.08)
	tween.tween_property(self, "modulate", Color.WHITE, 0.0)
	tween.tween_interval(0.08)
