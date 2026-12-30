extends MPFProgress
## Progress bar for the field HUD. Each gain flashes the bar and shows the new
## section in chunk_color, then the bar fills into it. A full bar pulses.

## The bar itself.
@export var fill_color := Color("1f6fe0")
## The empty part of the bar. The last two digits are the opacity (80 = 50%).
@export var track_color := Color("80808080")
## The section just gained, before the bar fills into it.
@export var chunk_color := Color("f0202c")
## Pulses over a full bar.
@export var pulse_color := Color("f0202c")
## Edge around a full bar.
@export var glow_color := Color("c8141e")
## Seconds the new section shows before the bar fills into it.
@export var hold_time := 0.25
## Seconds the bar takes to fill.
@export var fill_time := 0.2
## Seconds per pulse while the bar is full. 0 turns the pulse off.
@export var pulse_time := 0.9

var _target := 0.0
var _flash := 0.0
var _full_time := 0.0
var _live := false
var _tween: Tween

func _ready() -> void:
	# The scene has step 1 and rounded on, which would make the fill jump.
	step = 0.01
	rounded = false
	add_theme_stylebox_override("background", _flat(track_color))
	add_theme_stylebox_override("fill", _flat(fill_color))
	super()
	_live = true  # no animation for the value the slide loads with

func _flat(color: Color) -> StyleBoxFlat:
	var box := StyleBoxFlat.new()
	box.bg_color = color
	return box

func update_text(value2) -> void:
	var new_value: float = 0.0 if value2 == null else float(value2)
	new_value = clampf(new_value, min_value, max_value)
	if _live and is_equal_approx(new_value, _target):
		return
	var went_up := new_value > _target
	_target = new_value
	if _tween:
		_tween.kill()
	if not _live or not went_up:
		value = new_value
		_set_flash(0.0)
		return
	_set_flash(1.0)
	_tween = create_tween()
	_tween.tween_method(_set_flash, 1.0, 0.0, hold_time)
	_tween.tween_property(self, "value", new_value, fill_time)

func _process(delta: float) -> void:
	if pulse_time > 0.0 and value >= max_value:
		_full_time += delta
		queue_redraw()
	elif _full_time > 0.0:
		_full_time = 0.0
		queue_redraw()

func _set_flash(amount: float) -> void:
	_flash = amount
	queue_redraw()

func _draw() -> void:
	var from_x := size.x * ratio
	var to_x := size.x * inverse_lerp(min_value, max_value, _target)
	if to_x > from_x:
		draw_rect(Rect2(from_x, 0, to_x - from_x, size.y), chunk_color)
	if _flash > 0.0:
		draw_rect(Rect2(0, 0, to_x, size.y), Color(1, 1, 1, _flash * 0.6))
	if _full_time > 0.0:
		var pulse := 0.5 - 0.5 * cos(_full_time * TAU / pulse_time)
		var bar := Rect2(Vector2.ZERO, size)
		var glow := 1.5 + 2.5 * pulse
		draw_rect(bar, Color(pulse_color, pulse * 0.75))
		draw_rect(bar.grow(glow / 2.0), Color(glow_color, 0.25 + 0.65 * pulse), false, glow)
