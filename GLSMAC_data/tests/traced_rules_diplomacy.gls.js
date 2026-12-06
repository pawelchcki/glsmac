const behavior = #include('./_behavior');
const probe_rules = #include('../default/game/probe_rules');
const subversion = #include('../default/game/probe_subversion');

behavior.scenario('TracedRules.diplomacy covers probe morale/odds and mind-control pricing (including nerve-stapled & encrypted)', () => {
	// Probe morale: base 2 + actor_probe(2) + Telepathic Matrix(2) = 6 (clamped)
	const pm = probe_rules.morale_rates({
		actor: 1,
		target: 2,
		unit_morale: 2,
		actor_probe: 2,
		target_probe: 0,
		telepathic_matrix: 1,
		target_base: 2,
		algorithmic_enhancement: true,
		hunter_seeker: false,
		risk: 2,
	});
	test.assert(pm.effective_morale == 6 && pm.rate_return > 0);

	// Hunter-Seeker double-halving quirk on probe_success
	const hs = probe_rules.mission_odds({
		target_faction: 2,
		morale: 4,
		difficulty: 1,
		probe_rating: 0,
		base: 1,
		enhanced: false,
		hunter_seeker: true,
	});
	// denom = 4/2 + 1 = 3; success = 100 - 33 = 67 -> /2 = 33 (displayed) -> /2 = 16 (returned)
	test.assert(hs.returned == 16 && hs.dialog_odds == '33%, 50%');

	// Mind control pricing: HQ returns -1 for direct mind control, positive for corner_market
	const hq_quote = subversion.mind_control_quote({
		hq_x: 4,
		hq_y: 4,
		base_x: 4,
		base_y: 4,
		population: 5,
		target_credits: 200,
	});
	test.assert(hq_quote.mind_control == (0 - 1) && hq_quote.corner_market > 0);

	// Nerve-stapled base halves distance (raising price!) and encrypted garrison doubles unit multiplier!
	const base_plain = subversion.mind_control_quote({
		hq_x: 0,
		hq_y: 0,
		base_x: 8,
		base_y: 8,
		population: 4,
		stapled: false,
		target_credits: 0,
		garrison: [{ plan: 1, encrypted: false }],
	});
	const base_stapled_enc = subversion.mind_control_quote({
		hq_x: 0,
		hq_y: 0,
		base_x: 8,
		base_y: 8,
		population: 4,
		stapled: true,
		target_credits: 0,
		garrison: [{ plan: 1, encrypted: true }],
	});
	test.assert(base_stapled_enc.mind_control > base_plain.mind_control);

	const wmc = subversion.world_mind_control_cost({
		population: 4,
		energy: 100,
		hq: 2,
		garrison: 2,
		stapled: true,
		state: 0,
	});
	test.assert(wmc > 0);
});

behavior.scenario('TracedRules.diplomacy covers Council votes, friction/mood/patience, atrocities, AI design/tech, and scoring', () => {
	// Council standings: Empath Guild (3/2) + Clinical Immortality (x2), aliens excluded in expansion
	const standings = TracedRules.diplomacy.council_standings({
		bases: [
			{ owner: 1, population: 10 },
			{ owner: 2, population: 12 },
			{ owner: 3, population: 20 },
		],
		empath_guild_base: 0,
		clinical_immortality_base: 0,
		expansion: true,
		alien_factions: [3],
		living_factions: [1, 2, 3],
	});
	// Faction 1: 10 * 3/2 = 15 * 2 = 30; Faction 2: 12; Faction 3 (alien): 0, not eligible
	test.assert(standings[0].votes == 30 && standings[0].eligible == true);
	test.assert(standings[1].votes == 12 && standings[1].eligible == true);
	test.assert(standings[2].votes == 0 && standings[2].eligible == false);

	test.assert(TracedRules.diplomacy.world_council_votes({
		faction: 1,
		bases: [{ owner: 1, population: 10 }],
		guild_base: 0,
		immortality_base: (0 - 1),
		expansion: true,
	}) == 15);

	// Friction / mood / patience (surrendered Pact gives patience = 500)
	const fric = TracedRules.diplomacy.friction_sequence({
		owner: 1,
		partner: 2,
		cache_owner: 1,
		cache_partner: 2,
		friction: 5,
		cached: 5,
		status: 1 + 33554432,
		reverse_status: 16,
		deltas: [4, 20],
	});
	test.assert(fric[0].friction == 9 && fric[0].mood == 4 && fric[0].patience == 500 && fric[0].reverse_patience == 1);
	test.assert(fric[1].friction == 20);

	// Two-party atrocity: ordinary with charter active adds sanctions (10 * atrocities)
	const at = TracedRules.diplomacy.two_party_atrocity({
		actor: 1,
		victim: 2,
		actor_human: true,
		event: 0,
		skip_initial_check: true,
		skip_species_check: true,
		difficulty: 3,
		atrocities: 0,
		blemishes: 0,
		gifts: 0,
	});
	test.assert(at.atrocities == 1 && at.sanctions == 10 && at.reputation == 1);

	// AI design selectors: weapon, armor (classic vs expansion), chassis, reactor
	const wslot = TracedRules.diplomacy.select_weapon({
		components: [
			{ slot: 0, tech: (0 - 1), offense: 1, mode: 0, cost: 1 },
			{ slot: 1, tech: 5, offense: 4, mode: 0, cost: 4 },
		],
		known_techs: [5],
		budget: 4,
		restrict_modes: false,
	});
	test.assert(wslot == 1);

	const aslot_classic = TracedRules.diplomacy.select_armor({
		components: [
			{ slot: 1, tech: (0 - 1), defense: 2, cost: 2 },
			{ slot: 11, tech: (0 - 1), defense: 6, cost: 4 },
		],
		known_techs: [],
		budget: 10,
		expansion: false,
	});
	const aslot_exp = TracedRules.diplomacy.select_armor({
		components: [
			{ slot: 1, tech: (0 - 1), defense: 2, cost: 2 },
			{ slot: 11, tech: (0 - 1), defense: 6, cost: 4 },
		],
		known_techs: [],
		budget: 10,
		expansion: true,
	});
	test.assert(aslot_classic == 1 && aslot_exp == 11);

	const cslot = TracedRules.diplomacy.pick_chassis({
		components: [
			{ slot: 0, tech: (0 - 1), triad: 0, speed: 1, range: 0, missile: false },
			{ slot: 1, tech: 2, triad: 0, speed: 2, range: 0, missile: false },
		],
		known_techs: [2],
		triad: 0,
		speed_request: 2,
	});
	test.assert(cslot == 1);

	const rlevel = TracedRules.diplomacy.select_reactor({
		components: [
			{ slot: 0, tech: (0 - 1) },
			{ slot: 1, tech: 10 },
		],
		known_techs: [10],
	});
	test.assert(rlevel == 2);

	// AI tech valuation & research selection
	const tv = TracedRules.diplomacy.tech_valuation({
		faction: 1,
		tech: 10,
		weights: [1, 3, 2, 1],
		priorities: [0, 1, 0, 0],
		human: false,
		blind: false,
		tech_flags: 1,
		owners: 0,
	});
	// weighted: 1 + 3*(1+2) + 2 + 1 = 13 -> Secrets x6 = 78
	test.assert(tv.research_value == 78 && tv.trade_value == 10);

	const sel = TracedRules.diplomacy.select_research_tech({
		faction: 1,
		human: false,
		blind: true,
		expansion: true,
		priorities: [1, 0, 0, 0],
		former_tech: 6,
		seed: 42,
		choices: [
			{ id: 1, weights: [2, 2, 2, 2], owned: false },
			{ id: 6, weights: [1, 0, 1, 0], owned: false },
		],
	});
	test.assert(sel.selected == 6);

	// Faction score, rankings, endgame rating %, and scenario objective count
	const fs = TracedRules.diplomacy.faction_score({
		faction: 1,
		home_pop: 20,
		projects: 2,
		owned_prefix: 15,
		thoughts: 1,
		ironman: true,
		native_life: 1,
	});
	// 20 + 50 + 15 + 10 = 95, ironman x2 = 190
	test.assert(fs.total == 95 && fs.stored_score == 190);

	const rank = TracedRules.diplomacy.faction_rankings({
		alive: 6,
		human: 2,
		sort: true,
		offense: 1,
		population: [10, 5, 0, 0, 0, 0, 0],
		unit_counts: [4, 2, 0, 0, 0, 0, 0],
	});
	test.assert(rank.factions_by_rank[7] == 1 && rank.rank_by_faction[1] == 7 && rank.first_human == 1);

	// Endgame rating % across Citizen (6/160) and Transcend (15/160) + Intense Rivalry (+1/160)
	test.assert(TracedRules.diplomacy.endgame_rating_percent({ difficulty: 0, intense_rivalry: false, score_points: 873 }) == 32);
	test.assert(TracedRules.diplomacy.endgame_rating_percent({ difficulty: 5, intense_rivalry: true, score_points: 1000 }) == 100);

	const obj = TracedRules.diplomacy.scenario_objective_count({
		faction_id: 1,
		alive: true,
		energy_credits: 50,
		all_bases: false,
		count_population: true,
		count_credits: false,
		bases: [{ owner: 1, population: 6, objective: true }],
		vehicles: [{ owner: 1, objective: true }],
	});
	// 1 base objective + 6 pop + 1 vehicle objective = 8
	test.assert(obj == 8);
});

behavior.scenario('Live Game::Wrap exposes game.get_traced_rules() and wired probe/combat gameplay modules', () => {
	const rf = test.rules_fixture();
	const g = rf.game;
	const tr = g.get_traced_rules();
	test.assert(#typeof(tr) == 'Object');
	test.assert(tr.economy.specialist_role_output('TRANSCEND').labs == 4);
	test.assert(tr.world.drop_range({ faction: 1, width: 80, height: 40, ordinary_range: 8, elevator_owner: 1 }) == 80);
	test.assert(tr.combat.planetary_blast({ reactor: 2, plan: 0, center: [8, 8], owner: 1 }).radius == 2);
	test.assert(tr.diplomacy.endgame_rating_percent({ difficulty: 5, intense_rivalry: false, score_points: 1600 }) == 150);
	rf.reset();
});
