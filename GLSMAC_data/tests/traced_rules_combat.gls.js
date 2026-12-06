const behavior = #include('./_behavior');
const combat = #include('../default/game/combat');

behavior.scenario('TracedRules.combat covers strategic psi, terrain defense, base morale, artillery, and interceptors', () => {
	const psi = combat.strategic_psi({
		faction: 1,
		faction_psi_percent: 20,
		enemy_best_weapon: 6,
		enemy_best_armor: 4,
		land_psi_offense: 3,
		land_psi_defense: 2,
		dream_twister_owner: 1,
		neural_amplifier_owner: 2,
	});
	// weapon_base = 4*3/2 = 6 -> *120/100 = 7 -> *150/100 = 10
	// armor_base = 6*2/3 = 4 -> *120/100 = 4 (does not own Neural Amplifier)
	test.assert(psi.weapon_score == 10 && psi.armor_score == 4);

	const fungus_pholus = combat.terrain_defense({
		altitude: 3,
		rockiness: 0,
		surface: 2,
		feature: 0,
		defender: { triad: 0, is_native: false, faction: 2 },
		attacker: { triad: 0, is_native: false, faction: 1 },
		pholus_owner: 2,
	});
	test.assert(fungus_pholus.factor_half_units == 4 && fungus_pholus.terrain_label == 3);

	const morale = combat.base_morale({
		pending_morale: (0 - 2),
		faction_psi: 25,
		facilities: 4 + 32 + 2,
		owned_projects: 16 + 128,
	});
	// has_command(2) + has_bio(2) = 4, halved by pending_morale <= -2 -> 2
	// breeding = bio_lab(1) + has_bio(1) + xeno_dome(1) = 3
	// native_lifecycle = 3 + dream_twister(1) + faction_psi!=0(1) = 5
	test.assert(morale.conventional_land == 2 && morale.conventional_sea == 1 && morale.breeding_modifier == 3 && morale.native_lifecycle_modifier == 5);

	const duel = combat.artillery_strengths({
		mode: 0,
		attacker: { triad: 0, altitude: 4, weapon: 6, armor: 1, morale: 2 },
		defender: { triad: 1, altitude: 2, weapon: 6, armor: 2, morale: 2 },
	});
	// Land vs Sea duel gives attacker +50% LandGuns bonus
	test.assert(duel.strengths[0] == 2304 && duel.strengths[1] == 1536 && #sizeof(duel.attacker_modifiers) == 1);

	const intercept = combat.interceptor_dispatch({
		map_width: 16,
		map_height: 8,
		defending_faction: 1,
		flat: false,
		target: [4, 4],
		units: [
			{ position: [2, 4], site: 2, owner: 1, triad: 1, carrier_deck: true, offense: 4, reactor: 2, damage: 0 },
			{ position: [2, 4], site: 2, owner: 1, triad: 2, air_superiority: true, offense: 6, reactor: 1, damage: 0 },
		],
	});
	test.assert(intercept.dispatched == 1 && intercept.units[1].position == [4, 4]);
});

behavior.scenario('TracedRules.combat verifies tactical abilities: Empath, Trance, Blink, Jammer, AAA, SAM, Resonance, Wave', () => {
	const F = combat.ability_flags;

	// Empath Song (+50%) + Resonance Attack (+25%) vs Hypnotic Trance (+50%) + Resonance Defense (+25%)
	const psi_res = combat.tactical_strength({
		attacker: { triad: 0, speed: 1, weapon: (0 - 1), armor: 1, resonance_weapon: true, morale: 2, abilities: F.EMPATH },
		defender: { triad: 0, speed: 1, weapon: 1, armor: (0 - 1), resonance_armor: true, morale: 2, abilities: F.TRANCE },
	});
	// off: 3*256*(2+6)/8 = 768 -> *125/100 = 960 -> *150/100 = 1440
	// def: 2*64*(2+6)/8 = 128 -> *4 = 512 -> *150/100 = 768 -> *125/100 = 960
	test.assert(psi_res.strengths == [1440, 960]);
	test.assert(#sizeof(psi_res.attacker_modifiers) == 2 && psi_res.attacker_modifiers[1].label == 'empath');
	test.assert(#sizeof(psi_res.defender_modifiers) == 2 && psi_res.defender_modifiers[0].label == 'trance');

	// Dissociative Wave blocks Empath Song
	const wave_res = combat.tactical_strength({
		attacker: { triad: 0, speed: 1, weapon: (0 - 1), armor: 1, morale: 2, abilities: F.EMPATH },
		defender: { triad: 0, speed: 1, weapon: 1, armor: (0 - 1), morale: 2, abilities: F.DISSOCIATIVE_WAVE },
	});
	test.assert(wave_res.strengths == [768, 512] && #sizeof(wave_res.attacker_modifiers) == 0);

	// Blink Displacer bypasses Perimeter Defense and Tachyon Field
	const no_blink = combat.tactical_strength({
		attacker: { triad: 0, speed: 1, weapon: 4, armor: 1, morale: 2, abilities: 0 },
		defender: { triad: 0, speed: 1, weapon: 1, armor: 2, morale: 2, abilities: 0 },
		base_population: 4,
		facilities: 4 + 8,
	});
	const with_blink = combat.tactical_strength({
		attacker: { triad: 0, speed: 1, weapon: 4, armor: 1, morale: 2, abilities: F.BLINK },
		defender: { triad: 0, speed: 1, weapon: 1, armor: 2, morale: 2, abilities: 0 },
		base_population: 4,
		facilities: 4 + 8,
	});
	// Perimeter + Tachyon gives +200% (3x) when no blink; Blink removes it completely
	test.assert(no_blink.strengths[1] == 1536 && with_blink.strengths[1] == 512);

	// Comm Jammer (+50% vs fast land) and AAA (+100% vs air)
	const jammer = combat.tactical_strength({
		attacker: { triad: 0, speed: 2, weapon: 4, armor: 1, morale: 2 },
		defender: { triad: 0, speed: 1, weapon: 1, armor: 2, morale: 2, abilities: F.JAMMER },
	});
	test.assert(jammer.strengths[1] == 768 && jammer.defender_modifiers[0].label == 'jammer');

	const aaa = combat.tactical_strength({
		attacker: { triad: 2, speed: 8, weapon: 4, armor: 1, morale: 2, abilities: F.SAM },
		defender: { triad: 0, speed: 1, weapon: 1, armor: 2, morale: 2, abilities: F.AAA },
	});
	// SAM attacking ground gets -50% ground_strike; AAA gets +100% tracking
	test.assert(aaa.strengths == [512, 1024] && aaa.attacker_modifiers[0].label == 'ground_strike' && aaa.defender_modifiers[0].label == 'tracking');
});

behavior.scenario('TracedRules.combat verifies best defender, promotion, withdrawal, battle resolution, and Planet Buster / Flechette / ODP', () => {
	const bd = combat.best_defender({
		attacker: { profile: 13, morale: 2, damage: 0 },
		stack: [
			{ profile: 1, morale: 2, damage: 0 },
			{ profile: 8, morale: 2, damage: 0 },
		],
		site: 0,
	});
	// Against a Jet (profile 13), AAA defender (profile 8, slot 2) beats ordinary garrison (profile 1, slot 1)
	test.assert(bd.selected == 2);

	const prom = combat.promote({ morale: 1, social: 0, faction_morale: 0, armor: 2, seed: 42 });
	test.assert(prom.morale == 2 && prom.effective_before == 1 && prom.effective_after == 2);

	const mono = combat.monolith({ morale: 2, damage: 4, visited: false, turn: 50, seed: 7 });
	test.assert(mono.damage == 0 && mono.morale == 3 && mono.movement_spent == 3);

	const ret = combat.retreat({ attacker: 0, defender: 1, reactor: 1, damage: 0, terrain: 0, stack_size: 1 });
	test.assert(ret.attacker_speed == 3 && ret.defender_speed == 6 && ret.withdrawal_damage_countdown == 5);

	const wd = combat.withdrawal({ defender: 1, damage: 0, offense_strength: 500, defense_strength: 100, blocked: 0, seed: 12345 });
	test.assert(wd.initial_countdown == 5 && wd.defender_moved == 1);

	const so = combat.stack_order({ order: [0, 1, 2], selected: 2 });
	test.assert(so.units[2].links == [0, (0 - 1)] && so.units[0].links == [1, 2]);

	const rd = combat.round({
		attacker: { triad: 0, plan: 0, reactor: 2, damage: 0 },
		defender: { triad: 0, plan: 0, reactor: 1, damage: 0 },
		offense: 1024,
		defense: 512,
		psi_source: 0,
		seed: 99,
	});
	// Original game GCD reduction loop stops at d < min(oa, od), leaving [20, 5] for 20480:5120
	test.assert(rd.hit_points == [20, 10] && rd.displayed_odds == [20, 5]);

	const bmb = combat.bombard({
		defender: { triad: 0, plan: 0, reactor: 1, damage: 0 },
		site: 2,
		caps: [50, 50, 100],
		offense: 1000,
		defense: 100,
		seed: 1,
	});
	test.assert(bmb.minimum_hp == 5 && bmb.damage_after <= 5);

	const coll = combat.collateral({
		attacker: { triad: 0, plan: 0, reactor: 1, damage: 0 },
		stack: [
			{ triad: 0, plan: 0, reactor: 1, damage: 0 },
			{ triad: 0, plan: 1, reactor: 1, damage: 0 },
		],
		primary: 1,
		site: 0,
		owner: 2,
	});
	test.assert(coll.damaged_count == 2 && coll.damage_after == [3, 3] && !coll.wipe_stack);

	const ba = combat.base_assault({ population: 4, gas: true, protection: 0, objective: false, difficulty: 3 });
	// 4 -> -1 = 3 -> /2 = 1
	test.assert(ba.population_after == 1 && ba.next_action == 2);

	const adj = combat.adjust({ attacker_owner: 1, defender_owner: 2, human: 0, difficulty: 3, gas: true, offense: 200, defense: 100 });
	test.assert(adj.after_gas == 300 && adj.modifier == 'nerve_gas' && adj.modifier_percent == 50);

	const gd = combat.gas_decision({ ability: true, policy: 4, repealed: false, apply: true });
	test.assert(gd.activated == 1 && gd.offense == 382 && gd.diplomacy_after != null);

	const ab = combat.air_battle({ attacker: 13, defenders: [14], site: 0, damage: 0, morale: 2, seed: 123 });
	test.assert(ab.defender_slot == 1 && ab.mode == 26 && #sizeof(ab.round_damage) > 0);

	const elim = combat.elimination({ operation: 0, layout: 0, profiles: [0, 0], target: 0, turn: 100 });
	test.assert(elim.single_kill_result == 1 && elim.vehicle_count == 3);

	const amph = combat.amphibious({ gate: 0, origin_altitude: 3, target_altitude: 0, target_base: true, pods: false, feedback: 0 });
	test.assert(!amph.allow && amph.message == 'AMPHIBBASE');

	// Flechette Defense + Orbital Defense Pod + ODP final sacrifice!
	const flechette_miss_beyond = combat.planetary_interception({
		pods: 0,
		used: 0,
		flechette: 5,
		owner: 2,
		center: [8, 8],
		wrap: false,
		seed: 1,
	});
	// Beyond range (> 2): no attempt made, not intercepted
	test.assert(!flechette_miss_beyond.intercepted && #sizeof(flechette_miss_beyond.attempts) == 0);

	const odp_sacrifice = combat.planetary_interception({
		pods: 1,
		used: 1,
		flechette: 0,
		owner: 2,
		center: [8, 8],
		wrap: false,
		seed: 1,
	});
	// All pods already used this turn, but pods > 0 -> OrbitalSacrifice intercepts and consumes 1 pod!
	test.assert(odp_sacrifice.intercepted && odp_sacrifice.pods_after == 0 && odp_sacrifice.used_after == 0);
	test.assert(odp_sacrifice.attempts[0].source == 2);

	const blast = combat.planetary_blast({
		reactor: 2,
		plan: 0,
		center: [8, 8],
		wrap: false,
		occupant: 2,
		owner: 2,
		offset: [2, 0],
	});
	// Reactor 2 -> radius 2 -> (2*2+1)^2 = 25 spiral positions; base hit at offset [2, 0]
	test.assert(blast.radius == 2 && blast.search_positions == 25 && blast.base_victim == 2 && blast.next_action == 2);

	const patroc = combat.planetary_atrocity({ base_owner: 2, unit_owner: (0 - 1), prior_major: 0, repealed: false, difficulty: 3 });
	test.assert(patroc.dispatched_arguments == [1, 2] && patroc.diplomacy_after.major_atrocities == 1 && patroc.diplomacy_after.blemishes == 6);

	const crater = combat.planetary_crater({ level: 4, surrounding: 4, steps: 2, center: [6, 4], wrap: false, seed: 77 });
	test.assert(#sizeof(crater.passes) == 2 && crater.passes[1].level == 2 && crater.planet_busting_active == 1);
});
