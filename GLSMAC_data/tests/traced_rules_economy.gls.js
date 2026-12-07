const behavior = #include('./_behavior');
const specialists = #include('../default/game/base_specialist_bonus');
const stockpile = #include('../default/game/stockpile');
const social = #include('../default/game/social_engineering');

behavior.scenario('TracedRules.economy covers hurry quotes, 14-faction social engineering, energy allocation, eco-damage, and garrison psych', () => {
	// Hurry quote: secret project below early threshold AND below 4*mineral_factor doubles twice (4*2*2 = 16/mineral)
	const proj_hurry = social.hurry_quote({
		item: (0 - 70),
		cost_rows: 10,
		minerals: 0,
		industry: 0,
		map_size_level: 2,
		early_threshold: 10,
		faction_hurry_percent: 100,
		voice_built: false,
		credits: 2000,
		payment_kind: 0,
	});
	// target = 100, 4*100 = 400 -> *2 (early) = 800 -> *2 (<40) = 1600
	test.assert(proj_hurry.target_minerals == 100 && proj_hurry.full_cost_energy == 1600);

	// 14-faction Social Engineering: Hive Effic immunity, Cyborg Cybernetic impunity, Caretaker alien +50% upheaval
	const hive_se = social.evaluate_stock({
		faction: 'hive',
		current: [0, 0, 0, 0],
		proposed: [1, 2, 0, 0],
		human: true,
		difficulty: 3,
	});
	// Police State (-2 Effic) + Planned (-2 Effic) = -4 Effic, clamped to 0 by Hive Effic immunity!
	test.assert(hive_se.ratings[1] == 0 && hive_se.upheaval_credits == 81);

	const cyborg_se = social.evaluate_stock({
		faction: 'cyborg',
		current: [0, 0, 0, 0],
		proposed: [0, 0, 0, 1],
		human: true,
		difficulty: 3,
	});
	// Cybernetic gives -3 Police, ignored by Cyborg impunity on (3,1)!
	test.assert(cyborg_se.ratings[5] == 0 && cyborg_se.ratings[10] == 4);

	const alien_se = social.evaluate_stock({
		faction: 'caretake',
		current: [0, 0, 0, 0],
		proposed: [1, 0, 0, 0],
		human: true,
		difficulty: 2,
	});
	// 1 change at diff 2: 2 * 2^3 = 16, alien +50% = 24
	test.assert(alien_se.upheaval_credits == 24);

	// Energy allocation with facilities (Energy Bank +50% econ, Network Node +50% labs, Biology Lab +2 base labs)
	const energy = social.energy_allocation({
		map_width: 64,
		flat: false,
		base_x: 0,
		base_y: 0,
		has_hq: true,
		hq_x: 0,
		hq_y: 0,
		efficiency: 4,
		intake: 10,
		psych_tenths: 0,
		labs_tenths: 5,
		facilities: { energy_bank: true, network_node: true, biology_lab: true },
	});
	// raw split: 5 econ, 0 psych, 5 labs -> econ: (5*3+1)/2 = 8, labs: ((5+2)*3+1)/2 = 11
	test.assert(energy.surplus == 10 && energy.final_output.economy == 8 && energy.final_output.labs == 11);

	// Eco-damage with Tree Farm + Hybrid Forest zeroing terraforming weight
	const eco = social.eco_damage({
		minerals: 20,
		clean_mineral_modifier: 0,
		planet: 0,
		difficulty: 3,
		native_life: 1,
		tech_ranking: 20,
		facilities: { tree_farm: true, hybrid_forest: true, centauri_preserve: true },
		tiles: [{ slot: 1, worked: true, items: 512 + 4 }],
	});
	test.assert(eco.terraform_weight == 0 && eco.mineral_intake == 20);

	// Garrison support & psych: Clean Infantry exempt, Aircraft causes pacifism drone at Police -4
	const gp = social.garrison_psych({
		population: 6,
		support: 0,
		police: (0 - 4),
		talent: 0,
		difficulty: 3,
		psych: 0,
		faction_base_count: 1,
		units: [0, 2, 3],
	});
	test.assert(gp.support_eligible_units == 2 && gp.charged_units == 0 && gp.pacifism_units == 1 && gp.final_mood.drones == 4);
});

behavior.scenario('TracedRules.economy verifies all 7 specialists, orbital caps, Stockpile Energy, commerce, capture, lifecycle, and facilities', () => {
	// Live base_specialist_bonus now supports ALL 7 specialists via TracedRules!
	test.assert(specialists.for_job('TECHNICIAN') == { economy: 3, labs: 0, psych: 0 });
	test.assert(specialists.for_job('DOCTOR') == { economy: 0, labs: 0, psych: 2 });
	test.assert(specialists.for_job('LIBRARIAN') == { economy: 0, labs: 3, psych: 0 });
	test.assert(specialists.for_job('ENGINEER') == { economy: 3, labs: 2, psych: 0 });
	test.assert(specialists.for_job('EMPATH') == { economy: 2, labs: 0, psych: 2 });
	test.assert(specialists.for_job('THINKER') == { economy: 0, labs: 3, psych: 1 });
	test.assert(specialists.for_job('TRANSCEND') == { economy: 2, labs: 4, psych: 2 });
	test.assert(specialists.for_job('WORKER') == { economy: 0, labs: 0, psych: 0 });

	const spec_eval = specialists.evaluate({
		known_techs: { fusion_power: true, secrets_of_alpha_centauri: true },
		population: 6,
		minimum_size: 5,
		jobs: [0, 1],
		difficulty: 3,
	});
	// Technician(0) upgrades to Engineer(3) via Fusion Power; Doctor(1) stays Doctor unless Centauri Meditation known; best_job = Transcend(6)
	test.assert(spec_eval.best_job == 6 && spec_eval.assigned_jobs[0] == 3);

	// Orbital output: without Aerospace Complex / Space Elevator, 3 satellites -> (3+1)/2 = 2; with Aerospace -> 3 (capped by pop)
	const orb_half = specialists.orbital_output({
		population: 4,
		aerospace_complex: false,
		satellites: { nutrient: 3, mineral: 5, energy: 10 },
	});
	test.assert(orb_half.nutrient == 2 && orb_half.mineral == 3 && orb_half.energy == 4);

	const orb_full = specialists.orbital_output({
		population: 6,
		aerospace_complex: true,
		satellites: { nutrient: 3, mineral: 5, energy: 10 },
	});
	test.assert(orb_full.nutrient == 3 && orb_full.mineral == 5 && orb_full.energy == 6);

	// Stockpile Energy (live helper + Planetary Energy Grid +25%)
	test.assert(stockpile.income(4) == 2);
	test.assert(stockpile.income_with_grid(8, false) == 4);
	test.assert(stockpile.income_with_grid(8, true) == 5);

	// Ranked commerce
	const comm = social.ranked_commerce({
		bases: [
			{ owner: 1, gross_energy: 16 },
			{ owner: 2, gross_energy: 16 },
		],
		current_base: 0,
		commerce_tech_count: 1,
		factions: [
			{ slot: 1, rule_commerce: 1, pending_economy: 0, owned_commerce_techs: 1 },
			{ slot: 2, rule_commerce: 0, pending_economy: 0, owned_commerce_techs: 1 },
		],
		relations: [{ peer: 2, forward: 3, reverse: 3 }],
		governor: 1,
	});
	// raw = (16+16+7)/8 = 4, divisor = 2, eff1=2 -> (4*3+1)/2=6 + 1(gov) = 7
	test.assert(comm.current_rank == 0 && comm.import_energy[1] == 7 && comm.energy_intake_after_trade == 23);

	// Base capture: Punishment Sphere (26) guaranteed survival even on combat capture
	const cap = TracedRules.economy.base_capture({
		population: 5,
		other_base_pops: [4],
		defender_credits: 500,
		captor_credits: 100,
		facilities: [1, 6, 26],
		rng_seed: 1,
		probe: false,
		recapture: false,
	});
	test.assert(cap.energy_quote == 250 && cap.bases[0].population == 4 && cap.bases[0].facilities == [26]);

	// Growth lifecycle, happiness transition, colony pod cost, nutrient growth decision
	const gl = TracedRules.economy.growth_lifecycle({
		social_growth: 6,
		population: 4,
		nutrient_storage: 0,
		nutrient_intake: 10,
	});
	test.assert(gl.population == 5 && gl.events[0].event == 'boom_recalculation');

	const hap = TracedRules.economy.happiness_transition({
		population: 4,
		talents: 2,
		drones: 0,
		prior_age: false,
		prior_riot: false,
	});
	test.assert(hap.golden_age == true && hap.popup_requests == ['GOLDENAGE']);

	const cpod = TracedRules.economy.colony_pod_cost({
		population: 1,
		difficulty: 2,
		nutrient_storage: (0 - 2),
		objective: false,
		colony_plan: true,
	});
	test.assert(cpod.population == 0 && cpod.storage == 0 && cpod.base_removal_requested == true);

	const ngd = TracedRules.economy.nutrient_growth_decision({
		population: 7,
		hab_complex: false,
		hab_limit: 7,
		intake: 16,
		stock: 0,
	});
	test.assert(ngd.required_facility_id == 24 && ngd.population_goal == 7);

	// Production quote: slot-15 Spore Launcher gets Brood Pit -25% discount!
	const pq = TracedRules.economy.production_quote({
		unit_id: 15,
		stored_rows: 8,
		plan: 0,
		offense: 4,
		brood_pit: true,
	});
	test.assert(pq.production_rows == 6 && pq.has_prototype_surcharge == false);

	// Facility upkeep with Self-Aware Colony carry bit + facility availability
	const up = TracedRules.economy.facility_upkeep({
		facilities: [
			{ id: 2, upkeep: 1, cost_rows: 4 },
			{ id: 7, upkeep: 1, cost_rows: 8 },
		],
		project: 1,
		carry: false,
		credits: 50,
		initial_maintenance_total: 0,
	});
	// Self-Aware Colony: first quote 1 -> charge 0, carry=true; second quote 1 -> total 2 -> charge 1, carry=false
	test.assert(up.maintenance_total == 1 && up.credits == 49 && up.carry == false);

	const avail = TracedRules.economy.facility_availability({
		facility: 41,
		prerequisite: 1,
		installed: [],
		project: 10,
		host: 1,
	});
	// Space Elevator (10) owned enables Sky Hydroponics / Orbital facility (41) without Aerospace Complex (29)!
	test.assert(avail.available == true);
});
