const behavior = #include('./_behavior');
behavior.scenario('Local world archives restore per-city queues, governor settings and named faction templates', () => {
	const f = test.natural_startup_fixture(16,16,'flat-arid');
	const reader = f.game.has_save('TRCQZ');
	const queue = #include('../default/game/event/set_base_production_queue');
	const templates = #include('../default/game/event/save_queue_template');
	const display = #include('./_ui_mocks').display();
	const names = ['Gaia\'s Landing','Test Grove'];
	const twin = ['SCOUT_PATROL','COLONY_POD'];
	const city = (name) => {
		for (base of f.game.get_bm().get_bases()) { if (base.name == name) { return base; } }
		throw Error('Missing saved city ' + name);
	};
	const apply = (command,base,data) => {
		data.base = base; data.turn_id = f.game.get_turn();
		const e = {caller:base.get_owner().id + 0}; e.game = f.game; e.data = data;
		const error = command.validate(e); test.assert(!#is_defined(error),#is_defined(error) ? error : 'City command accepted');
		f.with_write(() => { command.apply(e); });
	};
	const replace = (base,orders,project) => {
		const data = {previous:base.get_production_queue(),queue:orders};
		if (#is_defined(project)) { data.active = project; }
		apply(queue,base,data);
	};
	const button = (label) => {
		for (node of display.nodes) { if (!node.removed && node.kind == 'button' && node.text == label) { node.emit('click',{}); return; } }
		throw Error('Missing queue template action ' + label);
	};
	const dialog = (base, save, name) => {
		#include('../default/ui/parts/game/popup/base_screen/queue_templates')(display.ui,base.get_owner(),save,() => { return true; },() => {},(slot, previous, label) => {
			if (save) { apply(templates,base,{slot:slot,previous:previous,name:label,production:base.get_production()}); }
			else { replace(base,previous.waiting,previous.active); }
		});
		const rows = []; for (node of display.nodes) { if (!node.removed && node.kind == 'button' && node.text != 'Cancel') { rows :+ #uppercase(node.text); } }
		if (#is_defined(name)) { button(name); }
		return rows;
	};
	const save_template = (base, slot_label, name) => {
		dialog(base,true,slot_label);
		for (node of display.nodes) { if (!node.removed && node.kind == 'input') { node.value = name; } }
		button('OK'); button('Yes'); button('OK');
	};
	const sample = (id,base) => {
		const governor = base.get_governor(); const active = governor.flags >= 128; const orders = base.get_production_queue();
		#print('SAVED_CITY ' + #json_text_exact([id + '',base.name + '',base.get_production().choice_id + '',orders,active,f.game.get_year() + 0]));
	};
	const slots = (id,base) => {
		const rows = dialog(base,false); #print('SAVED_SLOTS ' + #json_text_exact([id + '',rows])); button('Cancel');
	};
	const load = (name) => {
		const file = f.game.inspect_save(name); test.assert(file.year == 2101 && file.turn == 1 && file.difficulty == 'Citizen');
		f.load_playable_world(file.filename); test.assert(f.game.get_year() == 2101 && #sizeof(f.game.get_players()) == 7);
	};
	const write = (name) => {
		test.assert(f.game.save_game(name) == name + '.SAV'); test.assert(f.game.has_save(name));
	};
	if (!reader) {
		const setup = {}; setup.game = f.game; setup.colors = f.colors;
		setup.fm = {add:(id,definition) => {
			if (id == 'GAIANS') { definition.bases.names = {land:['Gaia\'s Landing'],water:['Gaia\'s Landing']}; }
			f.fm.add(id,definition);
		}};
		#include('./_natural_startup_mechanics')(setup);
		f.initialize_single_player('GAIANS','Citizen'); f.start_world();
		const source = city(names[0]);
		test.assert(source.get_production().choice_id == 'FORMERS' && source.get_production_queue() == [] && source.get_governor().flags >= 128);
		write('TRCQT');
		replace(source,twin);
		save_template(source,'Template 1','Twin Queue');
		sample('source-template-saved',source);
		replace(source,[]); sample('source-cleared',source);
		write('TRCQZ');
		replace(source,twin);
		let site = null;
		for (tile of source.get_tile().get_surrounding_tiles()) { if (tile.is_land && tile.get_base() == null) { site = tile; break; } }
		test.assert(site != null);
		f.game.event('spawn_base',{name:names[1] + '',owner:f.game.get_player(),tile:site,facilities:[],production_choice:'SCOUT_PATROL'}); f.process_events();
		const grove = city(names[1]); sample('recipient-empty',grove);
		replace(grove,['FORMERS']); sample('recipient-sentinel',grove);
		dialog(grove,false); button('Cancel'); sample('recipient-load-dismissed',grove);
		dialog(grove,false,'Twin Queue'); sample('recipient-reopened',grove);
		replace(grove,['COLONY_POD']); sample('recipient-first-removed',grove); sample('source-unchanged',source);
		save_template(grove,'Template 2','Grove Queue');
		const governor = grove.get_governor();
		f.with_write(() => { grove.set_governor(0,f.game.get_turn(),governor.flags,0); });
		write('PAIR');
	}
	load('TRCQT'); const initial = city(names[0]); sample('pre-save-city',initial); slots('pre-save-template-slots',initial);
	test.assert(initial.get_production_queue() == [] && initial.get_governor().flags == 192 && f.game.get_player().get_queue_template(0).name == '');
	load('TRCQZ'); const later = city(names[0]); sample('post-save-city',later); slots('post-save-template-slots',later);
	test.assert(later.get_production_queue() == [] && later.get_governor().flags == 64 && f.game.get_player().get_queue_template(0).waiting == twin);
	dialog(later,false,'Twin Queue'); sample('post-save-template-applied',later);
	test.assert(later.get_production_queue() == twin);
	load('PAIR'); const gaia = city(names[0]); const grove = city(names[1]); sample('recipient-edit-persisted',grove);
	const owner = f.game.get_player();
	test.assert(gaia.get_production_queue() == twin && grove.get_production_queue() == ['COLONY_POD']);
	test.assert(gaia.get_governor().options != 0 && grove.get_governor().options == 0);
	test.assert(owner.get_queue_template(0) == {name:'Twin Queue',active:'FORMERS',waiting:['SCOUT_PATROL','COLONY_POD']});
	test.assert(owner.get_queue_template(1) == {name:'Grove Queue',active:'FORMERS',waiting:['COLONY_POD']});
	for (player of f.game.get_players()) { if (player.id != owner.id) { test.assert(player.get_queue_template(0).name == ''); } }
	#print('QUEUE_ARCHIVES ' + (reader ? 'reader' : 'writer'));
});
