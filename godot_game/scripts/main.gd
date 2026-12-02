extends Node2D

var title_label: Label
var info_label: Label

func _ready() -> void:
	var background := ColorRect.new()
	background.color = Color("#111827")
	background.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(background)

	var panel := VBoxContainer.new()
	panel.position = Vector2(80, 90)
	panel.size = Vector2(1120, 500)
	panel.add_theme_constant_override("separation", 24)
	add_child(panel)

	title_label = Label.new()
	title_label.text = "TORIUS PROJECT"
	title_label.add_theme_font_size_override("font_size", 48)
	title_label.add_theme_color_override("font_color", Color("#8bdb9b"))
	panel.add_child(title_label)

	info_label = Label.new()
	info_label.text = "Your Godot game starts here. This is a clean starter scene."
	info_label.add_theme_font_size_override("font_size", 22)
	info_label.add_theme_color_override("font_color", Color("#e5e7eb"))
	panel.add_child(info_label)

	var start_button := Button.new()
	start_button.text = "Start"
	start_button.custom_minimum_size = Vector2(180, 56)
	start_button.pressed.connect(_on_start_pressed)
	panel.add_child(start_button)

func _on_start_pressed() -> void:
	info_label.text = "Game loop ready. Tell Torius what we should build next."
