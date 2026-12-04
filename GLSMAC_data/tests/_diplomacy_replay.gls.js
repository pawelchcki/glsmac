// The replay supplies only opening inputs here. The production event queue
// executes each reply and the world snapshot is round-tripped between replies.
return (initial, capital) => {
	const f = test.natural_startup_fixture(40,80,'flat-arid'); const game = f.game;
	#include('./_natural_startup_mechanics')(f);
	if (capital == true) { game.on('configure', (e) => { #include('../default/game/computer_production').configure(game); }); }
	f.initialize_declared_players(['GAIANS','HIVE','UNIVERSITY','MORGANITES','SPARTANS','BELIEVERS','PEACEKEEPERS']);
	f.configure_declared_world();
	#include('../default/game/computer_land_orders').configure(game);
	const source = #include('./_technology_rules_fixture');
	const rows = source.rows(); rows[6][6] = 'None';
	const rules = #include('../default/game/technology_rules').parse(test.parse_smac_text(source.source(rows), 'rules'));
	f.with_write(() => { game.technologies.replace(#include('../default/game/technology_rules').plan(rules, [])); });
	game.set('technology_rules',rules); game.set('technologies_initialized',true);
	const units = [];
	f.balance = (id, credits) => {
		const player = game.get_player(id); const prior = player.get_energy_state().credits;
		f.with_write(() => { player.change_energy(credits - prior, prior, 1); });
	};
	for (player of game.get_players()) {
		const id = player.id + 0; const seed = initial[id];
		for (let j = 0; j < 8; j++) { const row = seed[0][j]; f.declare_relationship(id, j - 1, row); }
		f.balance(id, seed[1]); f.set_declared_research(id, seed[2], (0 - 1), 0);
		const tile = game.tm.get_tile(seed[3],seed[4]);
		f.with_write(() => {
			const base = game.bm.spawn_base(player,tile,{name:'Capital ' + #to_string(id), facilities:['HEADQUARTERS']});
			base.create_pop({type:'DOCTOR'}); base.set('accumulated_nutrients',0);
			if (capital == true && id == 1) {
				for (rule of game.get('starting_unit_rules')) {
					if (rule.id == 'ColonyPod' || rule.id == 'ScoutPatrol') {
						player.add_production_choice(rule.choice,{type:'unit',id:rule.id,cost:rule.rows * 10,cost_rows:rule.rows,population_cost:rule.population});
					}
				}
				base.restore_production({choice_id:'SCOUT_PATROL',minerals:5,last_processed_turn:1},'');
			}
			const rover = #sizeof(seed) > 5 && seed[5] == 1;
			if (rover && !game.um.has_unit_definition('ScoutRover')) {
				game.um.define_unit('ScoutRover',{name:'Scout Rover',type:'static',morale:'STANDARD',movement_type:'land',movement_per_turn:2,
					render:{type:'sprite',file:'synthetic.pcx',x:0,y:0,w:1,h:1,cx:0,cy:0}});
			}
			const info = {def:rover ? 'ScoutRover' : 'ScoutPatrol',morale:2,health:1.0}; info.owner = player; info.tile = tile;
			const unit = game.um.spawn_unit(info); units :+ unit;
		});
	}
	f.process_events(); f.enable_movement();
	f.hide_rival = () => { f.place_diplomatic_unit(units[1].id,19,71); };
	f.step = () => {
		const at = units[1].get_tile();
		if (at.x != 19 || at.y != 71) { f.hide_rival(); }
		const args = {}; args.unit = units[0]; args.tile = game.tm.get_tile(19,69);
		game.event('move_unit', args); f.process_events(); f.finish_unit_move(units[0].id); f.process_events();
	};
	f.place = () => { f.place_diplomatic_unit(units[1].id,18,66); };
	f.hold = () => { f.with_write(() => { units[0].set_order('HOLD'); }); };
	f.actors = () => {
		let csv = '';
		const census = f.audit_inspect();
		for (id of census.unit_ids) {
			const unit = game.um.get_unit(id); const at = unit.get_tile();
			if (csv != '') { csv += ','; }
			csv += #to_string(unit.owner + 1) + ',' + #to_string(at.x) + ',' + #to_string(at.y);
		}
		return csv;
	};
	f.cities = () => {
		let csv = '';
		for (city of game.bm.get_bases()) {
			const at = city.get_tile();
			if (csv != '') { csv += ','; }
			csv += #to_string(city.get_owner().id + 1) + ',' + #to_string(at.x) + ',' + #to_string(at.y) + ',' + #to_string(city.get_size());
		}
		return csv;
	};
	f.guard_read = (slot) => {
		const unit = game.um.get_unit(units[slot].id); const tile = unit.get_tile();
		return #to_string(tile.x) + ',' + #to_string(tile.y) + ',' + unit.get_order() + ',' +
			#to_string(3 - #round(unit.movement * 3.0));
	};
	f.capital = () => {
		const queue = game.tm.get_tile(1,3).get_base().get_production();
		return f.guard_read(1) + ',' + queue.choice_id + ',' + #to_string(queue.minerals);
	};
	f.scout = () => { return units[1].get_tile(); };
	f.reply = (action) => {
		const before = game.diplomacy.view(0).revision;
		game.event('diplomacy_action',{peer:1,action:action,revision:before}); f.process_events();
		test.assert(game.diplomacy.view(0).revision == before + 1, 'Rejected diplomacy action ' + action);
		f.roundtrip_diplomacy();
	};
	return f;
};
