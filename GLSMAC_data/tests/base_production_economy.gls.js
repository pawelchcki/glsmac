const behavior = #include('./_behavior');
const hurry = #include('../default/game/event/workshop_hurry');
const orders = #include('../default/game/event/set_base_production_queue');
const save = #include('../default/game/event/save_queue_template');
const setup = () => {
	const f = test.founding_fixture();
	f.enable_economy(); f.set_turn(1); f.add_worker(0);
	f.game.get_settings().global.map.preset_level = 0;
	f.with_write(() => {
		f.owner.add_production_choice('FORMERS',{type:'unit',id:'Scout',cost:16,cost_rows:2,population_cost:0});
		for (entry of [['VOICE_OF_PLANET',60],['ASCENT_TO_TRANSCENDENCE',200],['COMMAND_NEXUS',20],['TANKS',4]]) {
			const id = entry[0] + ''; const rows = entry[1] + 0;
			f.game.bm.define_facility(id,{name:id,description:id,cost:8 * rows,cost_rows:rows,
				render:{type:'sprite',file:'synthetic.pcx',x:0,y:0,w:1,h:1}});
			f.owner.add_production_choice(id,{type:'facility',id:id});
		}
	});
	return f;
};
const prepare = (f,id,stock,credits) => {
	f.with_write(() => {
		f.base.select_production(id); const state = f.base.get_production(); state.minerals = stock;
		f.base.restore_production(state,'');
		f.owner.change_energy(credits - f.owner.get_energy_state().credits, f.owner.get_energy_state().credits, f.game.get_turn());
	});
};
const event = (f,data) => {
	const e = {caller:f.owner.id + 0}; e.game = f.game; e.data = data; e.data.base = f.base; e.data.turn_id = f.game.get_turn(); return e;
};
const sample = (id,f) => {
	const quote = f.base.workshop_hurry_quote(); const cost = quote != null ? quote.cost : 0;
	#print('PRODUCTION_SAMPLE ' + id + ' ' + #to_string(f.base.get_production().minerals) + ' ' +
		#to_string(f.owner.get_energy_state().credits) + ' ' + #to_string(cost));
};
behavior.scenario('City full and partial purchases revalidate quotes and preserve active production', () => {
	for (credits of [11,111]) {
		const f = setup(); prepare(f,'FORMERS',9,credits);
		const quote = f.base.workshop_hurry_quote(); test.assert(quote.cost == 32 && quote.minerals == 7);
		sample(credits == 11 ? 'quote-partial-unit' : 'quote-full-unit',f);
		const e = event(f,{expected:quote});
		if (credits == 11) { test.assert(hurry.validate(e) == 'Insufficient energy credits'); e.data.payment = 10; }
		test.assert(!#is_defined(hurry.validate(e)));
		f.with_write(() => { e.applied = hurry.apply(e); });
		const partial = credits == 11;
		sample(partial ? 'partial-unit' : 'full-unit',f);
		test.assert(f.base.get_production().choice_id == 'FORMERS' && f.base.get_production().minerals == (partial ? 11 : 16));
		test.assert(f.owner.get_energy_state().credits == (partial ? 1 : 79));
		test.assert(#is_defined(hurry.validate(e)));
		f.with_write(() => { hurry.rollback(e); }); test.assert(f.base.workshop_hurry_quote() == quote);
		if (!partial) {
			for (boundary of [['FORMERS',0,178],['FORMERS',1,82],['TANKS',0,128],['TANKS',8,48],['VOICE_OF_PLANET',32,3584]]) {
				prepare(f,boundary[0],boundary[1],credits); test.assert(f.base.workshop_hurry_quote().cost == boundary[2]);
			}
		}
	}
});
behavior.scenario('Voice completion redirects another city and unlocks Ascent, including the capped partial payment', () => {
	const f = setup(); f.add_snapshot_base(2,0);
	let rival = null; for (b of f.game.bm.get_bases()) { if (b.id != f.base.id) { rival = b; } }
	let offered = false; for (choice of f.base.get_production_choices(false)) { if (choice.id == 'ASCENT_TO_TRANSCENDENCE') { offered = true; } }
	test.assert(!offered);
	prepare(f,'VOICE_OF_PLANET',9,20000);
	f.with_write(() => {
		rival.select_production('VOICE_OF_PLANET');
		rival.set_production_queue(f.owner.id,1,[],['TANKS']);
	});
	sample('voice-quote',f); const e = event(f,{expected:f.base.workshop_hurry_quote()});
	f.with_write(() => { e.applied = hurry.apply(e); });
	sample('voice-paid',f);
	f.set_turn(2);
	let completed = null;
	f.with_write(() => { completed = f.base.process_production(2,1); });
	test.assert(f.owner.has_project('VOICE_OF_PLANET') && rival.get_production().choice_id == 'TANKS' && rival.get_production_queue() == []);
	f.with_write(() => { f.base.restore_production(completed.previous,completed.added_facility); });
	test.assert(!f.owner.has_project('VOICE_OF_PLANET') && rival.get_production().choice_id == 'VOICE_OF_PLANET' && rival.get_production_queue() == ['TANKS']);
	f.with_write(() => { f.base.process_production(2,1); });
	prepare(f,'ASCENT_TO_TRANSCENDENCE',1,12466);
	sample('ascent-quote',f);
	const request = event(f,{expected:f.base.workshop_hurry_quote(),payment:13000});
	f.with_write(() => { request.applied = hurry.apply(request); });
	sample('ascent-remaining-quote',f);
	test.assert(f.base.get_production().minerals == 390 && f.owner.get_energy_state().credits == 0);
	request.data.expected = f.base.workshop_hurry_quote(); test.assert(hurry.validate(request) == 'Only one payment per base per turn');
});
behavior.scenario('Queue template belongs to its player and carries the current item and eight bounded waiting slots', () => {
	const f = setup(); prepare(f,'FORMERS',9,11);
	const e = event(f,{queue:['TANKS','FORMERS'],previous:[]});
	f.with_write(() => { e.applied = orders.apply(e); });
	test.assert(f.base.get_governor().flags == 64 && f.base.get_production().choice_id == 'FORMERS');
	const s = event(f,{name:'Twin Queue',slot:0,previous:f.owner.get_queue_template(0),production:f.base.get_production()});
	f.with_write(() => { s.applied = save.apply(s); });
	test.assert(f.owner.get_queue_template(0) == {name:'Twin Queue', active:'FORMERS', waiting:['TANKS','FORMERS']});
	test.assert(f.owner.get_queue_template(1).name == '' && f.energy_codec_probe().roundtrip);
	f.with_write(() => { save.rollback(s); orders.rollback(e); });
	test.assert(f.owner.get_queue_template(0).name == '' && f.base.get_production_queue() == [] && f.base.get_governor().flags == 192);
});
behavior.scenario('Ascent completes on an ordinary turn and the victory report reads the owning faction score', () => {
	const f = setup();
	f.game.get_settings().global.map.native_lifeforms = 0.25;
	f.apply_faction_starting_technologies(['Ecology','Physic']);
	const defs = #include('./_technology_rules_fixture').parse();
	f.with_write(() => { f.game.technologies.replace(#include('../default/game/technology_rules').plan(defs,f.game.get_players())); });
	prepare(f,'VOICE_OF_PLANET',480,0); f.set_turn(2);
	f.with_write(() => { f.base.process_production(2,1); });
	prepare(f,'ASCENT_TO_TRANSCENDENCE',1600,0); f.set_turn(3);
	const production = #include('../default/game/event/process_base_production');
	const build = event(f,{minerals:1}); build.caller = 0;
	f.with_write(() => { build.applied = production.apply(build); });
	const state = #include('../default/game/transcendence');
	test.assert(build.applied.notice.city_item == 'ASCENT_TO_TRANSCENDENCE' && build.applied.notice.project);
	test.assert(state.winner(f.game).id == f.owner.id);
	const score = state.score(f.game,f.owner);
	test.assert(score.population == 1 && score.projects == 50 && score.objectives == 1994 && score.total == 1536);
	#print('ASCENT_SCORE ' + #to_string(score.total));
	const e = {caller:0,data:{turn_id:4}}; e.game = f.game;
	test.assert(#include('../default/game/event/advance_turn').validate(e) == 'Ascent to Transcendence completed');
	f.with_write(() => { production.rollback(build); }); test.assert(state.winner(f.game) == null);
});
behavior.scenario('Morgan and Sparta spend before ordinary collection, with an exact inverse on both ledgers', () => {
	const f = test.natural_startup_fixture(16,16,'flat-arid'); const game = f.game;
	const sources = #include('./_startup_faction_sources_fixture')({});
	for (entry of [['morgan.txt','TECH,Indust,ENERGY,100'],['spartans.txt','TECH,Mobile,SOCIAL,-INDUSTRY']]) {
		const lines = #split(sources.sources[entry[0]],'\n'); lines[2] = entry[1] + '';
		let text = ''; for (line of lines) { text += line + '\n'; } sources.sources[entry[0]] = text;
	}
	sources.reload();
	const imported = #include('./_technology_rules_fixture'); const rows = imported.rows(); rows[10][1] = 'Indust'; rows[11][1] = 'Mobile';
	const tech = #include('../default/game/technology_rules');
	const definitions = tech.parse(test.parse_smac_text(imported.source(rows),'rules')); game.set('technology_rules',definitions);
	const document = test.parse_smac_text(#include('./_startup_unit_rules_fixture').source,'rules');
	const rules = {chassis:document.rows('CHASSIS'),weapon:document.rows('WEAPONS'),armor:document.rows('DEFENSES'),reactor:document.rows('REACTORS')};
	rules.chassis :+ ['Speeder','M1','Rover','M1','Rover','M1','Rover','M1','2','0','0','0','2','1','Mobile'];
	rules.armor :+ ['Synthmetal Armor','Synthmetal','2','0','2','Indust'];
	game.set('workshop_rules',rules);
	// Queue the same technology/catalog initialization before the shipped world
	// generator. The military designs become available before the rival retools.
	game.on('create_world',(world) => { game.event('initialize_technologies',{rows:tech.plan(definitions,game.get_players())}); });
	#include('./_natural_startup_mechanics')(f,sources);
	#include('../default/game/computer_production').configure(game);
	f.initialize_single_player('GAIANS','Citizen'); f.start_world();
	const opening = #include('../default/game/opening_garrison');
	for (base of game.bm.get_bases()) {
		const player = base.get_owner(); const faction = player.get_faction().id;
		if (faction == 'MORGANITES' || faction == 'SPARTANS') {
			const garrison = opening(player);
			test.assert(garrison != null && base.get_production().choice_id == 'SCOUT_PATROL','Starting technology should provide the design while the capital builds a Scout for ' + faction);
			let name = '';
			for (choice of player.get_production_choices()) { if (choice.id == garrison.id) { name = choice.name + ''; } }
			test.assert(name == (faction == 'MORGANITES' ? 'Synthmetal Garrison' : 'Scout Rover'));
		}
	}
	f.with_write(() => { game.advance_turn(2); }); f.process_events();
	const income = #include('../default/game/energy_income');
	const collect = #include('../default/game/event/credit_energy_income');
	for (base of game.bm.get_bases()) {
		const player = base.get_owner(); const faction = player.get_faction().id;
		if (faction == 'MORGANITES' || faction == 'SPARTANS') {
			f.with_write(() => {
				const stock = base.get_production(); stock.minerals = 6; base.restore_production(stock,'');
				const old = player.get_energy_state().credits; player.change_energy((faction == 'MORGANITES' ? 111 : 11) - old,old,2);
			});
		}
	}
	f.with_write(() => { for (player of game.get_players()) { if (!game.is_turn_complete(player.id)) { game.complete_turn(player.id); } } });
	let matched = 0;
	for (base of game.bm.get_bases()) {
		const player = base.get_owner(); const faction = player.get_faction().id;
		if (faction == 'MORGANITES' || faction == 'SPARTANS') {
			const old = player.get_energy_state().credits; const earned = income.income(game,player.id);
			const e = {caller:0,data:{player_id:player.id,turn_id:2,income:earned,expected_balance:old}}; e.game = game;
			f.with_write(() => { e.applied = collect.apply(e); });
			const morgan = faction == 'MORGANITES';
			const after = player.get_energy_state().credits;
			test.assert(after == (morgan ? 104 : 10) + earned && base.get_production().minerals == (morgan ? 8 : 6));
			#print('AI_HURRY_SAMPLE ' + faction + ' ' + #to_string(old) + ' ' + #to_string(after - earned) + ' ' + #to_string(base.get_production().minerals));
			f.with_write(() => { collect.rollback(e); }); test.assert(player.get_energy_state().credits == old && base.get_production().minerals == 6);
			const policy = #include('../default/game/computer_hurry'); const project = opening(player);
			const state = base.get_production();
			// Probe the spending rule independently with the military project active.
			state.choice_id = project.id;
			for (variation of [[4,5,morgan ? 4 : 1,morgan ? 1 : 0],[99,project.cost - 1,morgan ? 4 : 1,morgan ? 1 : 0],[0,5,0,0],[99,project.cost,0,0]]) {
				f.with_write(() => {
					const prior = player.get_energy_state().credits; player.change_energy(variation[0] - prior,prior,2);
					const stock = #clone(state); stock.minerals = variation[1] + 0; base.restore_production(stock,'');
				});
				const plan = policy(game,player);
				if (variation[2] == 0) { test.assert(plan == null); }
				else { test.assert(plan.debit == variation[2] && plan.after.minerals == variation[1] + variation[3]); }
			}
			matched++;
		}
	}
	test.assert(matched == 2);
});
behavior.scenario('Compact Operations Director amount editor cancels drafts and replaces the selected default', () => {
	const fixture = #include('./_unit_workshop_fixture')(); const screen = fixture.screen;
	fixture.view.ui.get_width = () => { return 800; };
	screen.base.workshop_hurry_quote = () => { return {project:'FORMERS',cost:32,minerals:7,credits:11,paid:false}; };
	const requests = []; fixture.game.event = (name,d) => { requests :+ (d.payment + 0); };
	const latest = () => { const rows = fixture.view.live('window'); return rows[#sizeof(rows) - 1]; };
	const key = (code) => { latest().emit('keydown',{code:code,modifiers:{}}); };
	const open = () => { screen.show_hurry(); key('DOWN'); key('ENTER'); return fixture.view.find('input','value','11'); };
	const first = open(); test.assert(first != null && latest().width == 440);
	first.value = '111'; first.emit('change',{}); test.assert(first.value == '1');
	first.value = '10'; fixture.view.find('button','text','Cancel').emit('click',{});
	test.assert(requests == [] && screen.queue_editor == null);
	const second = open(); second.value = '10'; second.emit('input',{});
	test.assert(requests == [10] && screen.queue_editor == null);
});
behavior.scenario('Mounted compact queue keeps live edits open across a city refresh and restores canceled rows', () => {
	const f = #include('./_base_operations_fixture')(); const screen = f.management; const bar = screen.sections.bottom_bar;
	f.view.ui.get_width = () => { return 800; };
	f.view.ui.get_height = () => { return 600; };
	const queue = #include('../default/ui/parts/game/popup/base_screen/bottom_bar/queue');
	const args = {}; args.body = bar.frame; args.game = f.events; args.ui = f.view.ui;
	args.utils = {show_queue:screen.show_queue,show_hurry:screen.show_hurry,show_production_selection:screen.show_production_selection};
	queue.init(args); bar.parts.queue = queue;
	f.popup.set('base_screen',{base:f.base}); f.popup.show('base_screen');
	f.native.with_write(() => { const state = f.base.get_production(); state.minerals = 9; f.base.restore_production(state,''); });
	const project = f.base.get_production();
	const sample_queue = (id) => {
		let slot = 0; for (let k = 0; k < #sizeof(queue.rows); k++) { if (queue.rows[k].active) { slot = k + 1; } }
		let focused = 0; let position = 0;
		for (card of f.view.live('button')) {
			if (card.width == 132 && card.height == 105) { position++; if (card.active) { focused = position; } }
		}
		const orders = f.base.get_production_queue(); const gov = f.base.get_governor();
		#print('CITY_QUEUE ' + id + ' ' + #to_string(#sizeof(orders)) + ' ' + #to_string(gov.flags / 128) + ' ' +
			#to_string(f.base.get_production().minerals) + ' ' + #to_string(slot) + ' ' + #to_string(focused));
	};
	let actions = 0;
	f.events.event = (name,data) => {
		test.assert(name == 'set_base_production_queue' || name == 'save_queue_template');
		f.game.event(name,data); f.native.process_events(); actions++;
		screen.set({base:f.base});
	};
	const picker = () => { const windows = f.view.live('window'); return windows[#sizeof(windows) - 1]; };
	const key = (code) => { picker().emit('keydown',{code:code,modifiers:{}}); };
	const click = (label) => {
		let found = null; for (button of f.view.live('button')) { if (button.text == label) { found = button; } }
		test.assert(found != null); found.emit('click',{});
	};
	sample_queue('city-stock'); queue.queue.emit('click',{}); sample_queue('queue-open'); const frame = picker();
	test.assert(frame.width == 680 && frame.height == 354 && #sizeof(queue.rows) == 8 && queue.rows[0].active);
	let cards = 0; for (b of f.view.live('button')) { if (b.height == 105 && b.width == 132) { cards++; } }
	test.assert(cards == 15);
	key('LEFT'); sample_queue('scout-focused'); click('INSERT'); sample_queue('draft-insert');
	test.assert(f.base.get_production_queue() == ['SCOUT_PATROL'] && screen.queue_editor != null && picker() == frame && queue.rows[1].active);
	key('ESCAPE'); sample_queue('cancel-insert'); test.assert(f.base.get_production_queue() == [] && f.base.get_governor().flags == 64 && screen.queue_editor == null);
	queue.queue.emit('click',{}); sample_queue('reopen-empty'); key('LEFT'); sample_queue('scout-refocused'); click('INSERT'); sample_queue('insert-for-ok'); key('ENTER'); sample_queue('confirm-insert');
	test.assert(f.base.get_production_queue() == ['SCOUT_PATROL'] && screen.queue_editor == null);
	queue.rows[0].emit('click',{}); sample_queue('reopen-occupied'); click('DELETE'); sample_queue('draft-delete'); test.assert(f.base.get_production_queue() == []);
	key('ESCAPE'); sample_queue('cancel-delete'); test.assert(f.base.get_production_queue() == ['SCOUT_PATROL']);
	queue.rows[0].emit('click',{}); sample_queue('reopen-restored'); click('DELETE'); sample_queue('delete-for-ok'); key('ENTER'); sample_queue('confirm-delete');
	test.assert(f.base.get_production_queue() == [] && f.base.get_production().minerals == project.minerals && f.base.get_production().choice_id == project.choice_id);
	test.assert(actions == 6);
	queue.rows[0].emit('click',{button:'right'});
	let can_delete = false; for (button of f.view.live('button')) { if (button.text == 'DELETE') { can_delete = true; } } test.assert(!can_delete);
	click('SAVE CURRENT LIST TO TEMPLATE.'); click('Template 1');
	const input = f.view.find('input','value','Template 1'); input.value = 'Twin Queue'; click('OK');
	test.assert(f.view.find('button','text','No').active); click('Yes'); click('OK');
	test.assert(screen.queue_editor == null && f.base.get_owner().get_queue_template(0).name == 'Twin Queue');
	queue.queue.emit('click',{}); key('LEFT'); click('INSERT'); key('ENTER');
	queue.rows[0].emit('click',{button:'right'}); click('LOAD TEMPLATE INTO LIST.'); click('Twin Queue');
	test.assert(screen.queue_editor == null && f.base.get_production_queue() == []);
	f.view.root.remove();
});
behavior.scenario('Classic Governor retools Formers at 12 and 13 minerals once through Scout and Colony Pod', () => {
	const f = #include('./_base_operations_fixture')(); const gov = #include('../default/game/base_governor');
	const handler = #include('../default/game/event/set_base_governor');
	const notices = []; let model = null; let shown = '';
	const controls = {modules:{}};
	controls.modules.menu = f.p.modules.menu;
	controls.modules.popup = {set:(name,value) => { model = value; },show:(name) => { shown = name; },clear:() => { shown = ''; }};
	controls.game = f.events; controls.process_message = (line) => { notices :+ (line + ''); };
	#include('../default/ui/parts/game/city_production_report')(controls);
	for (enabled of [true,false]) {
		f.events.emit('city_production_built',{base_name:f.base.name,player_id:f.game.get_player().id,governor:enabled,
			city_item:'SCOUT_PATROL',name:'Scout Patrol',project:false,facility:'',waiting:0});
	}
	test.assert(notices == ['Governor of ' + f.base.name + ' builds Scout Patrol.',f.base.name + ' builds Scout Patrol.']);
	f.events.emit('city_production_built',{base_name:f.base.name,base_id:f.base.id,player_id:f.game.get_player().id,governor:false,
		city_item:'RECYCLING_TANKS',name:'Recycling Tanks',project:false,facility:'RECYCLING_TANKS',waiting:1});
	test.assert(shown == 'commlink' && model.message == f.base.name + ' builds Recycling Tanks. 1 item left in production queue.');
	test.assert(model.rows == ['Zoom to Base Control','Proceed'] && model.buttons[1].label == 'Don\'t Show As Popup');
	model.buttons[0].run(0); test.assert(model.id == 'facility_article' && model.message == 'Recycling Tanks');
	model.buttons[0].run(0); test.assert(model.id == 'facility_archives'); model.buttons[0].run(0);
	test.assert(shown == 'base_screen' && model.base == f.base);
	f.game.get_settings().global.rules.set_classic_governors(true);
	const apply = (action,value) => {
		const e = {caller:f.base.get_owner().id,data:{turn:f.game.get_turn(),action:action,value:value,bases:[gov.snapshot(f.base)]}};
		e.game = f.game; f.native.with_write(() => { e.applied = handler.apply(e); });
	};
	for (stock of [12,13]) {
		f.native.with_write(() => {
			f.base.set_governor(f.base.get_owner().id,f.game.get_turn(),192,262137);
			f.base.restore_production({choice_id:'FORMERS',minerals:stock,last_processed_turn:1},'');
		});
		apply('settings',229369); apply('objective',1);
		test.assert(f.base.get_production().choice_id == 'SCOUT_PATROL' && f.base.get_production().minerals == 11);
		apply('settings',262137);
		test.assert(f.base.get_production().choice_id == 'COLONY_POD' && f.base.get_production().minerals == 11);
	}
	f.view.root.remove();
});
behavior.scenario('Scout completion promotes waiting Tanks or skips a revoked prerequisite without deleting the queued preview', () => {
	for (retain of [true,false]) {
		const f = setup();
		f.game.get_settings().global.map.preset_level = 2;
		const defs = #include('./_technology_rules_fixture').parse();
		const tech = #include('../default/game/technology_rules');
		f.apply_faction_starting_technologies(['Physic']);
		f.with_write(() => {
			f.game.technologies.replace(tech.plan(defs,f.game.get_players()));
			f.game.bm.define_facility('WAITING_TANKS',{name:'Recycling Tanks',description:'Recycling Tanks',cost:40,cost_rows:4,prerequisite:1,
				render:{type:'sprite',file:'synthetic.pcx',x:0,y:0,w:1,h:1}});
			f.owner.add_production_choice('WAITING_TANKS',{type:'facility',id:'WAITING_TANKS'});
			f.owner.add_production_choice('SCOUT_PATROL',{type:'unit',id:'Scout',cost:10,cost_rows:1,population_cost:0});
		});
		prepare(f,'SCOUT_PATROL',11,0);
		const edit = event(f,{previous:[], queue:['WAITING_TANKS','FORMERS']});
		f.with_write(() => { edit.applied = orders.apply(edit); });
		if (!retain) {
			f.apply_faction_starting_technologies([]);
			f.with_write(() => { f.game.technologies.replace(tech.plan(defs,f.game.get_players())); });
		}
		test.assert(f.base.get_production_queue() == ['WAITING_TANKS','FORMERS']);
		let available = false; for (choice of f.base.get_production_choices(false)) { if (choice.id == 'WAITING_TANKS') { available = true; } }
		test.assert(available == retain);
		f.set_turn(2);
		f.with_write(() => { f.base.process_production(2,1); });
		test.assert(f.base.get_production().choice_id == (retain ? 'WAITING_TANKS' : 'FORMERS') && f.base.get_production().minerals == 2);
		test.assert(f.base.get_production_queue() == (retain ? ['FORMERS'] : []));
		if (retain) {
			f.with_write(() => { const state = f.base.get_production(); state.minerals = 41; f.base.restore_production(state,''); });
			f.set_turn(3);
			f.with_write(() => { f.base.process_production(3,1); });
			test.assert(f.base.has_facility('WAITING_TANKS') && f.base.get_production().choice_id == 'FORMERS');
			test.assert(f.base.get_production_queue() == [] && f.base.get_production().minerals == 2);
		}
	}
});
