extends SceneTree

var failures: int = 0

func _init() -> void:
	_test_translations()
	_test_snapshot_hides_identity()
	_test_transform_rules()
	_test_delivery_win()
	_test_grab_book_thief()
	_test_wrong_arrest_pool()
	_test_bump_rescue()
	_test_jailbreak_and_outside_rescue()
	_test_maps_and_collision()
	_test_craft_is_server_scored()
	_test_movement_authority()
	_test_disconnect_online_is_ghost()
	_test_timeout_police_win()
	_test_quickchat_roles()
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

func _playing(seed: int) -> MatchSim:
	var sim := MatchSim.new(seed)
	sim.practice = true
	sim.add_player(1, "A")
	sim.add_player(2, "B")
	sim.start_round()
	sim.phase = "playing"
	return sim

func _force_roles(sim: MatchSim, thief_id: int, police_id: int) -> void:
	sim.players[thief_id].role = "thief"
	sim.players[thief_id].type = "young_man"
	sim.players[police_id].role = "guard"
	sim.players[police_id].type = "police"

func _test_translations() -> void:
	var en: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://i18n/en.json"))
	var mn: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://i18n/mn.json"))
	_assert(en.has("game_title") and mn.has("game_title"), "both language files load")
	_assert(str(mn.game_title).find("Наадмын") >= 0, "Mongolian title uses Cyrillic")
	_assert(str(mn.howto_body).find("Ө") >= 0 or str(mn.howto_body).find("ө") >= 0 or str(mn.you_are_thief).find("ү") >= 0, "Mongolian text includes Ө/Ү family letters")
	for key in en.keys():
		_assert(mn.has(key), "mn has key %s" % key)

func _test_snapshot_hides_identity() -> void:
	var sim := _playing(7)
	_force_roles(sim, 1, 2)
	var police_snap: Dictionary = sim.snapshot_for(2)
	var thief_snap: Dictionary = sim.snapshot_for(1)
	_assert(not police_snap.has("players"), "round snapshot has no player list")
	_assert(police_snap.actors.size() >= 60, "crowd and players share one actor list")
	var police_text := JSON.stringify(police_snap)
	_assert(police_text.find("\"name\"") < 0, "police snapshot has no names")
	_assert(police_text.find("sprint") < 0, "police snapshot has no sprint flags")
	_assert(police_text.find("suspicion") < 0, "police snapshot has no suspicion")
	_assert(police_text.find("\"bot\"") < 0, "police snapshot has no bot flags")
	for row in police_snap.actors:
		_assert(not row.has("role") and not row.has("name"), "actor row hides role and name")
		_assert(int(row.id) != 1 and int(row.id) != 2, "actor ids are not peer ids")
	var saw_ally := false
	for id in thief_snap.allies:
		if int(id) == int(sim.players[1].actor):
			saw_ally = true
	_assert(saw_ally, "thief snapshot marks own side by actor id")
	_assert(sim.private_role(1).role == "thief", "private role stays on the role channel")
	var deliveries: Array = sim.add_chat(1, "hello nearby")
	_assert(deliveries.size() >= 1, "proximity chat is delivered")
	for d in deliveries:
		_assert(not d.has("name"), "chat delivery has no sender name")

func _test_transform_rules() -> void:
	var sim := _playing(11)
	_force_roles(sim, 1, 2)
	var thief: Dictionary = sim.players[1]
	sim.apply_action(1, "transform", "archer")
	_assert(thief.pending_type == "archer", "transform starts")
	for _i in 30:
		sim.tick_sim(0.05)
	_assert(thief.type == "archer", "transform changes crowd type")
	sim.apply_action(1, "transform", "wrestler")
	_assert(thief.pending_type != "wrestler", "transform respects cooldown")
	thief.transform_cd = 0.0
	thief.carrying = "belt"
	sim.apply_action(1, "transform", "wrestler")
	_assert(thief.pending_type != "wrestler", "transform blocked while carrying")
	thief.carrying = ""
	thief.jailed = true
	sim.apply_action(1, "transform", "wrestler")
	_assert(thief.type == "archer", "jailed thief cannot transform")

func _test_delivery_win() -> void:
	var sim := _playing(3)
	_force_roles(sim, 1, 2)
	sim.objectives_needed = 1
	var thief: Dictionary = sim.players[1]
	var t: Dictionary = sim.treasures[0]
	thief.x = t.x
	thief.z = t.z
	sim.apply_action(1, "observe")
	var craft: Array = sim.craft_spots[0]
	thief.x = float(craft[0])
	thief.z = float(craft[1])
	sim.apply_action(1, "craft")
	sim.apply_action(1, "craft_submit", thief.craft_pattern.duplicate())
	thief.x = t.x
	thief.z = t.z
	sim.apply_action(1, "swap")
	thief.x = sim.escape_pos.x
	thief.z = sim.escape_pos.y
	sim.apply_action(1, "escape")
	sim.tick_sim(0.05)
	_assert(sim.phase == "results" and sim.winner == "thieves", "thieves win after delivering the required prizes")

func _book_target(sim: MatchSim, police_id: int, actor_id: int) -> void:
	var police: Dictionary = sim.players[police_id]
	var target_pos := Vector2.ZERO
	var found := false
	for p in sim.players.values():
		if p.actor == actor_id:
			target_pos = Vector2(p.x, p.z)
			found = true
	for npc in sim.npcs:
		if npc.id == actor_id:
			target_pos = Vector2(npc.x, npc.z)
			found = true
	_assert(found, "book target exists")
	police.x = target_pos.x
	police.z = target_pos.y
	sim.apply_action(police_id, "grab", actor_id)
	police.x = sim.detention_pos.x + 2.6
	police.z = sim.detention_pos.y
	sim.apply_action(police_id, "interact")

func _test_grab_book_thief() -> void:
	var sim := _playing(4)
	_force_roles(sim, 1, 2)
	sim.players[1].x = 0
	sim.players[1].z = -10
	_book_target(sim, 2, sim.players[1].actor)
	_assert(sim.players[1].jailed, "booking a thief jails them")
	_assert(sim.arrest_chances == 3, "jailing a thief does not spend a chance")
	sim.tick_sim(0.05)
	_assert(sim.phase == "playing", "jailbreak window stays open after the last thief is booked")
	for _i in 250:
		sim.tick_sim(0.05)
	_assert(sim.phase == "results" and sim.winner == "guards", "police win when every thief stays jailed")

func _test_wrong_arrest_pool() -> void:
	var sim := _playing(5)
	_force_roles(sim, 1, 2)
	var chances := sim.arrest_chances
	for i in chances:
		var npc: Dictionary = sim.npcs[i]
		npc.x = 2
		npc.z = -12
		_book_target(sim, 2, npc.id)
	_assert(sim.arrest_chances <= 0, "wrong arrests spend the team pool")
	_assert(sim.panic_left > 0.0 or sim.phase == "results", "wrong arrest panics the crowd")
	sim.tick_sim(0.05)
	_assert(sim.phase == "results" and sim.winner == "thieves", "empty arrest pool lets thieves win")

func _test_bump_rescue() -> void:
	var sim := MatchSim.new(9)
	sim.practice = true
	sim.add_player(1, "T1")
	sim.add_player(2, "T2")
	sim.add_player(3, "P")
	sim.start_round()
	sim.phase = "playing"
	sim.players[1].role = "thief"
	sim.players[2].role = "thief"
	sim.players[3].role = "guard"
	sim.players[3].type = "police"
	sim.players[1].x = 0
	sim.players[1].z = -10
	sim.players[3].x = 0.4
	sim.players[3].z = -10
	sim.apply_action(3, "grab", sim.players[1].actor)
	_assert(sim.players[1].carried_by == 3, "police can carry a suspect")
	sim.players[2].x = 0.5
	sim.players[2].z = -10
	sim.apply_action(2, "bump")
	_assert(sim.players[1].carried_by == 0, "bump frees a carried prisoner")
	_assert(sim.players[2].bump_cd > 0.0, "bump starts a cooldown")

func _test_jailbreak_and_outside_rescue() -> void:
	var sim := _playing(12)
	_force_roles(sim, 1, 2)
	sim.players[1].x = 1
	sim.players[1].z = -11
	_book_target(sim, 2, sim.players[1].actor)
	_assert(sim.players[1].jailed, "thief starts jailbreak jailed")
	sim.players[2].x = 0
	sim.players[2].z = 0
	var guard := 0
	while sim.players[1].jailed and guard < 400:
		var marker: float = sim.snapshot_for(1).you.escape_marker
		if absf(marker - 0.5) <= 0.16:
			sim.apply_action(1, "escape_tap")
		sim.tick_sim(0.05)
		guard += 1
	_assert(not sim.players[1].jailed, "rope minigame frees a jailed thief")
	# Book again, then free from outside.
	sim.players[1].x = 1
	sim.players[1].z = -11
	_book_target(sim, 2, sim.players[1].actor)
	sim.players[2].x = 0
	sim.players[2].z = 8
	# A second thief opens the ger. Reuse police? Need a free thief. Use player 1 jailed and add helper.
	sim.add_player(4, "Helper")
	sim.players[4].role = "thief"
	sim.players[4].x = sim.detention_pos.x + 2.8
	sim.players[4].z = sim.detention_pos.y
	sim.players[4].open_t = 0.05
	for _i in 90:
		sim.tick_sim(0.05)
	_assert(not sim.players[1].jailed, "outside rescue frees jailed thieves")

func _test_maps_and_collision() -> void:
	for map_id in MapCatalog.IDS:
		var sim := MatchSim.new(21)
		sim.settings.map = map_id
		sim.add_player(1, "A")
		sim.add_player(2, "B")
		sim.start_round()
		_assert(sim.map_id == map_id, "map loads: %s" % map_id)
		var seen: Dictionary = {}
		for npc in sim.npcs:
			seen[npc.type] = int(seen.get(npc.type, 0)) + 1
			_assert(npc.type != "police", "no decorative police on %s" % map_id)
		for type_id in MatchSim.CROWD_TYPES:
			_assert(int(seen.get(type_id, 0)) >= 6, "%s has crowd type %s" % [map_id, type_id])
		var blocker: Dictionary = sim.map.blockers[0]
		var sample := Vector2(float(blocker.x), float(blocker.z))
		_assert(sim._blocked(sample, 0.2), "%s collision blocks a solid" % map_id)
		sim.phase = "playing"
		sim.players[1].role = "thief"
		sim.players[1].x = sample.x
		sim.players[1].z = sample.y
		var before := Vector2(sim.players[1].x, sim.players[1].z)
		sim.set_input(1, 1, 0, false)
		sim.tick_sim(0.2)
		var after := Vector2(sim.players[1].x, sim.players[1].z)
		_assert(after.distance_to(before) < 1.5, "%s collision stops walking through solids" % map_id)

func _test_craft_is_server_scored() -> void:
	var sim := _playing(15)
	_force_roles(sim, 1, 2)
	var thief: Dictionary = sim.players[1]
	var t: Dictionary = sim.treasures[0]
	thief.x = t.x
	thief.z = t.z
	sim.apply_action(1, "observe")
	var craft: Array = sim.craft_spots[0]
	thief.x = float(craft[0])
	thief.z = float(craft[1])
	sim.apply_action(1, "craft")
	var pattern: Array = thief.craft_pattern.duplicate()
	sim.apply_action(1, "craft_result", 1.0)
	_assert(not thief.fakes.has(t.id), "client craft score is ignored")
	var wrong: Array = []
	for _i in pattern.size():
		wrong.append(0 if int(pattern[0]) != 0 else 1)
	# Submit the real pattern for a high score.
	sim.apply_action(1, "craft_submit", pattern)
	_assert(float(thief.fakes.get(t.id, 0)) >= 0.9, "server scores the submitted pattern")

func _test_movement_authority() -> void:
	var sim := _playing(6)
	_force_roles(sim, 1, 2)
	sim.players[1].x = 0
	sim.players[1].z = -12
	var start_x: float = sim.players[1].x
	sim.set_input(1, 1, 0, false)
	sim.tick_sim(0.5)
	_assert(sim.players[1].x > start_x, "server applies movement")
	sim.players[1].x = 1000
	sim.tick_sim(0.05)
	_assert(sim.players[1].x <= float(sim.map.half) + 0.01, "server clamps out of bounds movement")
	sim.apply_action(1, "jump")
	sim.tick_sim(0.05)
	_assert(sim.players[1].y > 0.0, "jump leaves the ground")

func _test_disconnect_online_is_ghost() -> void:
	var sim := MatchSim.new(8)
	sim.practice = false
	sim.add_player(1, "A")
	sim.add_player(2, "B")
	sim.start_round()
	sim.phase = "playing"
	sim.remove_player(2)
	_assert(sim.players.has(2) and sim.players[2].ghost and not sim.players[2].bot, "online disconnect becomes a ghost, not a bot")

func _test_timeout_police_win() -> void:
	var sim := _playing(18)
	_force_roles(sim, 1, 2)
	sim.time_left = 0.01
	sim.tick_sim(0.05)
	_assert(sim.phase == "results" and sim.winner == "guards", "timeout is a police win")

func _test_quickchat_roles() -> void:
	var sim := _playing(19)
	_force_roles(sim, 1, 2)
	sim.apply_action(2, "quickchat", "qc_police")
	_assert(str(sim.players[2].speech) != "qc_police", "police cannot send thief quick chat")
	sim.apply_action(2, "quickchat", "qc_suspect")
	_assert(str(sim.players[2].speech) == "qc_suspect", "police can send suspect spotted")
	sim.apply_action(1, "quickchat", "qc_suspect")
	_assert(str(sim.players[1].speech) != "qc_suspect", "thief cannot send police quick chat")
	sim.apply_action(1, "quickchat", "qc_police")
	_assert(str(sim.players[1].speech) == "qc_police", "thief can warn that police are near")
	var en: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://i18n/en.json"))
	var mn: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://i18n/mn.json"))
	for key in ["qc_police", "qc_go", "qc_help", "qc_fake", "qc_carry", "qc_suspect", "qc_backup", "qc_booking", "qc_search", "qc_clear"]:
		_assert(en.has(key) and mn.has(key), "quick chat translated: %s" % key)
		_assert(str(mn[key]) != str(en[key]), "Mongolian quick chat differs: %s" % key)
