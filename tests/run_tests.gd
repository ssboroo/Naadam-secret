extends SceneTree

var failures: int = 0

func _init() -> void:
	_test_translations()
	_test_roles_hidden_from_guards()
	_test_thief_delivery_win()
	_test_guard_arrest_win()
	_test_wrong_arrest_limit()
	_test_movement_authority()
	_test_disconnect_becomes_bot()
	if failures == 0:
		print("ALL TESTS PASSED")
		quit(0)
	else:
		print("FAILURES: %d" % failures)
		quit(1)

func _assert(cond: bool, msg: String) -> void:
	if cond:
		print("PASS ", msg)
	else:
		failures += 1
		print("FAIL ", msg)

func _test_translations() -> void:
	var en: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://i18n/en.json"))
	var mn: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://i18n/mn.json"))
	_assert(en.has("game_title") and mn.has("game_title"), "both language files load")
	_assert(str(mn.game_title).find("Наадмын") >= 0, "Mongolian title uses Cyrillic")
	_assert(str(mn.howto_body).find("Ө") >= 0 or str(mn.howto_body).find("ө") >= 0 or str(mn.you_are_thief).find("ү") >= 0, "Mongolian text includes Ө/Ү family letters")
	for key in en.keys():
		_assert(mn.has(key), "mn has key %s" % key)

func _test_roles_hidden_from_guards() -> void:
	var sim := MatchSim.new(7)
	sim.add_player(1, "A")
	sim.add_player(2, "B")
	sim.start_round()
	var guard_id := 1 if sim.players[1].role == "guard" else 2
	var thief_id := 2 if guard_id == 1 else 1
	var guard_snap: Dictionary = sim.snapshot_for(guard_id)
	for p in guard_snap.players:
		_assert(not p.has("role"), "guard snapshot omits role")
		_assert(not p.has("ally"), "guard snapshot omits ally marks")
	var thief_snap: Dictionary = sim.snapshot_for(thief_id)
	var saw_ally := false
	for p in thief_snap.players:
		if p.get("ally", false):
			saw_ally = true
	_assert(saw_ally, "thief snapshot marks allies")
	_assert(sim.private_role(thief_id).role == "thief", "private role stays on server channel")

func _test_thief_delivery_win() -> void:
	var sim := MatchSim.new(3)
	sim.practice = true
	sim.add_player(1, "ThiefPlayer")
	sim.add_player(2, "GuardPlayer")
	sim.start_round()
	# Force known roles for a deterministic round.
	sim.players[1].role = "thief"
	sim.players[2].role = "guard"
	sim.phase = "playing"
	var thief: Dictionary = sim.players[1]
	for tid in ["belt", "bridle"]:
		var t: Dictionary = _treasure(sim, tid)
		thief.x = t.x
		thief.z = t.z
		sim.apply_action(1, "observe")
		thief.x = sim.craft_pos.x
		thief.z = sim.craft_pos.y
		sim.apply_action(1, "craft_result", 0.9)
		thief.x = t.x
		thief.z = t.z
		sim.apply_action(1, "swap")
		thief.x = sim.escape_pos.x
		thief.z = sim.escape_pos.y
		sim.apply_action(1, "escape")
	sim.tick_sim(0.05)
	_assert(sim.phase == "results" and sim.winner == "thieves", "thieves win after delivering two treasures")

func _test_guard_arrest_win() -> void:
	var sim := MatchSim.new(4)
	sim.add_player(1, "T")
	sim.add_player(2, "G")
	sim.start_round()
	sim.players[1].role = "thief"
	sim.players[2].role = "guard"
	sim.phase = "playing"
	sim.players[1].x = 0
	sim.players[1].z = 0
	sim.players[2].x = 0.4
	sim.players[2].z = 0
	sim.apply_action(2, "arrest", 1)
	sim.tick_sim(0.05)
	_assert(sim.players[1].arrested, "guard can arrest a thief")
	_assert(sim.phase == "results" and sim.winner == "guards", "guards win when every thief is caught")

func _test_wrong_arrest_limit() -> void:
	var sim := MatchSim.new(5)
	sim.add_player(1, "T")
	sim.add_player(2, "G")
	sim.start_round()
	sim.players[1].role = "thief"
	sim.players[2].role = "guard"
	sim.phase = "playing"
	for i in 3:
		var npc: Dictionary = sim.npcs[i]
		sim.players[2].x = npc.x
		sim.players[2].z = npc.z
		sim.apply_action(2, "arrest", npc.id)
	sim.tick_sim(0.05)
	_assert(sim.wrong_arrests >= 3, "wrong arrests accumulate")
	_assert(sim.phase == "results" and sim.winner == "thieves", "too many wrong arrests let thieves win")

func _test_movement_authority() -> void:
	var sim := MatchSim.new(6)
	sim.add_player(1, "A")
	sim.add_player(2, "B")
	sim.start_round()
	sim.phase = "playing"
	var start_x: float = sim.players[1].x
	sim.set_input(1, 1, 0, false)
	sim.tick_sim(0.5)
	_assert(sim.players[1].x > start_x, "server applies movement")
	sim.players[1].x = 1000
	sim.tick_sim(0.05)
	_assert(sim.players[1].x <= MatchSim.MAP_HALF + 0.01, "server clamps out of bounds movement")

func _test_disconnect_becomes_bot() -> void:
	var sim := MatchSim.new(8)
	sim.add_player(1, "A")
	sim.add_player(2, "B")
	sim.start_round()
	sim.phase = "playing"
	sim.remove_player(2)
	_assert(sim.players.has(2) and sim.players[2].bot, "disconnect during a round becomes a helper bot")

func _treasure(sim: MatchSim, id: String) -> Dictionary:
	for t in sim.treasures:
		if t.id == id:
			return t
	return {}
