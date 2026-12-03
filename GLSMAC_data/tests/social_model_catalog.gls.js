// Candidate application coverage for rules beyond the two traced model changes.
const behavior = #include('./_behavior');
const negative = 0 - 1;
const names = [
	['', 'Doctrine: Loyalty','Ethical Calculus','Secrets of the Human Brain'],
	['', 'Industrial Economics','Planetary Networks','Centauri Empathy'],
	['', 'Advanced Military Algorithms','Cyberethics','Industrial Automation'],
	['', 'Digital Sentience','Eudaimonia','The Will to Power'],
];
const make = (opposition, modifiers) => {
	const extras = #is_defined(modifiers) ? modifiers : '';
	const f = test.natural_startup_fixture(4,4,'flat-arid');
	const profile = #include('../default/game/faction_ratings').profile(test.parse_smac_text(
		'#SYNTHETIC\nHeader\nSOCIAL,+TALENT' + extras + '\nPolitics,Police State,Police\n' + opposition + '\n#END\n','dialogs'),'SYNTHETIC');
	f.fm.add('SYNTHETIC',{name:'Synthetic',colors:f.colors,social_profile:profile,
		bases:{names:{land:['City'],water:['Port']},render:{type:'sprite_grid',file:'synthetic.pcx',
			grid_x:1,grid_y:1,cell_width:100,cell_height:75,cell_padding:1}}});
	#include('../default/game/events')(f.game);
	f.initialize_declared_players(['SYNTHETIC'],'Citizen'); f.configure_declared_world();
	const definitions = []; let id = 0;
	for (row of names) {
		for (tech of row) { if (tech != '') { definitions :+ {id:id + 0,name:tech + ''}; id++; } }
	}
	f.game.set('technology_rules',definitions);
	return f;
};
const grant = (f,id,mask) => { f.with_write(() => { f.game.technologies.set(id,[negative,negative],mask,[0,0,0,0]); }); };
const base = [0,0,0,1,0,0,0,0,0,0,0];
// Effects keyed by factor index in Economy, Efficiency, Support, Talent, Morale,
// Police, Growth, Planet, Probe, Industry, Research order. Talent is inherited.
const effects = [
	[[],[[1,(0-2)],[2,2],[5,2]],[[1,2],[2,(0-2)],[6,2]],[[4,1],[8,2],[10,(0-2)]]],
	[[],[[0,2],[5,(0-5)],[7,(0-3)]],[[1,(0-2)],[6,2],[9,1]],[[1,2],[6,(0-2)],[7,2]]],
	[[],[[2,2],[4,2],[9,(0-2)]],[[1,1],[8,(0-2)],[10,2]],[[0,1],[4,(0-2)],[9,1]]],
	[[],[[1,2],[5,(0-3)],[7,2],[10,2]],[[0,2],[4,(0-2)],[6,2],[9,2]],[[2,(0-3)],[4,2],[5,2],[8,2]]],
];
behavior.scenario('each of the sixteen social models has its own technological gate and eleven-factor preview',() => {
	const f = make('nil,nil,nil'); const p = f.game.get_player(); const initial = p.get_social_state();
	test.assert(initial.ratings == base && initial.agenda == [0,1]);
	let tech = 0;
	for (let row = 0; row < 4; row++) {
		for (let col = 0; col < 4; col++) {
			const choices = [0,0,0,0]; choices[row] = col + 0;
			test.assert(initial.available[row][col] == (col == 0));
			if (col > 0) {
				test.assert(#is_defined(p.validate_social_policy(choices,[50,0,50],1)));
				grant(f,tech,2); tech++;
			}
			const now = p.get_social_state();
			test.assert(now.available[row][col] && !#is_defined(p.validate_social_policy(choices,[50,0,50],1)));
			const expected = #clone(base); const category = effects[row]; const selected = category[col];
			for (effect of selected) { expected[effect[0]] = expected[effect[0]] + effect[1]; }
			test.assert(p.preview_social_models(choices).ratings == expected,'full factor vector for model ' + #to_string(row) + '/' + #to_string(col));
			test.assert(now.models == [0,0,0,0] && now.pending_ratings == base,'preview leaves the draft unsubmitted');
		}
	}
	const barred = make('Economics,Free Market,nil'); grant(barred,3,2);
	const owner = barred.game.get_player();
	test.assert(owner.get_social_state().opposition == [1,1] && !owner.get_social_state().available[1][1]);
	test.assert(#is_defined(owner.validate_social_policy([0,1,0,0],[50,0,50],1)));
});
behavior.scenario('all sixty-six allocations and rejected rates pass through the native owner transaction',() => {
	const f = make('nil,nil,nil'); const p = f.game.get_player(); const starting = p.get_social_state();
	for (let economy = 0; economy <= 100; economy = economy + 10) {
		for (let psych = 0; psych <= 100 - economy; psych = psych + 10) {
			const rates = [economy + 0,psych + 0,100 - economy - psych];
			test.assert(!#is_defined(p.validate_social_policy([0,0,0,0],rates,1)));
			f.with_write(() => {
				const receipt = p.apply_social_policy([0,0,0,0],rates,1);
				test.assert(p.get_social_allocation() == rates && p.get_social_state().models == starting.models);
				p.rollback_social_policy(receipt);
			});
			test.assert(p.get_social_allocation() == starting.allocation && p.get_energy_state().credits == 0);
		}
	}
	for (bad of [[50,0,40],[50,0,60],[55,0,45],[110,0,(0-10)]]) {
		test.assert(#is_defined(p.validate_social_policy([0,0,0,0],bad,1)));
	}
});
behavior.scenario('multi-category upheaval is charged once, restores its ledger on undo and activates next turn',() => {
	const f = make('nil,nil,nil'); const game = f.game; const p = game.get_player();
	for (let id = 0; id < 12; id++) { grant(f,id,2); }
	f.with_write(() => { p.initialize_energy(200); game.advance_turn(2); });
	const all = [2,3,2,1]; const rates = [20,10,70];
	const reduced = [2,0,2,0]; const full = p.preview_social_models(all);
	test.assert(full.cost == 96 && full.ratings == [0,7,(0-2),1,0,(0-3),0,4,(0-2),0,4]);
	test.assert(p.preview_social_models(reduced).cost == 48);
	let first = 0; let second = 0;
	f.with_write(() => {
		first = p.apply_social_policy(reduced,rates,2);
		test.assert(p.get_energy_state().credits == 152 && p.preview_social_models(all).cost == 48);
		second = p.apply_social_policy(all,rates,2);
	});
	const committed = p.get_social_state();
	test.assert(committed.models == [0,0,0,0] && committed.ratings == base && committed.pending_models == all);
	test.assert(committed.pending_ratings == full.ratings && committed.upheaval_cost_paid == 96 && p.get_energy_state().credits == 104);
	test.assert(p.preview_social_models(all).cost == 0 && p.preview_social_models(reduced).cost == 0);
	test.assert(f.participant_codec_invariant(),'pending multi-model policy, allocation, energy and faction survive player codec');
	let stale = false;
	try { f.with_write(() => { p.rollback_social_policy(first); }); } catch { : (err) => { stale = true; } }
	test.assert(stale && p.get_social_state().pending_models == all && p.get_energy_state().credits == 104);
	f.with_write(() => { p.rollback_social_policy(second); });
	test.assert(p.get_social_state().pending_models == reduced && p.get_energy_state().credits == 152 && p.get_social_state().upheaval_cost_paid == 48);
	f.with_write(() => { p.rollback_social_policy(first); });
	test.assert(p.get_social_state().pending_models == [0,0,0,0] && p.get_energy_state().credits == 200 && p.get_social_allocation() == [50,0,50]);
	game.event('set_social_policy',{turn:2,models:all,allocation:rates}); f.process_events();
	test.assert(p.get_social_state().pending_models == all && p.get_energy_state().credits == 104);
	f.with_write(() => { game.advance_turn(3); });
	const live = p.get_social_state();
	test.assert(live.models == all && live.pending_models == all && live.ratings == full.ratings && live.pending_ratings == full.ratings);
	test.assert(live.upheaval_cost_paid == 0 && live.allocation == rates && p.get_energy_state().credits == 104);
	test.assert(f.participant_codec_invariant(),'active multi-model policy and allocation survive player codec');
});

behavior.scenario('faction immunity, resistance and model-specific exceptions apply to the active policy',() => {
	const f = make('nil,nil,nil',',IMPUNITY,Power,PENALTY,Free Market,IMMUNITY,POLICE,ROBUST,PLANET');
	const p = f.game.get_player(); grant(f,3,2); grant(f,6,2);
	const models = [0,1,1,0];
	const ratings = [2,0,2,1,2,0,0,(0-3),0,0,0];
	test.assert(p.preview_social_models(models).ratings == ratings);
	f.game.event('set_social_policy',{turn:1,models:models,allocation:[50,0,50]}); f.process_events();
	test.assert(p.get_social_state().ratings == base && p.get_social_state().pending_ratings == ratings);
	f.with_write(() => { f.game.advance_turn(2); });
	test.assert(p.get_social_state().ratings == ratings && f.participant_codec_invariant());
});
