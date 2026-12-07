const behavior = #include('./_behavior');
behavior.scenario('Targeted production sabotage at Headquarters warns, compromises, and removes only the acknowledged Probe Team', () => {
	const fixture = #include('./_probe_operations_fixture')(false,{gaia:[19,67],hive_home:[1,3],probe_adjacent:[1,5],other:[[12,8],[37,53],[32,20],[9,13],[14,60]]},true);
	const game = fixture.game; const victim = fixture.victim;
	const before = () => {
		const state = {bases:[],units:[],players:[],diplomacy:[],research:[]};
		for (base of game.bm.get_bases()) {
			state.bases :+ [base.id + 0,base.get_owner().id + 0,base.name + '',base.get_production(),base.get_facilities(),base.get_size(),base.get_intake(),base.get_consumption()];
		}
		for (base of game.bm.get_bases()) {
			for (unit of base.get_tile().get_units()) { state.units :+ [unit.id + 0,unit.def + '',unit.owner + 0,unit.health + 0.0,unit.movement + 0.0,unit.get_order()]; }
		}
		for (player of game.get_players()) {
			state.players :+ [player.id + 0, player.get_energy_state(), game.get_research_state(player.id)];
			for (peer of game.get_players()) { if (peer.id != player.id) { state.diplomacy :+ game.get_relationship(player.id,peer.id); } }
		}
		for (let tech = 0; tech < 89; tech++) { state.research :+ game.technologies.get(tech); }
		return state;
	};
	const guards = before(); const city = victim.get_production();
	test.assert(city.choice_id == 'SCOUT_PATROL' && city.minerals == 5 && #sizeof(guards.bases) == 7 && #sizeof(guards.units) == 7);
	const show = (id) => {
		const active = fixture.operations.pending(game);
		const view = active == null ? 'map' : active.stage + '';
		const labels = []; const footer = []; const messages = [];
		let selected = null; let actor = [];
		if (active != null) {
			test.assert(fixture.shown() && fixture.popup.stage == view);
			for (r of fixture.popup.rows) { labels :+ #uppercase(r.name); }
			for (r of fixture.controls()) { if (r.name == 'Cancel' || r.name == 'OK') { footer :+ #uppercase(r.name); } }
			for (line of fixture.messages()) { messages :+ #uppercase(line); }
			if (#sizeof(labels) > 0) { selected = fixture.popup.selected + 0; }
		}
		if (game.um.has_unit(fixture.id)) { const unit = game.um.get_unit(fixture.id); actor = [unit.get_tile().x + 0,unit.get_tile().y + 0,unit.morale + 0]; }
		test.assert(before() == guards);
		#print('SABOTAGE_STATE ' + #json_text_exact([id + '',view,labels,selected,footer,messages,actor,victim.get_production().minerals + 0,victim.get_production().choice_id + '',game.get_turn() + 0,active == null ? '' : #uppercase(fixture.popup.header.text)]));
	};
	const choose = (index) => { fixture.popup.rows[index].click(); };
	fixture.send('begin'); show('mission-menu');
	choose(2); show('select-sabotage');
	fixture.acknowledge(); show('scope-menu'); choose(1); show('specific-target');
	fixture.acknowledge(); show('target-menu'); choose(1); show('select-production');
	fixture.acknowledge(); show('hq-security-warning'); choose(1); show('select-proceed');
	fixture.acknowledge(); show('team-compromised'); test.assert(game.um.has_unit(fixture.id));
	fixture.acknowledge(); show('resolved');
	test.assert(fixture.operations.pending(game) == null && !fixture.shown() && !game.um.has_unit(fixture.id));
	test.assert(game.um.get_unit(fixture.selected()).def == 'ScoutPatrol' && game.um.get_unit(fixture.selected()).owner == 0);
	// A Hive production target can still be sabotaged when Gaian researchers
	// own all its files. The Hunter-Seeker in another Hive city blocks entry.
	const second = fixture.spawn_probe([1,5]);
	const f = fixture.f;
	f.with_write(() => { game.technologies.set(43,[(0 - 1),(0 - 1)],6,[0,0,0,0]); });
	const begin = {caller:0,data:{action:'begin',turn:game.get_turn(),unit_id:second,base_id:victim.id}}; begin.game = game;
	test.assert(!#is_defined(fixture.operations.validate(begin)));
	game.event('define_base_facility',{id:'HUNTER_SEEKER_ALGORITHM',def:{name:'Hunter-Seeker Algorithm',description:'Protects bases',hint:'Probe protection',
		cost:300,cost_rows:30,render:{type:'sprite',file:'synthetic.pcx',x:0,y:0,w:1,h:1}}}); f.process_events();
	game.event('spawn_base',{owner:victim.get_owner(),tile:game.tm.get_tile(5,5),facilities:['HUNTER_SEEKER_ALGORITHM']}); f.process_events();
	test.assert(victim.get_owner().has_project('HUNTER_SEEKER_ALGORITHM') && #is_defined(fixture.operations.validate(begin)));
});
