// Reconstruct the declared local terrain and starting roster. Turn decisions
// run on live units, bases, tile improvements and each owner's map knowledge.
return (input) => {
	const f = test.natural_startup_fixture(40,80,'flat-arid');
	const game = f.game;
	#include('./_natural_startup_mechanics')(f);
	f.initialize_declared_players(['GAIANS','HIVE','UNIVERSITY','MORGANITES','SPARTANS','BELIEVERS','PEACEKEEPERS'],'Citizen');
	f.configure_declared_world();
	const first = #is_defined(input.first) ? input.first : 1;
	if (first > 1) { f.set_declared_turn(first); }
	#include('../default/game/computer_land_orders').configure(game);
	const tm = game.get_tm(); const actors = []; const route = [];
	f.with_write(() => {
		if (!game.um.has_unit_definition('ScoutRover')) {
			game.um.define_unit('ScoutRover',{name:'Scout Rover',morale:'STANDARD',type:'static',movement_type:'land',movement_per_turn:2,
				render:{type:'sprite',file:'synthetic.pcx',x:0,y:0,w:1,h:1,cx:0,cy:0}});
		}
		for (city of input.cities) {
			game.bm.spawn_base(game.get_player(city[0]),tm.get_tile(city[1],city[2]),{facilities:['HEADQUARTERS']});
		}
		for (entry of input.units) {
			const tile = tm.get_tile(entry[2],entry[3]); const owner = game.get_player(entry[0]);
			const u = game.um.spawn_unit({def:entry[1],tile:tile,owner:owner,health:1.0,morale:1});
			if ((entry[0] == 0 && input.human_ready != true) || (#sizeof(entry) > 4 && entry[4] == 2)) { u.set_order('HOLD'); }
			actors :+ u.id + 0;
			if (entry[1] == 'Formers' && input.farms) {
				const patches = [];
				for (next of tile.get_surrounding_tiles()) {
					const flags = tm.get_terraforming(next.x,next.y); flags.farm = true;
					patches :+ {x:next.x + 0,y:next.y + 0,terraforming:flags};
				}
				tm.apply_terrain(patches,[]);
			}
		}
		if (#is_defined(input.relations)) {
			for (pair of input.relations) { game.set_relationship(pair[0],pair[1],game.get_relationship(pair[0],pair[1]),pair[2]); }
		}
		if (#is_defined(input.pod)) {
			const tile = tm.get_tile(input.pod[0],input.pod[1]);
			const features = #clone(tile.features); features.unity_pod = true;
			tm.apply_terrain([{x:tile.x,y:tile.y,features:features}],[]);
		}
	});
	game.on('ai_unit_action',(e) => {
		if (e.action == 'move') { route :+ [e.owner + 0,e.x + 0,e.y + 0]; }
	});
	const rounds = [];
	const codes = {road:9,mine:6,solar:7,forest:8};
	for (let turn = first + 1;turn <= input.last;turn++) {
		f.with_write(() => { game.advance_turn(turn); });
		const roster = [];
		for (id of actors) {
			const unit = game.um.get_unit(id);
			const tile = unit.get_tile(); const op = unit.get_terraforming();
			let order = unit.get_order() == 'HOLD' ? 2 : 0;
			if (op.active) { order = codes[op.action]; }
			roster :+ [unit.owner + 0,tile.x + 0,tile.y + 0,order,#round((unit.get_def().movement_per_turn - unit.movement) * 3.0),op.work_units + 0];
		}
		const row = {roster:roster};
		if (#is_defined(input.worksite)) {
			const flags = tm.get_terraforming(input.worksite[0],input.worksite[1]);
			row.improvements = [flags.road,flags.farm,flags.mine,flags.solar,flags.forest];
		}
		rounds :+ row;
	}
	return {rounds:rounds,route:route,pod:#is_defined(input.pod) ? tm.get_tile(input.pod[0],input.pod[1]).features.unity_pod : false};
};
