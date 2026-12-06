const behavior = #include('./_behavior');

behavior.scenario('TracedRules.world covers tile yields, terraforming, elevation fees, prototype costs, and upgrades', () => {
	// Freshwater Sea (+1 nutrient) ignores landmark_disabled bit; Borehole yields 0/6/6 when caps lifted
	const fw = TracedRules.world.tile_yields({
		altitude: 2,
		surface: 0,
		landmark: 8,
		landmark_disabled: true,
	});
	test.assert(fw.yields.nutrients == 2);

	const bh = TracedRules.world.tile_yields({
		altitude: 3,
		surface: 16,
		techs: [49, 60, 59],
	});
	test.assert(bh.yields == { nutrients: 0, minerals: 6, energy: 6 });

	// Former work: Super Former + Weather Paradigm -> 2*2*3/2 = 6 pts/turn
	const fw_work = TracedRules.world.former_work({
		action: 0,
		altitude: 3,
		has_farm: true,
		rule_turns: 4,
		advanced_rule_turns: 8,
		super_former: true,
		weather_paradigm: true,
		moves_spent: 0,
		work_done: 0,
	});
	// Auto-promotes Farm(0) -> Soil Enricher(1), 8*2 = 16 work - 6 = 10 -> (10+5)/6 = 2 remaining turns
	test.assert(fw_work.contribution_points == 6 && fw_work.remaining_turns == 2);

	// Elevation fee: sea tile with Doctrine: Air Power halves base cost
	const elev_fee = TracedRules.world.elevation_fee({
		target_x: 4,
		target_y: 4,
		map_width: 64,
		altitude: 2,
		doctrine_air_known: true,
		actor_faction: 1,
		bases: [{ x: 2, y: 2, owner: 1, population: 4 }],
	});
	// base = (5-2)^2 * 4 = 36 -> /2 (air power) = 18 -> dist = (2+2)/2 = 2 -> 36
	test.assert(elev_fee.energy_credits == 36);

	// Dual-ability prototype cost: second ability adds +1 factor; land surcharge adds +1 on land triad
	const pcost = TracedRules.world.prototype_cost({
		chassis_cost: 1,
		triad: 0,
		offense: 4,
		weapon_cost: 4,
		armor_cost: 2,
		reactor: 1,
		abilities: [
			{ slot: 1, cost_code: 1, land_surcharge: false },
			{ slot: 2, cost_code: 1, land_surcharge: true },
		],
	});
	test.assert(pcost > 0);

	// Planet Buster missile (offense >= 99) returns weapon_cost directly
	const buster_cost = TracedRules.world.prototype_cost({
		chassis_cost: 8,
		triad: 2,
		missile: true,
		offense: 99,
		weapon_cost: 16,
		armor_cost: 1,
		reactor: 2,
		abilities: [{ slot: 1, cost_code: 4, land_surcharge: false }],
	});
	test.assert(buster_cost == 16);

	// Upgrade quote with Nano Factory halving
	const upg_plain = TracedRules.world.upgrade_quote({
		source: { design_id: 0, chassis_speed: 1, weapon_cost: 1, armor_cost: 1, stored_rows: 2, prototyped: true },
		target: { design_id: 64, chassis_speed: 2, weapon_cost: 4, armor_cost: 2, stored_rows: 4, prototyped: true },
		owns_nano_factory: false,
	});
	const upg_nano = TracedRules.world.upgrade_quote({
		source: { design_id: 0, chassis_speed: 1, weapon_cost: 1, armor_cost: 1, stored_rows: 2, prototyped: true },
		target: { design_id: 64, chassis_speed: 2, weapon_cost: 4, armor_cost: 2, stored_rows: 4, prototyped: true },
		owns_nano_factory: true,
	});
	// 4 + (4-1) + (2-1) + (2-1) = 9 -> *10 = 90; with Nano Factory: 9/2 = 4 -> *10 = 40
	test.assert(upg_plain == 90 && upg_nano == 40);
});

behavior.scenario('TracedRules.world verifies movement steps, slot-15/slot-19 quirks, mobility, repair, climate, pods, and ZoC', () => {
	// Magtube = 0, Road = 1, slot-15 fungus = 1, slot-19 fungus with planet >= 1 = 1*road_rate
	const mag = TracedRules.world.movement_step_cost({
		source: { altitude: 3, has_tube: true },
		destination: { altitude: 3, has_tube: true },
		chassis: 0,
		road_rate: 3,
	});
	test.assert(mag == 0);

	const slot15_fungus = TracedRules.world.movement_step_cost({
		source: { altitude: 3 },
		destination: { altitude: 3, has_fungus: true },
		chassis: 0,
		unit_slot: 15,
		road_rate: 3,
	});
	test.assert(slot15_fungus == 1);

	const slot19_fungus = TracedRules.world.movement_step_cost({
		source: { altitude: 3 },
		destination: { altitude: 3, has_fungus: true },
		chassis: 1,
		chassis_speed: 2,
		unit_slot: 19,
		planet: 1,
		road_rate: 3,
	});
	test.assert(slot19_fungus == 3);

	// Unit speed: slot 19 returns 0; elite conventional unit gets +1 move
	const s19 = TracedRules.world.unit_speed({ design: 19, chassis: 0, chassis_speed: 1, road_rate: 3 });
	test.assert(s19.prototype_subunits == 0 && s19.vehicle_subunits == 0);

	const elite = TracedRules.world.unit_speed({ design: 0, chassis: 0, chassis_speed: 1, morale: 6, road_rate: 3 });
	test.assert(elite.prototype_subunits == 3 && elite.vehicle_subunits == 6 && elite.vehicle_without_elite_subunits == 3);

	// Transport capacity & slot-15 vehicle cargo quirk (morale + 1)
	test.assert(TracedRules.world.transport_capacity({ chassis: 3, chassis_cargo: 2, reactor: 2, has_heavy_transport: true }) == 6);
	test.assert(TracedRules.world.vehicle_cargo({ design: 15, stored_capacity: 2, morale: 4, psi_offense: false }) == 5);

	// Drop range with Space Elevator -> max(width, height)
	test.assert(TracedRules.world.drop_range({ faction: 1, width: 80, height: 40, ordinary_range: 8, elevator_owner: 1 }) == 80);

	// Air fuel: Copter (chassis 6) takes 3*reactor damage instead of immediate crash; Needlejet (5) crashes
	const copter_fuel = TracedRules.world.air_fuel({ chassis: 6, range_turns: 1, movement_turns: 0, moves_spent: 0, site: 0, reactor: 1, damage: 0 });
	test.assert(copter_fuel.turn_upkeep.damage == 3 && copter_fuel.turn_upkeep.checkpoint == 0);

	// Unit repair: Nano Factory full heals; Battle Ogre (Ogre1=7) never repairs
	const nano_rep = TracedRules.world.unit_repair({ unit: 0, reactor: 1, damage: 7, site: 0, project: 5, host: 1 });
	test.assert(nano_rep.unit.damage == 0);
	const ogre_rep = TracedRules.world.unit_repair({ unit: 7, reactor: 1, damage: 7, site: 6, project: 5, host: 1 });
	test.assert(ogre_rep.unit.damage == 7);

	const mono_enc = TracedRules.world.monolith_encounter({ unit: 0, damage: 5, sentry: false });
	test.assert(mono_enc.unit.damage == 0 && mono_enc.checkpoint == 1);

	// Map elevation, climate edit, seeded bonus/pod, and Zone of Control
	const elev = TracedRules.world.tile_elevation({ x: 4, y: 4, climate: 96, contour: 60, sea_level: 0 });
	test.assert(elev.altitude == 3 && elev.ocean == 0 && elev.elevation_m == 10);

	const clim = TracedRules.world.tile_climate_edit({ x: 2, y: 2, initial: { climate: 96 }, rain_to: 2, rock_to: 2, region_to: 5 });
	test.assert(clim.region_at == 5 && clim.after_rocky_set.rocky_flags == 128);

	const pod = TracedRules.world.seeded_bonus_pod({ x: 4, y: 4, altitude: 3, items: 268435456, map_seed: 1, no_scattering: false });
	test.assert(pod.pod_code == 1);

	const zoc = TracedRules.world.zone_of_control({
		width: 12,
		height: 8,
		x: 4,
		y: 4,
		altitude: 3,
		observer: 1,
		relations: [0, 0, 3],
		occupants: [{ x: 6, y: 4, altitude: 3, owner: 2, stack: [{ invisible: false, visible_to: 0 }] }],
	});
	test.assert(zoc.zoc_any == 3 && zoc.zoc_move == 3);
});
