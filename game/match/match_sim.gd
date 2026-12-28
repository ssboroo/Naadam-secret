class_name MatchSim
extends RefCounted

const MAP_HALF := 42.0
const WALK_SPEED := 4.4
const SPRINT_SPEED := 7.4
const PANIC_SPEED := 6.2
const INTERACT_RANGE := 2.6
const ARREST_RANGE := 2.2
const ROUND_SECONDS := 180.0
const ASSIGN_SECONDS := 4.0
const MAX_WRONG_ARRESTS := 3
const TREASURES_TO_WIN := 2
const NPC_COUNT := 12

var phase: String = "waiting"
var time_left: float = ROUND_SECONDS
var assign_left: float = ASSIGN_SECONDS
var panic_left: float = 0.0
var wrong_arrests: int = 0
var winner: String = ""
var win_reason: String = ""
var tick: int = 0
var next_id: int = 1
var players: Dictionary = {}
var npcs: Array = []
var treasures: Array = []
var events: Array = []
var chat_log: Array = []
var practice: bool = false
var rng := RandomNumberGenerator.new()

var escape_pos := Vector2(-28, -28)
var craft_pos := Vector2(18, -16)
var treasure_defs := [
	{"id": "belt", "name_key": "treasure_belt", "pos": Vector2(-6, 16)},
	{"id": "bridle", "name_key": "treasure_bridle", "pos": Vector2(0, 18)},
	{"id": "cup", "name_key": "treasure_cup", "pos": Vector2(6, 16)},
]

func _init(seed: int = 1) -> void:
	rng.seed = seed
	_reset_world()

func _reset_world() -> void:
	treasures.clear()
	for def in treasure_defs:
		treasures.append({
			"id": def.id,
			"name_key": def.name_key,
			"x": def.pos.x,
			"z": def.pos.y,
			"stolen": false,
			"delivered": false,
			"quality": 1.0,
			"carrier": 0,
		})
	npcs.clear()
	for i in NPC_COUNT:
		npcs.append(_make_npc(i))

func _make_npc(i: int) -> Dictionary:
	var spots := [
		Vector2(0, 0), Vector2(10, -8), Vector2(-12, 6), Vector2(16, 10),
		Vector2(-18, -10), Vector2(8, 14), Vector2(-4, -16), Vector2(22, 2),
	]
	var home: Vector2 = spots[i % spots.size()] + Vector2(rng.randf_range(-3, 3), rng.randf_range(-3, 3))
	return {
		"id": 1000 + i,
		"x": home.x,
		"z": home.y,
		"yaw": rng.randf() * TAU,
		"home_x": home.x,
		"home_z": home.y,
		"tx": home.x,
		"tz": home.y,
		"state": "wander",
		"wait": rng.randf_range(0.4, 2.5),
		"deel": _deel_palette(i + 3),
		"hat": i % 4,
		"body": i % 6,
	}

func _deel_palette(i: int) -> Array:
	var colors := [
		[0.75, 0.16, 0.18], [0.16, 0.38, 0.72], [0.18, 0.52, 0.34],
		[0.86, 0.62, 0.16], [0.55, 0.22, 0.58], [0.82, 0.42, 0.18],
		[0.20, 0.55, 0.62], [0.70, 0.28, 0.42],
	]
	return colors[i % colors.size()]

func add_player(peer_id: int, nickname: String, bot: bool = false) -> Dictionary:
	var spawn := Vector2(rng.randf_range(-8, 8), rng.randf_range(-20, -12))
	var p := {
		"id": peer_id,
		"name": nickname.substr(0, 18),
		"x": spawn.x,
		"z": spawn.y,
		"yaw": 0.0,
		"mx": 0.0,
		"mz": 0.0,
		"sprint": false,
		"role": "",
		"bot": bot,
		"ready": bot,
		"arrested": false,
		"connected": true,
		"carrying": "",
		"observed": {},
		"fakes": {},
		"linger": 0.0,
		"deel": _deel_palette(peer_id),
		"hat": peer_id % 4,
		"body": peer_id % 6,
		"emote": "",
		"emote_t": 0.0,
	}
	players[peer_id] = p
	return p

func remove_player(peer_id: int) -> void:
	if not players.has(peer_id):
		return
	if phase == "playing" and not players[peer_id].arrested:
		players[peer_id].connected = false
		players[peer_id].bot = true
		_push_event({"e": "disconnect", "id": peer_id})
	else:
		players.erase(peer_id)

func set_input(peer_id: int, mx: float, mz: float, sprint: bool) -> void:
	if not players.has(peer_id):
		return
	var p: Dictionary = players[peer_id]
	if p.arrested:
		return
	var v := Vector2(mx, mz)
	if v.length() > 1.0:
		v = v.normalized()
	p.mx = v.x
	p.mz = v.y
	p.sprint = sprint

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
	_reset_world()
	_assign_roles()
	phase = "assign"
	assign_left = ASSIGN_SECONDS
	time_left = ROUND_SECONDS
	winner = ""
	win_reason = ""
	wrong_arrests = 0
	panic_left = 0.0
	for p in players.values():
		p.arrested = false
		p.carrying = ""
		p.observed = {}
		p.fakes = {}
		p.linger = 0.0
		p.ready = p.bot
		var spawn := Vector2(rng.randf_range(-8, 8), rng.randf_range(-20, -12))
		p.x = spawn.x
		p.z = spawn.y

func _assign_roles() -> void:
	var ids: Array = players.keys()
	ids.shuffle()
	var n: int = ids.size()
	var thieves := 1
	if n >= 5:
		thieves = 2
	if n >= 8:
		thieves = 3
	if practice and n >= 4:
		thieves = 1
	for i in n:
		players[ids[i]].role = "thief" if i < thieves else "guard"

func apply_action(peer_id: int, action: String, target: Variant = null) -> void:
	if phase != "playing" or not players.has(peer_id):
		return
	var p: Dictionary = players[peer_id]
	if p.arrested:
		return
	match action:
		"observe":
			_observe(p)
		"craft":
			_begin_craft(p)
		"craft_result":
			_finish_craft(p, float(target))
		"swap":
			_swap(p)
		"escape":
			_escape(p)
		"inspect":
			_inspect(p)
		"arrest":
			_arrest(p, int(target) if target != null else 0)
		"interact":
			_interact(p)
		"emote":
			p.emote = str(target)
			p.emote_t = 2.0
		_:
			pass

func add_chat(peer_id: int, text: String) -> void:
	if not players.has(peer_id):
		return
	var clean: String = text.strip_edges().substr(0, 80)
	if clean.is_empty():
		return
	var entry := {"id": peer_id, "name": players[peer_id].name, "msg": clean}
	chat_log.append(entry)
	if chat_log.size() > 40:
		chat_log.pop_front()
	_push_event({"e": "chat", "id": peer_id, "name": players[peer_id].name, "msg": clean})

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
	if panic_left > 0.0:
		panic_left -= dt
	_tick_players(dt)
	_tick_npcs(dt)
	_tick_bots(dt)
	_check_end()

func _tick_players(dt: float) -> void:
	for p in players.values():
		if p.emote_t > 0.0:
			p.emote_t -= dt
			if p.emote_t <= 0.0:
				p.emote = ""
		if p.arrested:
			continue
		var speed: float = SPRINT_SPEED if p.sprint else WALK_SPEED
		if panic_left > 0.0 and p.role == "thief":
			speed += 0.6
		p.x = clampf(p.x + p.mx * speed * dt, -MAP_HALF, MAP_HALF)
		p.z = clampf(p.z + p.mz * speed * dt, -MAP_HALF, MAP_HALF)
		if Vector2(p.mx, p.mz).length() > 0.05:
			p.yaw = atan2(p.mx, p.mz)
		var near_treasure: Variant = _nearest_treasure(p)
		if near_treasure != null and Vector2(p.mx, p.mz).length() < 0.1:
			p.linger += dt
		else:
			p.linger = maxf(0.0, p.linger - dt)

func _tick_npcs(dt: float) -> void:
	for npc in npcs:
		if panic_left > 0.0:
			npc.state = "panic"
			var away: Vector2 = Vector2(npc.x, npc.z) - Vector2(0, 8)
			if away.length() < 0.1:
				away = Vector2(rng.randf_range(-1, 1), rng.randf_range(-1, 1))
			away = away.normalized()
			npc.x = clampf(npc.x + away.x * PANIC_SPEED * dt, -MAP_HALF, MAP_HALF)
			npc.z = clampf(npc.z + away.y * PANIC_SPEED * dt, -MAP_HALF, MAP_HALF)
			npc.yaw = atan2(away.x, away.y)
			continue
		npc.wait -= dt
		var pos: Vector2 = Vector2(npc.x, npc.z)
		var target: Vector2 = Vector2(npc.tx, npc.tz)
		if pos.distance_to(target) < 0.4 or npc.wait <= 0.0:
			_choose_npc_goal(npc)
		var dir: Vector2 = (Vector2(npc.tx, npc.tz) - pos)
		if dir.length() > 0.05:
			dir = dir.normalized()
			npc.x += dir.x * 2.1 * dt
			npc.z += dir.y * 2.1 * dt
			npc.yaw = atan2(dir.x, dir.y)

func _choose_npc_goal(npc: Dictionary) -> void:
	var roll := rng.randf()
	if roll < 0.28:
		npc.state = "watch_wrestle"
		npc.tx = rng.randf_range(-4, 4)
		npc.tz = rng.randf_range(-4, 4)
		npc.wait = rng.randf_range(3.0, 6.0)
	elif roll < 0.5:
		npc.state = "watch_archery"
		npc.tx = rng.randf_range(14, 20)
		npc.tz = rng.randf_range(-6, 2)
		npc.wait = rng.randf_range(2.5, 5.0)
	elif roll < 0.72:
		npc.state = "stall"
		npc.tx = rng.randf_range(-20, -10)
		npc.tz = rng.randf_range(8, 16)
		npc.wait = rng.randf_range(2.0, 4.5)
	elif roll < 0.86:
		npc.state = "idle"
		npc.tx = npc.x
		npc.tz = npc.z
		npc.wait = rng.randf_range(1.5, 3.5)
	else:
		npc.state = "wander"
		npc.tx = clampf(npc.home_x + rng.randf_range(-8, 8), -MAP_HALF, MAP_HALF)
		npc.tz = clampf(npc.home_z + rng.randf_range(-8, 8), -MAP_HALF, MAP_HALF)
		npc.wait = rng.randf_range(2.0, 5.0)

func _tick_bots(dt: float) -> void:
	for p in players.values():
		if not p.bot or p.arrested:
			continue
		if p.role == "thief":
			_bot_thief(p, dt)
		elif p.role == "guard":
			_bot_guard(p, dt)

func _bot_thief(p: Dictionary, _dt: float) -> void:
	if p.carrying != "":
		_steer(p, escape_pos, true)
		if Vector2(p.x, p.z).distance_to(escape_pos) < INTERACT_RANGE:
			_escape(p)
		return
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
		_steer(p, craft_pos, false)
		if Vector2(p.x, p.z).distance_to(craft_pos) < INTERACT_RANGE:
			p.fakes[tid] = 0.72
		return
	_steer(p, Vector2(target_t.x, target_t.z), false)
	if Vector2(p.x, p.z).distance_to(Vector2(target_t.x, target_t.z)) < INTERACT_RANGE:
		_swap(p)

func _bot_guard(p: Dictionary, _dt: float) -> void:
	var suspect: Variant = null
	for other in players.values():
		if other.id == p.id or other.arrested:
			continue
		if other.sprint or other.linger > 3.5:
			suspect = other
			break
	if suspect != null:
		_steer(p, Vector2(suspect.x, suspect.z), true)
		if Vector2(p.x, p.z).distance_to(Vector2(suspect.x, suspect.z)) < ARREST_RANGE:
			_arrest(p, suspect.id)
		return
	var t: Dictionary = treasures[tick % treasures.size()]
	_steer(p, Vector2(t.x + 2.0, t.z + 2.0), false)
	if Vector2(p.x, p.z).distance_to(Vector2(t.x, t.z)) < INTERACT_RANGE:
		_inspect(p)

func _steer(p: Dictionary, dest: Vector2, sprint: bool) -> void:
	var dir: Vector2 = dest - Vector2(p.x, p.z)
	if dir.length() < 0.2:
		p.mx = 0
		p.mz = 0
		p.sprint = false
		return
	dir = dir.normalized()
	p.mx = dir.x
	p.mz = dir.y
	p.sprint = sprint

func _interact(p: Dictionary) -> void:
	if p.role == "thief":
		if p.carrying != "" and Vector2(p.x, p.z).distance_to(escape_pos) < INTERACT_RANGE + 0.6:
			_escape(p)
			return
		var t = _nearest_treasure(p)
		if t != null:
			if p.fakes.has(t.id) and not t.stolen:
				_swap(p)
			else:
				_observe(p)
			return
		if Vector2(p.x, p.z).distance_to(craft_pos) < INTERACT_RANGE:
			_begin_craft(p)
	elif p.role == "guard":
		var t = _nearest_treasure(p)
		if t != null:
			_inspect(p)
			return
		var victim = _nearest_person(p)
		if victim != 0:
			_arrest(p, victim)

func _observe(p: Dictionary) -> void:
	if p.role != "thief":
		return
	var t = _nearest_treasure(p)
	if t == null:
		return
	p.observed[t.id] = true
	_push_event({"e": "observe", "id": p.id, "treasure": t.id})

func _begin_craft(p: Dictionary) -> void:
	if p.role != "thief":
		return
	if Vector2(p.x, p.z).distance_to(craft_pos) > INTERACT_RANGE + 0.4:
		return
	var tid := _first_observed_uncrafted(p)
	if tid == "":
		_push_event({"e": "need_observe", "id": p.id})
		return
	_push_event({"e": "craft_start", "id": p.id, "treasure": tid})

func _finish_craft(p: Dictionary, score: float) -> void:
	if p.role != "thief":
		return
	var tid := _first_observed_uncrafted(p)
	if tid == "":
		return
	p.fakes[tid] = clampf(score, 0.15, 1.0)
	_push_event({"e": "craft_done", "id": p.id, "treasure": tid, "quality": p.fakes[tid]})

func _swap(p: Dictionary) -> void:
	if p.role != "thief" or p.carrying != "":
		return
	var t = _nearest_treasure(p)
	if t == null or t.stolen or t.delivered:
		return
	if not p.fakes.has(t.id):
		_push_event({"e": "need_fake", "id": p.id})
		return
	t.stolen = true
	t.quality = float(p.fakes[t.id])
	t.carrier = p.id
	p.carrying = t.id
	_push_event({"e": "swap", "id": p.id, "treasure": t.id})

func _escape(p: Dictionary) -> void:
	if p.role != "thief" or p.carrying == "":
		return
	if Vector2(p.x, p.z).distance_to(escape_pos) > INTERACT_RANGE + 0.8:
		return
	for t in treasures:
		if t.id == p.carrying:
			t.delivered = true
			t.carrier = 0
			_push_event({"e": "deliver", "id": p.id, "treasure": t.id})
			break
	p.carrying = ""

func _inspect(p: Dictionary) -> void:
	if p.role != "guard":
		return
	var t = _nearest_treasure(p)
	if t == null:
		return
	var poor: bool = bool(t.stolen) and float(t.quality) < 0.62
	_push_event({"e": "inspect", "id": p.id, "treasure": t.id, "poor": poor, "quality": t.quality})

func _arrest(p: Dictionary, target_id: int) -> void:
	if p.role != "guard":
		return
	if target_id == 0:
		target_id = _nearest_person(p)
	if target_id == 0:
		return
	if players.has(target_id):
		var victim: Dictionary = players[target_id]
		if victim.arrested:
			return
		if Vector2(p.x, p.z).distance_to(Vector2(victim.x, victim.z)) > ARREST_RANGE + 0.4:
			return
		victim.arrested = true
		victim.mx = 0
		victim.mz = 0
		if victim.carrying != "":
			for t in treasures:
				if t.id == victim.carrying:
					t.stolen = false
					t.quality = 1.0
					t.carrier = 0
			victim.carrying = ""
		if victim.role == "thief":
			_push_event({"e": "arrest_thief", "id": p.id, "target": target_id})
		else:
			wrong_arrests += 1
			panic_left = 8.0
			_push_event({"e": "arrest_innocent", "id": p.id, "target": target_id, "wrong": wrong_arrests})
		return
	for npc in npcs:
		if npc.id == target_id:
			if Vector2(p.x, p.z).distance_to(Vector2(npc.x, npc.z)) > ARREST_RANGE + 0.4:
				return
			wrong_arrests += 1
			panic_left = 8.0
			_push_event({"e": "arrest_innocent", "id": p.id, "target": target_id, "wrong": wrong_arrests})
			return

func _nearest_treasure(p: Dictionary) -> Variant:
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

func _nearest_person(p: Dictionary) -> int:
	var best := 0
	var best_d := ARREST_RANGE
	for other in players.values():
		if other.id == p.id or other.arrested:
			continue
		var d: float = Vector2(p.x, p.z).distance_to(Vector2(other.x, other.z))
		if d <= best_d:
			best_d = d
			best = other.id
	for npc in npcs:
		var d: float = Vector2(p.x, p.z).distance_to(Vector2(npc.x, npc.z))
		if d <= best_d:
			best_d = d
			best = npc.id
	return best

func _first_observed_uncrafted(p: Dictionary) -> String:
	for t in treasures:
		if p.observed.get(t.id, false) and not p.fakes.has(t.id) and not t.delivered:
			return t.id
	return ""

func _check_end() -> void:
	var delivered := 0
	for t in treasures:
		if t.delivered:
			delivered += 1
	if delivered >= TREASURES_TO_WIN:
		_finish("thieves", "delivered")
		return
	if wrong_arrests >= MAX_WRONG_ARRESTS:
		_finish("thieves", "panic")
		return
	var thieves_alive := 0
	var thieves_total := 0
	var guards_alive := 0
	for p in players.values():
		if p.role == "thief":
			thieves_total += 1
			if not p.arrested:
				thieves_alive += 1
		elif p.role == "guard" and p.connected:
			guards_alive += 1
	if thieves_total > 0 and thieves_alive == 0:
		_finish("guards", "caught")
		return
	if guards_alive == 0 and not practice:
		_finish("thieves", "no_guards")
		return
	if time_left <= 0.0:
		_finish("guards", "time")

func _finish(side: String, reason: String) -> void:
	phase = "results"
	winner = side
	win_reason = reason
	_push_event({"e": "results", "winner": side, "reason": reason})

func _push_event(ev: Dictionary) -> void:
	events.append(ev)

func private_role(peer_id: int) -> Dictionary:
	if not players.has(peer_id):
		return {}
	var p: Dictionary = players[peer_id]
	var teammates: Array = []
	if p.role == "thief":
		for other in players.values():
			if other.role == "thief":
				teammates.append(other.id)
	return {"role": p.role, "teammates": teammates}

func snapshot_for(peer_id: int) -> Dictionary:
	var viewer_role := ""
	if players.has(peer_id):
		viewer_role = players[peer_id].role
	var plist: Array = []
	for p in players.values():
		var row := {
			"id": p.id,
			"name": p.name,
			"x": p.x,
			"z": p.z,
			"yaw": p.yaw,
			"sprint": p.sprint,
			"arrested": p.arrested,
			"deel": p.deel,
			"hat": p.hat,
			"body": p.body,
			"bot": p.bot,
			"ready": p.ready,
			"emote": p.emote,
			"linger": p.linger > 3.5,
			"carrying": p.carrying != "" and (viewer_role == "thief" or p.id == peer_id),
		}
		# Guards never receive role labels for anyone, including themselves, in the public snapshot.
		if viewer_role == "thief" and p.role == "thief":
			row["ally"] = true
		plist.append(row)
	var nlist: Array = []
	for npc in npcs:
		nlist.append({
			"id": npc.id, "x": npc.x, "z": npc.z, "yaw": npc.yaw,
			"deel": npc.deel, "hat": npc.hat, "body": npc.body, "state": npc.state,
		})
	var tlist: Array = []
	for t in treasures:
		tlist.append({
			"id": t.id, "name_key": t.name_key, "x": t.x, "z": t.z,
			"stolen": t.stolen, "delivered": t.delivered,
			"quality": t.quality if viewer_role == "guard" or t.stolen else 1.0,
		})
	var you := {}
	if players.has(peer_id):
		var me: Dictionary = players[peer_id]
		you = {
			"id": me.id,
			"carrying": me.carrying,
			"observed": me.observed.keys(),
			"fakes": me.fakes,
			"arrested": me.arrested,
		}
	return {
		"t": "snap",
		"tick": tick,
		"phase": phase,
		"time": time_left,
		"assign": assign_left,
		"panic": panic_left,
		"wrong": wrong_arrests,
		"winner": winner,
		"reason": win_reason,
		"players": plist,
		"npcs": nlist,
		"treasures": tlist,
		"you": you,
		"escape": [escape_pos.x, escape_pos.y],
		"craft": [craft_pos.x, craft_pos.y],
	}

const MIN_PLAYERS := 2
