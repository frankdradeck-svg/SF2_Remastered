extends Control
## M. Bison VUK videos, back to back: VukInitial, a random Waiting,
## VukWaiting, then random Waitings until the slide is removed.
## Any video player here whose name starts with "Waiting" is in the mix.

var _order: Array = []
var _waiting: Array = []
var _last_waiting: Node = null


func _ready() -> void:
	for video in get_children():
		video.finished.connect(_play_next)
		if video.name.begins_with("Waiting"):
			_waiting.append(video)
	_order = [$VukInitial, _pick_waiting(), $VukWaiting]
	_play_next()


func _play_next() -> void:
	var video: VideoStreamPlayer = _pick_waiting() if _order.is_empty() else _order.pop_front()
	# On top of the last one, so its final frame covers the changeover
	move_child(video, -1)
	video.show()
	video.play()


# Never the same one twice in a row
func _pick_waiting() -> Node:
	var choices: Array = _waiting.filter(func(v): return v != _last_waiting)
	_last_waiting = choices.pick_random() if choices else _waiting[0]
	return _last_waiting
