extends Node2D
## One dot matrix digit that flips over to change its number.
## Dots are drawn from assets/match/match_dots.png: one column per digit
## color (0-9), then white.

const DOTS: Texture2D = preload("res://assets/match/match_dots.png")
const DOT_CELL := Vector2(14, 12)
const DOT_WHITE := 10

## Columns that are lit in each of the 8 rows, top to bottom.
const DIGITS := [
	["2345", "1256", "0167", "0167", "0167", "0167", "1256", "2345"],
	["345", "45", "45", "45", "45", "45", "45", "45"],
	["123456", "0167", "67", "456", "234", "123", "012", "01234567"],
	["123456", "0167", "67", "456", "67", "67", "0167", "123456"],
	["456", "3456", "2356", "1256", "0156", "01234567", "56", "56"],
	["01234567", "01", "01", "0123456", "67", "67", "0167", "123456"],
	["45", "34", "23", "123456", "0167", "0167", "0167", "123456"],
	["1234567", "67", "56", "45", "34", "23", "12", "01"],
	["123456", "0167", "0167", "123456", "0167", "0167", "0167", "123456"],
	["123456", "0167", "0167", "0167", "123456", "45", "34", "23"],
]

## Distance between dots, and how far each row leans left of the one above.
@export var spacing := Vector2(56, 45)
@export var lean := 9.4
@export var dot_scale := 3.6
## Distance to the viewer. Lower = dots swell more as they swing past.
@export var depth := 620.0

var number := 0
## Flip angle in radians. 0 = facing the player, PI / 2 = edge on.
var angle := 0.0
var white := false


func show_number(new_number: int, new_angle: float, is_white: bool) -> void:
	if number == new_number and angle == new_angle and white == is_white:
		return
	number = new_number
	angle = new_angle
	white = is_white
	queue_redraw()


func _draw() -> void:
	var dots := []
	for row in 8:
		var y := (row - 3.5) * spacing.y
		for column in DIGITS[number][row]:
			var x := (int(column) - 3.5) * spacing.x - (row - 3.5) * lean
			dots.append(Vector3(x, y * cos(angle), y * sin(angle)))
	# Far dots first, so near ones cover them
	dots.sort_custom(func(a, b): return a.z < b.z)
	var source := Rect2(Vector2((DOT_WHITE if white else number) * DOT_CELL.x, 0), DOT_CELL)
	for dot in dots:
		var zoom: float = depth / (depth - dot.z)
		var size := DOT_CELL * dot_scale * zoom
		draw_texture_rect_region(DOTS, Rect2(Vector2(dot.x, dot.y) - size / 2.0, size), source)
