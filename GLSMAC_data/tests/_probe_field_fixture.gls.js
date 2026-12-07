const service = #include('../default/game/probe_operations');
return (field, secure) => {
	const f = #include('./_council_fixture')([],1,[]); const game = f.game;
	const owner = game.get_player(0); const donor = game.get_player(1);
	const base = game.tm.get_tile(2,2).get_base();
	const stage = game.tm.get_tile(1,3);
	f.with_write(() => {
		const model = {kind:'civilian',offense:0,defense:1,reactor:1};
		const data = {type:'static',name:'Probe Team',morale:'STANDARD',movement_type:'land',movement_per_turn:2,
			render:{type:'sprite',file:'synthetic.pcx',x:0,y:0,w:1,h:1,cx:0,cy:0}};
		data.combat = model; game.um.define_unit('ProbeTeam',data);
		const rules = game.get('starting_unit_rules'); const scout = rules[2];
		donor.add_production_choice('SCOUT_PATROL',{type:'unit',id:scout.id,cost:10,cost_rows:1,population_cost:0});
		base.restore_production({choice_id:'SCOUT_PATROL',minerals:5,last_processed_turn:1},'');
		const team = game.um.spawn_unit({def:'ProbeTeam',owner:owner,tile:stage,morale:1,health:1.0});
		team.movement = 1.0; f.id = team.id + 0;
		if (field) {
			data.combat = {kind:'conventional',offense:1,defense:1,reactor:1}; data.ability_flags = secure ? 4096 : 0;
			game.um.define_unit('FieldScout',data);
			const victim = game.um.spawn_unit({def:'FieldScout',owner:donor,tile:game.tm.get_tile(3,3),morale:1,health:1.0});
			f.victim = victim.id + 0;
			owner.change_energy(489,11,1);
		}
	});
	f.base = base;
	f.act = (action, outcome) => {
		const e = {caller:0,data:{action:action,unit_id:f.id + 0,base_id:field ? 0 : f.base.id + 0,turn:1}};
		if (field) { e.data.target_id = f.victim + 0; }
		e.game = game;
		const reason = service.validate(e); test.assert(!#is_defined(reason),#to_string(reason));
		f.with_write(() => { e.resolved=#is_defined(outcome) ? outcome : service.resolve(e); e.applied = service.apply(e); });
		return e;
	};
	f.undo = (e) => { f.with_write(() => { service.rollback(e); }); };
	return f;
};
