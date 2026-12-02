extends Node3D

const MAX_FENCE_HP := 100
const ZOMBIE_SPEED := 1.25
const ZOMBIE_HP := 3

var fence_hp := MAX_FENCE_HP
var score := 0
var spawn_timer := 0.0
var game_over := false
var yaw := 0.0
var pitch := -0.08
var camera: Camera3D
var hud_label: Label
var message_label: Label
var zombies: Array[Node3D] = []
var hud_layer: CanvasLayer
var rng := RandomNumberGenerator.new()

func _ready() -> void:
	rng.randomize()
	_build_world()
	_build_player()
	_build_hud()
	_update_hud()
	_spawn_zombie()
	_spawn_zombie()

func _process(delta: float) -> void:
	if game_over:
		return
	spawn_timer += delta
	if spawn_timer >= 4.0:
		spawn_timer = 0.0
		_spawn_zombie()
	for zombie in zombies.duplicate():
		if not is_instance_valid(zombie):
			zombies.erase(zombie)
			continue
		var zscript = zombie
		if zombie.global_position.z >= 0.72:
			var attack_timer: float = float(zombie.get_meta("attack_timer", 0.0)) + delta
			zombie.set_meta("attack_timer", attack_timer)
			if attack_timer >= 1.25:
				zombie.set_meta("attack_timer", 0.0)
				fence_hp = maxi(0, fence_hp - 1)
				_update_hud()
				if fence_hp <= 0:
					_end_game()
		else:
			zombie.global_position.z += ZOMBIE_SPEED * delta
			zombie.look_at(Vector3(0, 0.8, 0), Vector3.UP)

func _build_world() -> void:
	var environment := WorldEnvironment.new()
	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	env.sky = Sky.new()
	var sky_material := ProceduralSkyMaterial.new()
	sky_material.sky_top_color = Color("#18253a")
	sky_material.sky_horizon_color = Color("#8392a0")
	sky_material.ground_bottom_color = Color("#202a31")
	sky_material.ground_horizon_color = Color("#687078")
	env.sky.sky_material = sky_material
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("#a9b8c9")
	env.ambient_light_energy = 0.7
	environment.environment = env
	add_child(environment)

	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-48, -25, 0)
	sun.light_energy = 1.1
	add_child(sun)

	_add_box("Ground", Vector3(0, -0.25, -5), Vector3(24, 0.5, 42), Color("#39464a"))
	for i in range(14):
		_add_box("GroundMark", Vector3(-10.5 + i * 1.6, 0.012, -5), Vector3(0.035, 0.02, 34), Color("#52605c"))

	# A sturdy, stylized barrier made from simple wooden-looking blocks.
	for x in range(-7, 8, 2):
		_add_box("FencePost", Vector3(x, 1.1, 0), Vector3(0.22, 2.2, 0.28), Color("#8b6845"))
	_add_box("FenceRail", Vector3(0, 1.65, 0), Vector3(15, 0.22, 0.32), Color("#a47a4d"))
	_add_box("FenceRail", Vector3(0, 0.65, 0), Vector3(15, 0.22, 0.32), Color("#a47a4d"))
	for x in range(-7, 8):
		_add_box("FenceSlat", Vector3(x, 1.12, 0), Vector3(0.12, 1.1, 0.25), Color("#98734d"))

	# Background silhouettes.
	for i in range(9):
		var tree := _make_mesh("Tree", CylinderMesh.new(), Vector3(0.35, 2.5, 0.35), Color("#263d37"))
		tree.position = Vector3(-11 + i * 2.8, 1.2, -19 - rng.randf_range(0, 4))
		add_child(tree)

func _build_player() -> void:
	var player := Node3D.new()
	player.name = "Player"
	player.position = Vector3(0, 1.6, 6.2)
	add_child(player)
	camera = Camera3D.new()
	camera.current = true
	camera.fov = 76
	camera.rotation = Vector3(pitch, yaw, 0)
	player.add_child(camera)
	# Bright arcade blaster model, not a realistic firearm.
	var blaster := _make_mesh("ArcadeBlaster", BoxMesh.new(), Vector3(0.22, 0.18, 0.65), Color("#5dd6c0"))
	blaster.position = Vector3(0.38, -0.28, -0.7)
	camera.add_child(blaster)

func _build_hud() -> void:
	hud_layer = CanvasLayer.new()
	add_child(hud_layer)
	var panel := PanelContainer.new()
	panel.position = Vector2(18, 18)
	panel.custom_minimum_size = Vector2(310, 82)
	hud_layer.add_child(panel)
	var column := VBoxContainer.new()
	panel.add_child(column)
	hud_label = Label.new()
	hud_label.add_theme_font_size_override("font_size", 22)
	column.add_child(hud_label)
	message_label = Label.new()
	message_label.text = "Tap to blast • Swipe to aim • Defend the fence"
	message_label.add_theme_font_size_override("font_size", 17)
	column.add_child(message_label)
	var blast := Button.new()
	blast.text = "BLAST"
	blast.position = Vector2(0, 0)
	blast.anchor_left = 1.0
	blast.anchor_right = 1.0
	blast.anchor_top = 1.0
	blast.anchor_bottom = 1.0
	blast.offset_left = -150
	blast.offset_right = -24
	blast.offset_top = -100
	blast.offset_bottom = -28
	blast.add_theme_font_size_override("font_size", 24)
	blast.pressed.connect(_shoot)
	hud_layer.add_child(blast)

func _update_hud() -> void:
	if is_instance_valid(hud_label):
		hud_label.text = "FENCE: %d / 100 HP     SCORE: %d" % [fence_hp, score]

func _spawn_zombie() -> void:
	if game_over:
		return
	var zombie := Node3D.new()
	zombie.name = "ZombieRig"
	zombie.position = Vector3(rng.randf_range(-6.5, 6.5), 0, -17)
	zombie.set_meta("health", 3)
	zombie.set_meta("attack_timer", 0.0)
	var skin := Color("#83a77a")
	var body := _make_mesh("Body", CapsuleMesh.new(), Vector3(0.72, 1.25, 0.55), skin)
	body.position.y = 0.95
	zombie.add_child(body)
	var head := _make_mesh("Head", SphereMesh.new(), Vector3(0.58, 0.58, 0.58), Color("#a5bd8c"))
	head.position = Vector3(0, 1.85, 0)
	zombie.add_child(head)
	for side in [-1.0, 1.0]:
		var arm := _make_mesh("Arm", CapsuleMesh.new(), Vector3(0.2, 0.8, 0.2), skin)
		arm.position = Vector3(side * 0.48, 1.05, -0.08)
		arm.rotation.z = side * -0.35
		zombie.add_child(arm)
		var eye := _make_mesh("Eye", SphereMesh.new(), Vector3(0.07, 0.07, 0.07), Color("#252b2b"))
		eye.position = Vector3(side * 0.13, 1.9, -0.25)
		zombie.add_child(eye)
	add_child(zombie)
	zombies.append(zombie)

func _shoot() -> void:
	if game_over:
		return
	var from := camera.global_position
	var direction := -camera.global_transform.basis.z
	var query := PhysicsRayQueryParameters3D.create(from, from + direction * 35.0)
	query.collide_with_areas = true
	# Aim assist checks the visible zombie rigs along the shot line.
	var target: Node3D
	var best_distance := 35.0
	for zombie in zombies:
		if not is_instance_valid(zombie):
			continue
		var to_target := zombie.global_position + Vector3.UP * 1.2 - from
		var distance := to_target.length()
		var alignment := direction.dot(to_target.normalized())
		if alignment > 0.985 and distance < best_distance:
			best_distance = distance
			target = zombie
	if target:
		var health: int = int(target.get_meta("health", 3)) - 1
		target.set_meta("health", health)
		if health <= 0:
			target.queue_free()
			zombies.erase(target)
			score += 1
			_update_hud()
	if is_instance_valid(message_label):
		message_label.text = "Arcade energy blast!"

func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion and Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT):
		yaw -= event.relative.x * 0.003
		pitch = clampf(pitch - event.relative.y * 0.003, -0.65, 0.45)
		camera.rotation = Vector3(pitch, yaw, 0)
	elif event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT:
		_shoot()
	elif event is InputEventScreenTouch and event.pressed:
		_shoot()
	elif event is InputEventScreenDrag:
		yaw -= event.relative.x * 0.004
		pitch = clampf(pitch - event.relative.y * 0.004, -0.65, 0.45)
		camera.rotation = Vector3(pitch, yaw, 0)

func _end_game() -> void:
	game_over = true
	message_label.text = "THE FENCE FELL • Tap BLAST to restart"
	var restart := Button.new()
	restart.text = "RESTART"
	restart.position = Vector2(18, 118)
	restart.pressed.connect(_restart)
	hud_layer.add_child(restart)

func _restart() -> void:
	get_tree().reload_current_scene()

func _add_box(label: String, position_3d: Vector3, size_3d: Vector3, color: Color) -> MeshInstance3D:
	var mesh := BoxMesh.new()
	mesh.size = size_3d
	var instance := MeshInstance3D.new()
	instance.name = label
	instance.mesh = mesh
	instance.position = position_3d
	var material := StandardMaterial3D.new()
	material.albedo_color = color
	instance.material_override = material
	add_child(instance)
	return instance

func _make_mesh(label: String, mesh_resource: PrimitiveMesh, scale_3d: Vector3, color: Color) -> MeshInstance3D:
	var instance := MeshInstance3D.new()
	instance.name = label
	instance.mesh = mesh_resource
	instance.scale = scale_3d
	var material := StandardMaterial3D.new()
	material.albedo_color = color
	material.roughness = 0.9
	instance.material_override = material
	return instance
