extends MPFSlide
## End of game match. The match_spin event (custom_code/match_mode.py) carries
## the number, who has it and which character to show; this slide does the rest.

## Character art: frames are 552x512, 5 across, in assets/match/match_<name>.webp.
## "idle" and "win" are [frame, seconds] in order. Idle repeats. Win plays once,
## then repeats from "win_loop" (the last frame to just hold it).
const CHARACTERS := {
	"ryu": {
		"texture": preload("res://assets/match/match_ryu.webp"),
		"idle": [[0, 0.133], [1, 0.133], [2, 0.133], [3, 0.133]],
		"win": [[4, 0.07], [5, 0.07], [6, 0.13], [7, 0.1], [8, 0.07], [9, 0.07],
			[10, 0.07], [11, 0.07], [12, 0.07], [13, 0.07], [14, 1.0]],
		"win_loop": 10,
	},
	"akuma": {
		"texture": preload("res://assets/match/match_akuma.webp"),
		"idle": [[0, 1.0]],
		"win": [[1, 0.07], [2, 0.03], [3, 0.07], [4, 0.07], [5, 0.07],
			[6, 0.067], [7, 0.067], [8, 0.067], [9, 0.067],
			[10, 0.067], [11, 0.067], [12, 0.067], [13, 0.067]],
		"win_loop": 5,
	},
	"mbison": {
		"texture": preload("res://assets/match/match_mbison.webp"),
		"idle": [[0, 0.1], [1, 0.1]],
		"win": [[2, 0.07], [3, 0.1], [4, 0.1], [5, 0.17], [6, 0.07], [7, 1.0]],
		"win_loop": 5,
	},
}

## How long before the end of the spin the left digit stops.
@export var left_stops_early := 1.2
## Flips per second at the start of the spin and just before a digit stops.
@export var flips_start := 9.0
@export var flips_end := 1.6
## White flash when a digit stops.
@export var land_flash := 0.12
## On a match, the number and the winning scores blink at this rate.
@export var blinks_per_second := 4.0
@export var score_blink_color := Color(1, 0.85, 0)
## Each digit has its own flip sound, so the left one can sound a little lower.
@export var left_flip_pitch := 0.85

var _time := -1.0
var _spin_seconds := 5.0
var _winner := 0
var _has_match := false
var _character: Dictionary = {}
var _winning_scores: Array[Label] = []
var _rolls := [[], []]
## Last number each digit showed (position in _rolls), and whether it has stopped.
var _shown := [0, 0]
var _stopped := [false, false]

@onready var _fighter: Sprite2D = $Fighter
@onready var _digits := [$Tens, $Ones]
@onready var _flip_sounds := [$TensFlip, $OnesFlip]
@onready var _lock_sound: AudioStreamPlayer = $Lock
@onready var _scores: Array[Label] = [$HUD/Score1, $HUD/Score2, $HUD/Score3, $HUD/Score4]


func action_update(settings: Dictionary, kwargs: Dictionary = {}) -> void:
	super(settings, kwargs)
	if _time < 0.0 and kwargs.has("winner_number"):
		_start(kwargs)


func _start(kwargs: Dictionary) -> void:
	_winner = int(kwargs["winner_number"])
	_has_match = int(kwargs.get("winners", 0)) > 0
	_spin_seconds = float(kwargs.get("spin_seconds", 5))
	_character = CHARACTERS.get(kwargs.get("match_character", "ryu"), CHARACTERS["ryu"])
	for i in _scores.size():
		if str(kwargs.get("match_number%d_won" % i, false)).to_lower() == "true":
			_winning_scores.append(_scores[i])
	_fighter.texture = _character["texture"]
	_fighter.vframes = int(_fighter.texture.get_height() / 512.0)
	_plan_rolls()
	_flip_sounds[0].pitch_scale = left_flip_pitch
	_time = 0.0
	_update_slide()


## Pick the numbers each digit shows on the way, never the same twice in a row.
func _plan_rolls() -> void:
	for d in 2:
		var final := (_winner / 10) if d == 0 else (_winner % 10)
		var numbers := [final]
		for i in _flip_count(d):
			var next := randi_range(0, 8)
			if next >= numbers[0]:
				next += 1
			numbers.push_front(next)
		_rolls[d] = numbers


func _stop_time(d: int) -> float:
	return _spin_seconds - (left_stops_early if d == 0 else 0.0)


func _flip_count(d: int) -> int:
	return roundi(_stop_time(d) * (flips_start + 2.0 * flips_end) / 3.0)


## Flips done so far: quick at first, slowing down, exactly done at the stop time.
func _flips(d: int) -> float:
	var t := clampf(_time / _stop_time(d), 0.0, 1.0)
	var slow := flips_end * _stop_time(d)
	var total := float(_flip_count(d))
	return slow * t + (total - slow) * (1.0 - pow(1.0 - t, 3.0))


func _process(delta: float) -> void:
	if _time < 0.0:
		return
	_time += delta
	_update_slide()


func _update_slide() -> void:
	var since_landing := _time - _spin_seconds
	var landed := since_landing >= 0.0
	var blink := landed and _has_match \
			and fmod(since_landing * blinks_per_second, 1.0) < 0.5

	for d in 2:
		var done := _time >= _stop_time(d)
		var white := blink or (done and _time < _stop_time(d) + land_flash)
		if done:
			if not _stopped[d]:
				_stopped[d] = true
				_lock_sound.play()
			_digits[d].show_number(_rolls[d][-1], 0.0, white)
			continue
		# Number changes when the digit is edge on, half way through a flip
		var flips := _flips(d)
		var index := mini(roundi(flips), _rolls[d].size() - 1)
		if index != _shown[d]:
			_shown[d] = index
			_flip_sounds[d].play()
		_digits[d].show_number(_rolls[d][index], (flips - roundf(flips)) * PI, false)

	for score in _winning_scores:
		if landed:
			score.modulate = score_blink_color if blink else Color.WHITE

	if landed and _has_match:
		_fighter.frame = _frame_at(_character["win"], since_landing, _character["win_loop"])
	else:
		_fighter.frame = _frame_at(_character["idle"], _time, 0)


func _frame_at(frames: Array, time: float, loop_from: int) -> int:
	var loop_length := 0.0
	var i := 0
	while time >= frames[i][1]:
		time -= frames[i][1]
		i += 1
		if i >= frames.size():
			i = loop_from
			if loop_length == 0.0:
				for f in range(loop_from, frames.size()):
					loop_length += frames[f][1]
				time = fmod(time, loop_length)
	return frames[i][0]
