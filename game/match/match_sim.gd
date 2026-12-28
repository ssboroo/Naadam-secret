class_name MatchSim
extends RefCounted

const MAP_HALF := 40.0
const WALK_SPEED := 2.2
const JOG_SPEED := 3.4
const SPRINT_SPEED := 5.6
const PANIC_SPEED := 5.4
const CARRY_SPEED := 0.70
const PRIZE_SPEED := 0.90
const INTERACT_RANGE := 2.6
const GRAB_RANGE := 2.0
const BUMP_RANGE := 1.8
const ROUND_SECONDS := 480.0
const ASSIGN_SECONDS := 5.0
const TRANSFORM_TIME := 1.2
const TRANSFORM_COOLDOWN := 8.0
const BUMP_COOLDOWN := 25.0
const CHAT_RANGE := 12.0
const NPC_RADIUS := 0.42
const MIN_PLAYERS := 2

const CROWD_TYPES := [
	"wrestler", "grandfather_blue", "woman_green", "archer",
	"horse_trainer", "khuushuur_seller", "young_man", "young_woman",
]

var phase: String = "waiting"
var time_left: float = ROUND_SECONDS
var assign_left: float = ASSIGN_SECONDS
var panic_left: float = 0.0
var panic_origin := Vector2.ZERO
var wrong_arrests: int = 0
var arrest_chances: int = 3
var objectives_needed: int = 1
var winner: String = ""
var win_reason: String = ""
var tick: int = 0
var players: Dictionary = {}
var npcs: Array = []
var treasures: Array = []
var dropped: Array = []
var events: Array = []
var practice: bool = false
var forced_role: String = ""
var host_id: int = 0
var rng := RandomNumberGenerator.new()
var map_id: String = "stadium"
var map: Dictionary = {}
var settings: Dictionary = {}
var whistle_pos := Vector2.ZERO
var whistle_left: float = 0.0
var used_actor_ids: Dictionary = {}
var last_roles: Dictionary = {}
var jail_lock: float = 0.0

var escape_pos := Vector2(-32, -30)
var craft_spots: Array = []
var wrap_spots: Array = []
var detention_pos := Vector2(24, -28)
var police_post := Vector2(0, -30)

func _init(seed: int = 1) -> void:
	rng.seed = seed
	settings = default_settings()
	_load_map(str(settings.map))
	_reset_world()

static func default_settings() -> Dictionary:
	return {
		"map": "stadium",
		"round_seconds": ROUND_SECONDS,
		"police_count": 0,
		"objective_count": 0,
		"fake_threshold": 0.6,
		"easy": true,
		"ally_markers": true,
		"type_lock": false,
	}

func apply_settings(peer_id: int, incoming: Dictionary) -> void:
	if phase != "waiting" and phase != "results":
		return
	if host_id != 0 and peer_id != host_id:
		return
	if incoming.has("map"):
		var mid := str(incoming.map)
		if mid == "random" or MapCatalog.IDS.has(mid):
			settings.map = mid
	if incoming.has("round_seconds"):
		settings.round_seconds = clampf(float(incoming.round_seconds), 300.0, 720.0)
	if incoming.has("police_count"):
		settings.police_count = clampi(int(incoming.police_count), 0, 3)
	if incoming.has("objective_count"):
		settings.objective_count = clampi(int(incoming.objective_count), 0, 3)
	if incoming.has("fake_threshold"):
		settings.fake_threshold = clampf(float(incoming.fake_threshold), 0.4, 0.9)
	if incoming.has("easy"):
		settings.easy = bool(incoming.easy)
	if incoming.has("ally_markers"):
		settings.ally_markers = bool(incoming.ally_markers)
	if incoming.has("type_lock"):
		settings.type_lock = bool(incoming.type_lock)

func _load_map(requested: String) -> void:
	map_id = MapCatalog.resolve(requested, rng)
	map = MapCatalog.load_map(map_id)
	escape_pos = _vec(map.get("escape", [-32, -30]))
	detention_pos = _vec(map.get("detention", [24, -28]))
	police_post = _vec(map.get("police_post", [0, -30]))
	craft_spots = map.get("craft", [])
	wrap_spots = map.get("wrap", [])

func _vec(pair: Variant) -> Vector2:
	var arr: Array = pair
	return Vector2(float(arr[0]), float(arr[1]))

func _reset_world() -> void:
	treasures.clear()
	dropped.clear()
	used_actor_ids.clear()
	for def in map.get("prizes", []):
		var pos := _vec(def.pos)
		treasures.append({
			"id": str(def.id),
			"name_key": str(def.name_key),
			"x": pos.x,
			"z": pos.y,
			"stolen": false,
			"delivered": false,
			"quality": 1.0,
			"found": false,
			"carrier": 0,
		})
	npcs.clear()
	var types := _crowd_roster()
	for i in types.size():
		npcs.append(_make_npc(i, str(types[i])))

func _crowd_roster() -> Array:
	var weights: Dictionary = map.get("weights", {})
	var roster: Array = []
	for type_id in CROWD_TYPES:
		var n := int(weights.get(type_id, 6))
		if n < 6:
			n = 6
		for _i in n:
			roster.append(type_id)
	var want := int(map.get("npc_count", 64))
	while roster.size() > want and roster.size() > CROWD_TYPES.size() * 6:
		roster.pop_back()
	roster.shuffle()
	return roster

func _make_npc(i: int, type_id: String) -> Dictionary:
	var half := float(map.get("half", 40)) - 8.0
	var home := Vector2(rng.randf_range(-half, half), rng.randf_range(-half, half))
	home = _free_point(home)
	return {
		"id": _new_actor_id(),
		"kind": "npc",
		"type": type_id,
		"x": home.x,
		"z": home.y,
		"y": 0.0,
		"yaw": rng.randf() * TAU,
		"home_x": home.x,
		"home_z": home.y,
		"tx": home.x,
		"tz": home.y,
		"state": "wander",
		"anim": "idle",
		"wait": rng.randf_range(0.4, 2.5),
		"carried_by": 0,
		"emote": "",
		"emote_t": 0.0,
		"puff": 0.0,
	}

func _new_actor_id() -> int:
	var id := rng.randi_range(20000, 90000)
	while used_actor_ids.has(id):
		id = rng.randi_range(20000, 90000)
	used_actor_ids[id] = true
	return id

func add_player(peer_id: int, nickname: String, bot: bool = false) -> Dictionary:
	if host_id == 0 and not bot:
		host_id = peer_id
	var spawn := _free_point(Vector2(rng.randf_range(-6, 6), rng.randf_range(-16, -10)))
	var p := {
		"id": peer_id,
		"actor": _new_actor_id(),
		"name": nickname.substr(0, 18),
		"x": spawn.x,
		"z": spawn.y,
		"y": 0.0,
		"vy": 0.0,
		"yaw": 0.0,
		"mx": 0.0,
		"mz": 0.0,
		"sprint": false,
		"role": "",
		"type": "young_man",
		"bot": bot,
		"ready": bot,
		"jailed": false,
		"carried_by": 0,
		"carrying_actor": 0,
		"connected": true,
		"ghost": false,
		"carrying": "",
		"wrapped": false,
		"has_cloth": false,
		"observed": {},
		"fakes": {},
		"disguises_used": [],
		"transform_cd": 0.0,
		"transform_t": 0.0,
		"pending_type": "",
		"bump_cd": 0.0,
		"inspect_cd": 0.0,
		"whistle_cd": 0.0,
		"suspicion": 0.0,
		"emote": "",
		"emote_t": 0.0,
		"speech": "",
		"speech_t": 0.0,
		"puff": 0.0,
		"anim": "idle",
		"craft_tid": "",
		"craft_pattern": [],
		"escape_done": 0,
		"escape_need": 5,
		"open_t": 0.0,
		"swaps": 0,
		"crafts": 0,
		"rescues": 0,
		"jailbreaks": 0,
		"jails": 0,
		"fakes_found": 0,
		"deliveries": 0,
		"blend": "",
	}
	players[peer_id] = p
	return p

func remove_player(peer_id: int) -> void:
	if not players.has(peer_id):
		return
	var p: Dictionary = players[peer_id]
	if phase == "playing" or phase == "assign":
		_drop_prize(p)
		if p.carrying_actor != 0:
			_release_carried(p, false)
		if practice:
			p.connected = false
			p.bot = true
			p.ghost = false
			_push_event({"e": "disconnect", "to": 0})
		else:
			p.connected = false
			p.ghost = true
			p.mx = 0
			p.mz = 0
			_push_event({"e": "disconnect", "to": peer_id})
	else:
		players.erase(peer_id)
		if host_id == peer_id:
			host_id = 0
			for other in players.values():
				if not other.bot:
					host_id = other.id
					break

func set_input(peer_id: int, mx: float, mz: float, sprint: bool, yaw: float = 0.0) -> void:
	if not players.has(peer_id):
		return
	var p: Dictionary = players[peer_id]
	if p.jailed or p.carried_by != 0 or p.ghost:
		return
	var v := Vector2(mx, mz)
	if v.length() > 1.0:
		v = v.normalized()
	p.mx = v.x
	p.mz = v.y
	p.sprint = sprint
	if absf(yaw) > 0.001:
		p.yaw = yaw

func set_ready(peer_id: int, ready: bool) -> void:
	if players.has(peer_id):
		players[peer_id].ready = ready

func all_ready() -> bool:
	if players.size() < (1 if practice else MIN_PLAYERS):
		return false
	for p in players.values():
		if not p.ready:
			return false
	return true

func start_round() -> void:
	if phase != "waiting" and phase != "results":
		return
	_load_map(str(settings.map))
	_reset_world()
	_assign_roles()
	_assign_counts()
	phase = "assign"
	assign_left = ASSIGN_SECONDS
	time_left = float(settings.round_seconds)
	winner = ""
	win_reason = ""
	wrong_arrests = 0
	panic_left = 0.0
	whistle_left = 0.0
	jail_lock = 0.0
	var crowd_spawns: Array = map.get("spawns", [[0, 0]])
	for p in players.values():
		p.jailed = false
		p.carried_by = 0
		p.carrying_actor = 0
		p.carrying = ""
		p.wrapped = false
		p.has_cloth = false
		p.observed = {}
		p.fakes = {}
		p.disguises_used = []
		p.transform_cd = 0.0
		p.transform_t = 0.0
		p.pending_type = ""
		p.bump_cd = 0.0
		p.suspicion = 0.0
		p.ghost = false if p.connected or practice else p.ghost
		p.ready = p.bot
		p.escape_done = 0
		p.escape_need = 5
		p.craft_tid = ""
		p.craft_pattern = []
		p.swaps = 0
		p.crafts = 0
		p.rescues = 0
		p.jailbreaks = 0
		p.jails = 0
		p.fakes_found = 0
		p.deliveries = 0
		p.y = 0.0
		if p.role == "guard":
			p.type = "police"
			var post := _free_point(police_post + Vector2(rng.randf_range(-1.5, 1.5), rng.randf_range(-1.5, 1.5)))
			p.x = post.x
			p.z = post.y
		else:
			p.type = "young_man"
			var spot := _vec(crowd_spawns[rng.randi() % crowd_spawns.size()])
			spot = _free_point(spot + Vector2(rng.randf_range(-1.5, 1.5), rng.randf_range(-1.5, 1.5)))
			p.x = spot.x
			p.z = spot.y

func _assign_counts() -> void:
	var n: int = players.size()
	var police := _default_police(n)
	if int(settings.police_count) > 0:
		police = clampi(int(settings.police_count), 1, maxi(1, n - 1))
	arrest_chances = _default_chances(n)
	objectives_needed = _default_objectives(n)
	if int(settings.objective_count) > 0:
		objectives_needed = clampi(int(settings.objective_count), 1, 3)
	# Role assignment already happened; counts only size the win rules.
	var _police := police

func _default_police(n: int) -> int:
	if n <= 4:
		return 1
	if n <= 7:
		return 2
	return 3

func _default_objectives(n: int) -> int:
	if n <= 3:
		return 1
	if n <= 6:
		return 2
	return 3

func _default_chances(n: int) -> int:
	if n <= 3:
		return 3
	if n <= 5:
		return 4
	if n <= 7:
		return 5
	return 6

func _assign_roles() -> void:
	var ids: Array = players.keys()
	ids.shuffle()
	var n: int = ids.size()
	var police_n := _default_police(n)
	if int(settings.police_count) > 0:
		police_n = clampi(int(settings.police_count), 1, maxi(1, n - 1))
	# Prefer giving a player the other side from last round.
	ids.sort_custom(func(a, b): return str(last_roles.get(a, "")) < str(last_roles.get(b, "")))
	var police_ids: Array = []
	for id in ids:
		if police_ids.size() >= police_n:
			break
		if str(last_roles.get(id, "")) != "guard":
			police_ids.append(id)
	for id in ids:
		if police_ids.size() >= police_n:
			break
		if not police_ids.has(id):
			police_ids.append(id)
	for id in ids:
		var role := "guard" if police_ids.has(id) else "thief"
		players[id].role = role
		last_roles[id] = role
	if practice and (forced_role == "guard" or forced_role == "thief"):
		var human_id := -1
		for id in ids:
			if not bool(players[id].get("bot", false)):
				human_id = int(id)
				players[id].role = forced_role
				last_roles[id] = forced_role
		# Keep the police count stable when practice forces the human role.
		var guards: Array = []
		var thieves: Array = []
		for id in ids:
			if str(players[id].role) == "guard":
				guards.append(id)
			else:
				thieves.append(id)
		while guards.size() > police_n:
			var drop := -1
			for id in guards:
				if int(id) != human_id:
					drop = int(id)
					break
			if drop < 0:
				break
			players[drop].role = "thief"
			last_roles[drop] = "thief"
			guards.erase(drop)
			thieves.append(drop)
		while guards.size() < police_n and thieves.size() > 0:
			var pick := -1
			for id in thieves:
				if int(id) != human_id:
					pick = int(id)
					break
			if pick < 0:
				break
			players[pick].role = "guard"
			last_roles[pick] = "guard"
			thieves.erase(pick)
			guards.append(pick)

func apply_action(peer_id: int, action: String, target: Variant = null) -> void:
	if not players.has(peer_id):
		return
	var p: Dictionary = players[peer_id]
	if phase != "playing" and phase != "assign":
		return
	if p.ghost:
		if action == "quickchat":
			_quickchat(p, str(target))
		return
	if p.jailed:
		if action == "escape_tap":
			_escape_tap(p)
		elif action == "quickchat":
			_quickchat(p, str(target))
		return
	if p.carried_by != 0:
		return
	if phase != "playing":
		return
	match action:
		"interact":
			_interact(p)
		"jump":
			_jump(p)
		"transform":
			_begin_transform(p, str(target))
		"blend":
			_blend(p)
		"bump":
			_bump(p)
		"grab":
			_grab(p, int(target) if target != null else 0)
		"drop":
			_drop_action(p)
		"wrap":
			_wrap(p)
		"inspect", "inspect_prize":
			_inspect_prize(p)
		"inspect_person":
			_inspect_person(p)
		"whistle":
			_whistle(p)
		"open_cell":
			p.open_t = 0.05
		"emote":
			p.emote = str(target)
			p.emote_t = 2.0
		"quickchat":
			_quickchat(p, str(target))
		"observe":
			_observe(p)
		"craft":
			_begin_craft(p)
		"craft_submit":
			_finish_craft(p, target)
		"craft_result":
			# Client scores are ignored. Quality comes only from the submitted pattern.
			_push_personal(p, {"e": "craft_rejected"})
		"swap":
			_swap(p)
		"escape":
			_deliver(p)
		"arrest":
			_grab(p, int(target) if target != null else 0)
		_:
			pass

func add_chat(peer_id: int, text: String, channel: String = "proximity") -> Array:
	var deliveries: Array = []
	if not players.has(peer_id):
		return deliveries
	var clean: String = text.strip_edges().substr(0, 80)
	if clean.is_empty():
		return deliveries
	var speaker: Dictionary = players[peer_id]
	if speaker.jailed and channel != "team":
		channel = "team"
	speaker.speech = clean
	speaker.speech_t = 4.0
	for other in players.values():
		if other.bot or not other.connected:
			continue
		var hear := false
		if channel == "radio" and speaker.role == "guard" and other.role == "guard":
			hear = true
		elif channel == "team" and other.role == speaker.role:
			hear = true
		elif channel == "proximity" and not speaker.jailed:
			var d: float = Vector2(speaker.x, speaker.z).distance_to(Vector2(other.x, other.z))
			if d <= CHAT_RANGE or other.id == speaker.id:
				hear = true
		if hear:
			deliveries.append({
				"peer": other.id,
				"actor": speaker.actor,
				"msg": clean,
				"channel": channel,
			})
	return deliveries

func tick_sim(dt: float) -> void:
	tick += 1
	events.clear()
	if phase == "assign":
		assign_left -= dt
		if assign_left <= 0.0:
			phase = "playing"
		return
	if phase != "playing":
		return
	time_left -= dt
	if jail_lock > 0.0:
		jail_lock -= dt
		if jail_lock <= 0.0 and _all_thieves_jailed():
			_finish("guards", "caught")
			return
	if panic_left > 0.0:
		panic_left -= dt
	if whistle_left > 0.0:
		whistle_left -= dt
	_tick_players(dt)
	_tick_npcs(dt)
	_tick_carried()
	_tick_bots(dt)
	_check_end()

func _tick_players(dt: float) -> void:
	for p in players.values():
		_decay_player(p, dt)
		if p.ghost or p.jailed or p.carried_by != 0:
			if p.jailed:
				p.x = detention_pos.x
				p.z = detention_pos.y
				p.anim = "idle"
			continue
		if p.transform_t > 0.0:
			p.transform_t -= dt
			p.anim = "transform"
			if p.transform_t <= 0.0:
				_finish_transform(p)
			continue
		if p.open_t > 0.0:
			_tick_open(p, dt)
		var moving: bool = Vector2(p.mx, p.mz).length() > 0.08
		var speed := _move_speed(p)
		if p.carrying_actor != 0:
			speed *= CARRY_SPEED
			p.sprint = false
		elif p.carrying != "":
			speed *= PRIZE_SPEED
			if p.sprint and p.wrapped:
				p.wrapped = false
		var step := Vector2(p.mx, p.mz) * speed * dt
		var next := _slide(Vector2(p.x, p.z), step)
		p.x = next.x
		p.z = next.y
		if moving:
			p.yaw = atan2(p.mx, p.mz)
			p.blend = ""
		_tick_jump(p, dt)
		if p.y > 0.05:
			p.anim = "jump"
		elif p.sprint and moving:
			p.anim = "run"
			if p.role == "thief":
				p.suspicion = minf(12.0, p.suspicion + dt * 1.4)
		elif moving:
			p.anim = "walk"
			p.suspicion = maxf(0.0, p.suspicion - dt * 0.2)
		elif p.blend != "":
			p.anim = p.blend
		else:
			p.anim = "idle"
		if p.carrying_actor != 0:
			p.anim = "carry"

func _decay_player(p: Dictionary, dt: float) -> void:
	if p.emote_t > 0.0:
		p.emote_t -= dt
		if p.emote_t <= 0.0:
			p.emote = ""
	if p.speech_t > 0.0:
		p.speech_t -= dt
		if p.speech_t <= 0.0:
			p.speech = ""
	if p.puff > 0.0:
		p.puff -= dt
	p.transform_cd = maxf(0.0, p.transform_cd - dt)
	p.bump_cd = maxf(0.0, p.bump_cd - dt)
	p.inspect_cd = maxf(0.0, p.inspect_cd - dt)
	p.whistle_cd = maxf(0.0, p.whistle_cd - dt)
	p.suspicion = maxf(0.0, p.suspicion - dt * 0.15)

func _move_speed(p: Dictionary) -> float:
	var mag: float = Vector2(p.mx, p.mz).length()
	if p.sprint:
		return SPRINT_SPEED
	if mag > 0.72:
		return JOG_SPEED * mag
	return WALK_SPEED * mag

func _tick_jump(p: Dictionary, dt: float) -> void:
	if p.y <= 0.0 and p.vy <= 0.0:
		p.y = 0.0
		p.vy = 0.0
		return
	p.vy -= 9.0 * dt
	p.y += p.vy * dt
	if p.y <= 0.0:
		p.y = 0.0
		p.vy = 0.0

func _jump(p: Dictionary) -> void:
	if p.role != "thief" and p.role != "guard":
		return
	if p.y > 0.05 or p.carrying_actor != 0:
		return
	p.vy = 3.4
	p.y = 0.05
	if p.role == "thief":
		p.suspicion = minf(12.0, p.suspicion + 3.0)
	_push_event({"e": "jump", "actor": p.actor, "x": p.x, "z": p.z, "public": true})

func _tick_npcs(dt: float) -> void:
	for npc in npcs:
		if npc.puff > 0.0:
			npc.puff -= dt
		if npc.carried_by != 0:
			continue
		if panic_left > 0.0 and Vector2(npc.x, npc.z).distance_to(panic_origin) < 25.0:
			npc.state = "panic"
			var away: Vector2 = Vector2(npc.x, npc.z) - panic_origin
			if away.length() < 0.1:
				away = Vector2(rng.randf_range(-1, 1), rng.randf_range(-1, 1))
			away = away.normalized()
			var nxt := _slide(Vector2(npc.x, npc.z), away * PANIC_SPEED * dt)
			npc.x = nxt.x
			npc.z = nxt.y
			npc.yaw = atan2(away.x, away.y)
			npc.anim = "run"
			continue
		npc.wait -= dt
		if str(npc.state) == "look":
			npc.yaw += dt * 0.7
			npc.anim = _npc_idle_anim(str(npc.type))
			if npc.wait <= 0.0:
				_choose_npc_goal(npc)
			continue
		var pos := Vector2(npc.x, npc.z)
		var target := Vector2(npc.tx, npc.tz)
		if pos.distance_to(target) < 0.45 or npc.wait <= 0.0:
			npc.state = "look"
			npc.wait = rng.randf_range(1.8, 4.2)
			npc.anim = "idle"
			continue
		var dir: Vector2 = Vector2(npc.tx, npc.tz) - pos
		if dir.length() > 0.08:
			dir = dir.normalized()
			var pace := WALK_SPEED
			var nxt2 := _slide(pos, dir * pace * dt)
			npc.x = nxt2.x
			npc.z = nxt2.y
			npc.yaw = atan2(dir.x, dir.y)
			npc.anim = "walk"
		else:
			npc.state = "look"
			npc.wait = rng.randf_range(1.8, 4.2)
			npc.anim = _npc_idle_anim(str(npc.type))

func _npc_idle_anim(type_id: String) -> String:
	match type_id:
		"wrestler":
			return "dance"
		"archer":
			return "watch"
		"khuushuur_seller":
			return "serve"
		"horse_trainer":
			return "watch"
		_:
			return "idle"

func _choose_npc_goal(npc: Dictionary) -> void:
	var spots: Array = map.get("spawns", [[0, 0]])
	var spot := _vec(spots[rng.randi() % spots.size()])
	npc.state = "wander"
	var half := float(map.get("half", 40)) - 8.0
	npc.tx = clampf(spot.x + rng.randf_range(-8, 8), -half, half)
	npc.tz = clampf(spot.y + rng.randf_range(-8, 8), -half, half)
	npc.wait = rng.randf_range(4.0, 8.0)
	if npc.type == "khuushuur_seller" and craft_spots.size() > 0:
		var stall := _vec(craft_spots[rng.randi() % craft_spots.size()])
		npc.tx = stall.x + rng.randf_range(-1.5, 1.5)
		npc.tz = stall.y + rng.randf_range(-1.5, 1.5)
	elif npc.type == "wrestler":
		npc.tx = rng.randf_range(-3, 3)
		npc.tz = rng.randf_range(-3, 3)
	elif npc.type == "horse_trainer":
		npc.tx = rng.randf_range(-18, 18)
		npc.tz = rng.randf_range(-6, 6)

func _tick_carried() -> void:
	for p in players.values():
		if p.carrying_actor == 0:
			continue
		var held_player := _player_by_actor(p.carrying_actor)
		if not held_player.is_empty():
			held_player.x = p.x - sin(p.yaw) * 0.55
			held_player.z = p.z - cos(p.yaw) * 0.55
			held_player.y = 0.9
			held_player.anim = "carried"
			continue
		var found := false
		for npc in npcs:
			if npc.id == p.carrying_actor:
				npc.x = p.x - sin(p.yaw) * 0.55
				npc.z = p.z - cos(p.yaw) * 0.55
				npc.y = 0.9
				npc.anim = "carried"
				found = true
				break
		if not found:
			p.carrying_actor = 0

func _tick_bots(_dt: float) -> void:
	for p in players.values():
		if not p.bot or p.jailed or p.carried_by != 0 or p.ghost:
			continue
		if p.role == "thief":
			_bot_thief(p)
		elif p.role == "guard":
			_bot_guard(p)

func _bot_thief(p: Dictionary) -> void:
	if p.carrying != "":
		_steer(p, escape_pos, false)
		if Vector2(p.x, p.z).distance_to(escape_pos) < INTERACT_RANGE:
			_deliver(p)
		return
	if p.transform_cd <= 0.0 and rng.randf() < 0.01:
		_begin_transform(p, CROWD_TYPES[rng.randi() % CROWD_TYPES.size()])
	var target_t: Variant = null
	for t in treasures:
		if not t.delivered and not t.stolen:
			target_t = t
			break
	if target_t == null:
		_steer(p, escape_pos, false)
		return
	var tid: String = target_t.id
	if not p.observed.get(tid, false):
		_steer(p, Vector2(target_t.x, target_t.z), false)
		if Vector2(p.x, p.z).distance_to(Vector2(target_t.x, target_t.z)) < INTERACT_RANGE:
			_observe(p)
		return
	if not p.fakes.has(tid):
		var craft := _nearest_point(p, craft_spots)
		_steer(p, craft, false)
		if Vector2(p.x, p.z).distance_to(craft) < INTERACT_RANGE:
			_begin_craft(p)
			_finish_craft(p, p.craft_pattern.duplicate())
		return
	_steer(p, Vector2(target_t.x, target_t.z), false)
	if Vector2(p.x, p.z).distance_to(Vector2(target_t.x, target_t.z)) < INTERACT_RANGE:
		_swap(p)

func _bot_guard(p: Dictionary) -> void:
	if p.carrying_actor != 0:
		_steer(p, detention_pos, false)
		if Vector2(p.x, p.z).distance_to(detention_pos) < 3.4:
			_book(p)
		return
	var suspect: Variant = null
	var best := 99.0
	for other in players.values():
		if other.role != "thief" or other.jailed or other.ghost:
			continue
		if other.suspicion < 4.0 and other.anim != "run" and other.anim != "jump":
			continue
		var d: float = Vector2(p.x, p.z).distance_to(Vector2(other.x, other.z))
		if d < best and d < 16.0:
			best = d
			suspect = other
	if suspect != null:
		_steer(p, Vector2(suspect.x, suspect.z), true)
		if Vector2(p.x, p.z).distance_to(Vector2(suspect.x, suspect.z)) < GRAB_RANGE:
			_grab(p, suspect.actor)
		return
	var t: Dictionary = treasures[tick % treasures.size()]
	_steer(p, Vector2(t.x + 1.6, t.z + 1.6), false)
	if Vector2(p.x, p.z).distance_to(Vector2(t.x, t.z)) < INTERACT_RANGE:
		_inspect_prize(p)

func _steer(p: Dictionary, dest: Vector2, sprint: bool) -> void:
	var dir: Vector2 = dest - Vector2(p.x, p.z)
	if dir.length() < 0.25:
		p.mx = 0
		p.mz = 0
		p.sprint = false
		return
	dir = dir.normalized()
	p.mx = dir.x
	p.mz = dir.y
	p.sprint = sprint

func _interact(p: Dictionary) -> void:
	if p.role == "guard":
		if p.carrying_actor != 0 and Vector2(p.x, p.z).distance_to(detention_pos) < 3.6:
			_book(p)
			return
		if _near_prize(p) != null:
			_inspect_prize(p)
			return
		_grab(p, 0)
		return
	if p.carrying != "" and Vector2(p.x, p.z).distance_to(escape_pos) < INTERACT_RANGE + 0.6:
		_deliver(p)
		return
	if _near_drop(p) != "":
		_pickup_drop(p)
		return
	if _near_wrap(p) and not p.has_cloth:
		p.has_cloth = true
		_push_personal(p, {"e": "cloth"})
		return
	var prize = _near_prize(p)
	if prize != null:
		if p.fakes.has(prize.id) and not prize.stolen and p.carrying == "":
			_swap(p)
		else:
			_observe(p)
		return
	if _near_craft(p):
		_begin_craft(p)
		return
	if Vector2(p.x, p.z).distance_to(detention_pos) < 3.8:
		p.open_t = 0.05

func _observe(p: Dictionary) -> void:
	if p.role != "thief":
		return
	var t = _near_prize(p)
	if t == null:
		return
	p.observed[t.id] = true
	p.suspicion = minf(12.0, p.suspicion + 2.0)
	_push_personal(p, {"e": "observe", "treasure": t.id})

func _begin_craft(p: Dictionary) -> void:
	if p.role != "thief" or not _near_craft(p):
		return
	var tid := _first_observed_uncrafted(p)
	if tid == "":
		_push_personal(p, {"e": "need_observe"})
		return
	var pattern: Array = []
	var length := 6 if bool(settings.easy) else 8
	for _i in length:
		pattern.append(rng.randi() % 4)
	p.craft_tid = tid
	p.craft_pattern = pattern
	_push_personal(p, {"e": "craft_start", "treasure": tid, "pattern": pattern, "easy": settings.easy})

func _finish_craft(p: Dictionary, submitted: Variant) -> void:
	if p.role != "thief" or p.craft_tid == "":
		return
	if not _near_craft(p) and not p.bot:
		return
	var taps: Array = []
	if typeof(submitted) == TYPE_ARRAY:
		taps = submitted
	var pattern: Array = p.craft_pattern
	var hits := 0
	var n: int = pattern.size()
	for i in n:
		if i < taps.size() and int(taps[i]) == int(pattern[i]):
			hits += 1
	var quality := 0.0 if n == 0 else float(hits) / float(n)
	if bool(settings.easy):
		quality = minf(1.0, quality + 0.08)
	quality = clampf(quality, 0.05, 1.0)
	var tid: String = p.craft_tid
	p.fakes[tid] = quality
	p.crafts += 1
	p.craft_tid = ""
	p.craft_pattern = []
	p.suspicion = minf(12.0, p.suspicion + 2.0)
	_push_personal(p, {"e": "craft_done", "treasure": tid, "quality": quality})

func _swap(p: Dictionary) -> void:
	if p.role != "thief" or p.carrying != "":
		return
	var t = _near_prize(p)
	if t == null or t.stolen or t.delivered:
		return
	if not p.fakes.has(t.id):
		_push_personal(p, {"e": "need_fake"})
		return
	t.stolen = true
	t.quality = float(p.fakes[t.id])
	t.carrier = p.id
	t.found = false
	p.carrying = t.id
	p.wrapped = false
	p.swaps += 1
	p.suspicion = minf(12.0, p.suspicion + 2.0)
	_push_personal(p, {"e": "swap", "treasure": t.id})
	_push_event({"e": "prize_taken", "treasure": t.id, "public": true})

func _deliver(p: Dictionary) -> void:
	if p.role != "thief" or p.carrying == "":
		return
	if Vector2(p.x, p.z).distance_to(escape_pos) > INTERACT_RANGE + 0.8:
		return
	for t in treasures:
		if t.id == p.carrying:
			t.delivered = true
			t.carrier = 0
			p.deliveries += 1
			_push_event({"e": "deliver", "treasure": t.id, "public": true})
			break
	p.carrying = ""
	p.wrapped = false

func _wrap(p: Dictionary) -> void:
	if p.role != "thief" or p.carrying == "":
		return
	if not p.has_cloth and not p.wrapped:
		_push_personal(p, {"e": "need_cloth"})
		return
	p.wrapped = not p.wrapped

func _drop_action(p: Dictionary) -> void:
	if p.role == "guard" and p.carrying_actor != 0:
		_release_carried(p, true)
		return
	if p.carrying != "":
		_drop_prize(p)

func _drop_prize(p: Dictionary) -> void:
	if p.carrying == "":
		return
	dropped.append({"id": p.carrying, "x": p.x, "z": p.z, "wrapped": p.wrapped})
	for t in treasures:
		if t.id == p.carrying:
			t.carrier = 0
	p.carrying = ""
	p.wrapped = false

func _pickup_drop(p: Dictionary) -> void:
	if p.role != "thief" or p.carrying != "":
		return
	for i in dropped.size():
		var item: Dictionary = dropped[i]
		if Vector2(p.x, p.z).distance_to(Vector2(item.x, item.z)) <= INTERACT_RANGE:
			p.carrying = str(item.id)
			p.wrapped = bool(item.wrapped)
			for t in treasures:
				if t.id == p.carrying:
					t.carrier = p.id
			dropped.remove_at(i)
			return

func _inspect_prize(p: Dictionary) -> void:
	if p.role != "guard":
		return
	var t = _near_prize(p)
	if t == null:
		return
	var poor: bool = bool(t.stolen) and float(t.quality) < float(settings.fake_threshold)
	if poor:
		t.found = true
		p.fakes_found += 1
	_push_personal(p, {"e": "inspect", "treasure": t.id, "poor": poor})

func _inspect_person(p: Dictionary) -> void:
	if p.role != "guard" or p.inspect_cd > 0.0:
		return
	var target := _nearest_actor(p, 3.0, true)
	if target.is_empty():
		return
	p.inspect_cd = 10.0
	var hint := "calm"
	var bundled := false
	if str(target.kind) == "player":
		var other := _player_by_actor(int(target.id))
		if not other.is_empty():
			bundled = other.carrying != "" and other.wrapped
			if other.suspicion >= 5.0:
				hint = "hurried"
	_push_personal(p, {"e": "inspect_person", "hint": hint, "bundle": bundled})

func _whistle(p: Dictionary) -> void:
	if p.role != "guard" or p.whistle_cd > 0.0:
		return
	p.whistle_cd = 20.0
	whistle_pos = Vector2(p.x, p.z)
	whistle_left = 5.0
	_push_event({"e": "whistle", "x": p.x, "z": p.z, "police": true})

func _grab(p: Dictionary, target_id: int) -> void:
	if p.role != "guard" or p.carrying_actor != 0:
		return
	if target_id == 0:
		var near := _nearest_actor(p, GRAB_RANGE, false)
		if near.is_empty():
			return
		target_id = int(near.id)
	var actor := _actor_by_id(target_id)
	if actor.is_empty():
		return
	if Vector2(p.x, p.z).distance_to(Vector2(actor.x, actor.z)) > GRAB_RANGE + 0.35:
		return
	if str(actor.kind) == "player":
		var victim := _player_by_actor(target_id)
		if victim.is_empty() or victim.jailed or victim.carried_by != 0 or victim.ghost:
			return
		victim.carried_by = p.id
		victim.mx = 0
		victim.mz = 0
	else:
		for npc in npcs:
			if npc.id == target_id:
				if npc.carried_by != 0:
					return
				npc.carried_by = p.id
	p.carrying_actor = target_id
	_push_personal(p, {"e": "grabbed"})

func _book(p: Dictionary) -> void:
	if p.role != "guard" or p.carrying_actor == 0:
		return
	if Vector2(p.x, p.z).distance_to(detention_pos) > 3.8:
		return
	var actor_id: int = p.carrying_actor
	var victim := _player_by_actor(actor_id)
	p.carrying_actor = 0
	if not victim.is_empty():
		victim.carried_by = 0
		victim.y = 0.0
		if victim.role == "thief":
			victim.jailed = true
			victim.x = detention_pos.x
			victim.z = detention_pos.y
			victim.escape_done = 0
			victim.escape_need = 5
			_drop_prize(victim)
			p.jails += 1
			_push_personal(victim, {"e": "jailed"})
			_push_personal(p, {"e": "booked_thief"})
		else:
			_wrong_arrest(p, victim)
		return
	for npc in npcs:
		if npc.id == actor_id:
			npc.carried_by = 0
			npc.y = 0.0
			var out := _free_point(detention_pos + Vector2(3.4, 0))
			npc.x = out.x
			npc.z = out.y
			_wrong_arrest(p, {})
			return

func _wrong_arrest(p: Dictionary, victim: Dictionary) -> void:
	wrong_arrests += 1
	arrest_chances = maxi(0, arrest_chances - 1)
	panic_left = 8.0
	panic_origin = Vector2(p.x, p.z)
	if not victim.is_empty():
		var out := _free_point(detention_pos + Vector2(-3.2, 1.2))
		victim.x = out.x
		victim.z = out.y
		victim.carried_by = 0
	_push_event({"e": "panic", "x": panic_origin.x, "z": panic_origin.y, "public": true})
	_push_personal(p, {"e": "wrong_arrest", "left": arrest_chances})

func _release_carried(p: Dictionary, stumbled: bool) -> void:
	var actor_id: int = p.carrying_actor
	p.carrying_actor = 0
	var victim := _player_by_actor(actor_id)
	if not victim.is_empty():
		victim.carried_by = 0
		victim.y = 0.0
		victim.x = p.x + 0.8
		victim.z = p.z
	for npc in npcs:
		if npc.id == actor_id:
			npc.carried_by = 0
			npc.y = 0.0
			npc.x = p.x + 0.8
			npc.z = p.z
	if stumbled:
		_push_event({"e": "dropped", "x": p.x, "z": p.z, "public": true})

func _bump(p: Dictionary) -> void:
	if p.role != "thief" or p.bump_cd > 0.0:
		return
	for officer in players.values():
		if officer.role != "guard" or officer.carrying_actor == 0:
			continue
		if Vector2(p.x, p.z).distance_to(Vector2(officer.x, officer.z)) > BUMP_RANGE:
			continue
		p.bump_cd = BUMP_COOLDOWN
		p.suspicion = minf(12.0, p.suspicion + 4.0)
		p.rescues += 1
		_release_carried(officer, true)
		_push_event({"e": "bump", "x": p.x, "z": p.z, "public": true})
		return

func _begin_transform(p: Dictionary, type_id: String) -> void:
	if p.role != "thief":
		return
	if bool(settings.type_lock) and p.disguises_used.size() > 0:
		return
	if not CROWD_TYPES.has(type_id):
		return
	if p.carrying != "" or p.transform_cd > 0.0 or p.transform_t > 0.0:
		return
	p.pending_type = type_id
	p.transform_t = TRANSFORM_TIME
	p.puff = TRANSFORM_TIME
	_push_event({"e": "puff", "actor": p.actor, "x": p.x, "z": p.z, "public": true})
	if _seen_by_police(p, 12.0):
		p.suspicion = minf(12.0, p.suspicion + 2.0)

func _finish_transform(p: Dictionary) -> void:
	if p.pending_type == "":
		return
	p.type = p.pending_type
	p.disguises_used.append(p.type)
	p.pending_type = ""
	p.transform_cd = TRANSFORM_COOLDOWN
	p.anim = "idle"

func _blend(p: Dictionary) -> void:
	if p.role != "thief":
		return
	p.blend = _npc_idle_anim(str(p.type))
	p.anim = p.blend

func _escape_tap(p: Dictionary) -> void:
	if not p.jailed:
		return
	var marker := _escape_marker()
	var window := 0.16 if bool(settings.easy) else 0.10
	if absf(marker - 0.5) <= window:
		p.escape_done += 1
	else:
		p.escape_need = mini(8, p.escape_need + 1)
	if p.escape_done >= p.escape_need:
		_free_prisoner(p, true)

func _escape_marker() -> float:
	return fmod(float(tick) * 0.045, 1.0)

func _tick_open(p: Dictionary, dt: float) -> void:
	if p.role != "thief" or Vector2(p.x, p.z).distance_to(detention_pos) > 4.0:
		p.open_t = 0.0
		return
	for officer in players.values():
		if officer.role == "guard" and Vector2(officer.x, officer.z).distance_to(detention_pos) < 4.0:
			p.open_t = 0.0
			return
	p.open_t += dt
	if p.open_t >= 4.0:
		p.open_t = 0.0
		for prisoner in players.values():
			if prisoner.jailed:
				_free_prisoner(prisoner, false)
		p.jailbreaks += 1

func _free_prisoner(p: Dictionary, self_escape: bool) -> void:
	p.jailed = false
	p.escape_done = 0
	var out := _free_point(detention_pos + Vector2(3.6, 1.0))
	p.x = out.x
	p.z = out.y
	if self_escape:
		p.jailbreaks += 1
	_push_personal(p, {"e": "freed"})

func _quickchat(p: Dictionary, phrase: String) -> void:
	var allowed := ["qc_police", "qc_go", "qc_help", "qc_fake", "qc_carry"]
	if str(p.role) == "guard":
		allowed = ["qc_suspect", "qc_backup", "qc_booking", "qc_search", "qc_clear"]
	if not allowed.has(phrase):
		return
	p.speech = phrase
	p.speech_t = 3.0
	_push_event({"e": "speech", "actor": p.actor, "phrase": phrase, "x": p.x, "z": p.z, "public": true})

func _seen_by_police(p: Dictionary, radius: float) -> bool:
	for officer in players.values():
		if officer.role != "guard" or officer.ghost:
			continue
		if Vector2(p.x, p.z).distance_to(Vector2(officer.x, officer.z)) <= radius:
			if _line_clear(Vector2(officer.x, officer.z), Vector2(p.x, p.z)):
				return true
	return false

func _line_clear(a: Vector2, b: Vector2) -> bool:
	var steps := 8
	for i in range(1, steps):
		var t := float(i) / float(steps)
		var pt := a.lerp(b, t)
		if _blocked(pt, 0.05):
			return false
	return true

func _near_prize(p: Dictionary) -> Variant:
	var best: Variant = null
	var best_d := INTERACT_RANGE
	for t in treasures:
		if t.delivered:
			continue
		var d: float = Vector2(p.x, p.z).distance_to(Vector2(t.x, t.z))
		if d <= best_d:
			best_d = d
			best = t
	return best

func _near_craft(p: Dictionary) -> bool:
	for spot in craft_spots:
		if Vector2(p.x, p.z).distance_to(_vec(spot)) <= INTERACT_RANGE + 0.3:
			return true
	return false

func _near_wrap(p: Dictionary) -> bool:
	for spot in wrap_spots:
		if Vector2(p.x, p.z).distance_to(_vec(spot)) <= INTERACT_RANGE:
			return true
	return false

func _near_drop(p: Dictionary) -> String:
	for item in dropped:
		if Vector2(p.x, p.z).distance_to(Vector2(item.x, item.z)) <= INTERACT_RANGE:
			return str(item.id)
	return ""

func _nearest_point(p: Dictionary, spots: Array) -> Vector2:
	var best := Vector2(p.x, p.z)
	var best_d := 9999.0
	for spot in spots:
		var v := _vec(spot)
		var d: float = Vector2(p.x, p.z).distance_to(v)
		if d < best_d:
			best_d = d
			best = v
	return best

func _first_observed_uncrafted(p: Dictionary) -> String:
	for t in treasures:
		if p.observed.get(t.id, false) and not p.fakes.has(t.id) and not t.delivered:
			return t.id
	return ""

func _nearest_actor(p: Dictionary, radius: float, include_self: bool) -> Dictionary:
	var best := {}
	var best_d := radius
	for other in players.values():
		if other.ghost or other.jailed or other.carried_by != 0:
			continue
		if not include_self and other.id == p.id:
			continue
		if other.id == p.id:
			continue
		var d: float = Vector2(p.x, p.z).distance_to(Vector2(other.x, other.z))
		if d <= best_d:
			best_d = d
			best = {"id": other.actor, "kind": "player", "x": other.x, "z": other.z}
	for npc in npcs:
		if npc.carried_by != 0:
			continue
		var d2: float = Vector2(p.x, p.z).distance_to(Vector2(npc.x, npc.z))
		if d2 <= best_d:
			best_d = d2
			best = {"id": npc.id, "kind": "npc", "x": npc.x, "z": npc.z}
	return best

func _actor_by_id(actor_id: int) -> Dictionary:
	for p in players.values():
		if p.actor == actor_id and not p.ghost:
			return {"id": p.actor, "kind": "player", "x": p.x, "z": p.z, "y": p.y}
	for npc in npcs:
		if npc.id == actor_id:
			return npc
	return {}

func _player_by_actor(actor_id: int) -> Dictionary:
	for p in players.values():
		if p.actor == actor_id:
			return p
	return {}

func _all_thieves_jailed() -> bool:
	var total := 0
	for p in players.values():
		if p.role == "thief" and not p.ghost:
			total += 1
			if not p.jailed:
				return false
	return total > 0

func _check_end() -> void:
	var delivered := 0
	for t in treasures:
		if t.delivered:
			delivered += 1
	if delivered >= objectives_needed:
		_finish("thieves", "delivered")
		return
	if arrest_chances <= 0:
		_finish("thieves", "panic")
		return
	var thieves_total := 0
	var thieves_free := 0
	var guards_alive := 0
	for p in players.values():
		if p.role == "thief" and not p.ghost:
			thieves_total += 1
			if not p.jailed:
				thieves_free += 1
		elif p.role == "guard" and p.connected and not p.ghost:
			guards_alive += 1
	if thieves_total > 0 and thieves_free == 0:
		# Keep the round open briefly so a jailed thief can still work the rope.
		jail_lock += 0.0
		if jail_lock <= 0.0:
			jail_lock = 12.0
		return
	jail_lock = 0.0
	if guards_alive == 0 and not practice:
		_finish("thieves", "no_guards")
		return
	if time_left <= 0.0:
		_finish("guards", "time")

func _finish(side: String, reason: String) -> void:
	phase = "results"
	winner = side
	win_reason = reason
	_push_event({"e": "results", "winner": side, "reason": reason, "public": true})

func _push_event(ev: Dictionary) -> void:
	events.append(ev)

func _push_personal(p: Dictionary, ev: Dictionary) -> void:
	ev["to"] = p.id
	events.append(ev)

func events_for(peer_id: int) -> Array:
	var out: Array = []
	var role := ""
	if players.has(peer_id):
		role = players[peer_id].role
	for ev in events:
		if ev.has("to"):
			if int(ev.to) == peer_id or int(ev.to) == 0:
				out.append(ev)
			continue
		if bool(ev.get("police", false)) and role != "guard":
			continue
		out.append(ev)
	return out

func private_role(peer_id: int) -> Dictionary:
	if not players.has(peer_id):
		return {}
	var p: Dictionary = players[peer_id]
	var teammates: Array = []
	for other in players.values():
		if other.role == p.role and other.id != p.id:
			teammates.append(other.actor)
	return {"role": p.role, "teammates": teammates, "actor": p.actor}

func snapshot_for(peer_id: int) -> Dictionary:
	var viewer_role := ""
	var viewer: Dictionary = {}
	if players.has(peer_id):
		viewer = players[peer_id]
		viewer_role = viewer.role
	var actors: Array = []
	if phase == "waiting":
		pass
	else:
		for p in players.values():
			if p.ghost:
				continue
			actors.append(_actor_row(p, true))
		for npc in npcs:
			actors.append(_actor_row(npc, false))
	var tlist: Array = []
	for t in treasures:
		tlist.append({
			"id": t.id,
			"name_key": t.name_key,
			"x": t.x,
			"z": t.z,
			"missing": t.delivered,
			"found": t.found if viewer_role == "guard" else false,
		})
	var drops: Array = []
	for item in dropped:
		drops.append({"id": item.id, "x": item.x, "z": item.z, "wrapped": item.wrapped})
	var you := {}
	if not viewer.is_empty():
		you = {
			"actor": viewer.actor,
			"carrying": viewer.carrying,
			"wrapped": viewer.wrapped,
			"cloth": viewer.has_cloth,
			"observed": viewer.observed.keys(),
			"fakes": viewer.fakes.keys(),
			"jailed": viewer.jailed,
			"carried": viewer.carried_by != 0,
			"transform_cd": viewer.transform_cd,
			"bump_cd": viewer.bump_cd,
			"type": viewer.type,
			"escape_marker": _escape_marker() if viewer.jailed else 0.0,
			"escape_done": viewer.escape_done,
			"escape_need": viewer.escape_need,
			"craft_pattern": viewer.craft_pattern,
		}
	var allies: Array = []
	if bool(settings.ally_markers) and viewer_role != "":
		for other in players.values():
			if other.role == viewer_role and not other.ghost:
				allies.append(other.actor)
	var reveal: Array = []
	if phase == "results":
		for p in players.values():
			reveal.append({
				"name": p.name,
				"role": p.role,
				"type": p.type,
				"xp": _xp_for(p),
			})
	return {
		"t": "snap",
		"tick": tick,
		"phase": phase,
		"time": time_left,
		"assign": assign_left,
		"panic": panic_left,
		"chances": arrest_chances if viewer_role == "guard" or phase == "results" else -1,
		"winner": winner,
		"reason": win_reason,
		"map": map_id,
		"actors": actors,
		"treasures": tlist,
		"drops": drops,
		"you": you,
		"allies": allies,
		"escape": [escape_pos.x, escape_pos.y],
		"craft": craft_spots,
		"wrap": wrap_spots,
		"detention": [detention_pos.x, detention_pos.y],
		"whistle": [whistle_pos.x, whistle_pos.y] if whistle_left > 0.0 and viewer_role == "guard" else [],
		"reveal": reveal,
		"needed": objectives_needed,
		"settings": settings if phase == "waiting" or phase == "results" else {},
		"host": host_id == peer_id,
	}

func _actor_row(src: Dictionary, is_player: bool) -> Dictionary:
	var carry := ""
	var wrapped := false
	if is_player:
		if str(src.carrying) != "" and not bool(src.wrapped):
			carry = str(src.carrying)
		wrapped = bool(src.wrapped) and str(src.carrying) != ""
	return {
		"id": src.actor if is_player else src.id,
		"type": src.type,
		"x": src.x,
		"z": src.z,
		"y": src.y,
		"yaw": src.yaw,
		"anim": src.anim,
		"carry": carry,
		"bundle": wrapped,
		"emote": src.emote,
		"speech": src.speech if is_player else "",
		"puff": src.puff > 0.0,
		"jailed": bool(src.jailed) if is_player else false,
	}

func _xp_for(p: Dictionary) -> int:
	var xp := 0
	if p.role == "thief":
		xp += 20 * int(p.deliveries)
		xp += 10 * int(p.swaps)
		xp += 10 * int(p.crafts)
		xp += 10 * int(p.rescues)
		xp += 10 * int(p.jailbreaks)
	else:
		xp += 20 * int(p.jails)
		xp += 5 * int(p.fakes_found)
		xp -= 10 * wrong_arrests
	if xp <= 0:
		return 0
	if winner == "thieves" and p.role == "thief":
		xp += 25
	if winner == "guards" and p.role == "guard":
		xp += 25
	return xp

func lobby_rows() -> Array:
	var rows: Array = []
	for p in players.values():
		rows.append({"id": p.id, "name": p.name, "ready": p.ready, "bot": p.bot})
	return rows

func _slide(pos: Vector2, step: Vector2) -> Vector2:
	var half := float(map.get("half", MAP_HALF))
	var try_x := Vector2(clampf(pos.x + step.x, -half, half), pos.y)
	if _blocked(try_x, NPC_RADIUS):
		try_x.x = pos.x
	var try_z := Vector2(try_x.x, clampf(pos.y + step.y, -half, half))
	if _blocked(try_z, NPC_RADIUS):
		try_z.y = pos.y
	return try_z

func _blocked(pos: Vector2, radius: float) -> bool:
	for blocker in map.get("blockers", []):
		if str(blocker.kind) == "circle":
			var c := Vector2(float(blocker.x), float(blocker.z))
			if pos.distance_to(c) < float(blocker.r) + radius:
				return true
		elif str(blocker.kind) == "box":
			var dx: float = absf(pos.x - float(blocker.x))
			var dz: float = absf(pos.y - float(blocker.z))
			if dx < float(blocker.hx) + radius and dz < float(blocker.hz) + radius:
				return true
	return false

func _free_point(pos: Vector2) -> Vector2:
	if not _blocked(pos, NPC_RADIUS):
		return pos
	for i in 12:
		var ang := float(i) / 12.0 * TAU
		var cand := pos + Vector2(cos(ang), sin(ang)) * 2.2
		if not _blocked(cand, NPC_RADIUS):
			return cand
	return pos
