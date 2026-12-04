const behavior = #include('./_behavior');
const fixture = #include('./_base_operations_fixture');
const find_control = (f, name) => {
	let found = null;
	for (node of f.view.nodes) { if (node.kind == 'button' && !node.removed && node.text == name) { found = node; } }
	test.assert(found != null, 'Expected mounted control: ' + name); return found;
};
behavior.scenario('Base Locator size sort, cancel, camera recenter and city navigation', () => {
	const f = fixture(false, true); let centered = null;
	f.events.center_tile = (tile) => { centered = tile; };
	const open = #include('../default/ui/parts/game/base_locator');
	test.assert(open(f.p)); const locator = f.popup.popup_defs.base_locator;
	test.assert(locator.selected == f.base.id && locator.sort == 'name');
	find_control(f, 'Sort: Size').emit('click', {}); test.assert(locator.sort == 'size');
	find_control(f, 'Sort: Dist').emit('click', {}); test.assert(locator.sort == 'dist');
	find_control(f, 'Cancel').emit('click', {}); test.assert(!f.popup.is_shown() && centered == null);
	open(f.p); find_control(f,'OK').emit('click',{}); test.assert(centered == f.base.get_tile() && !f.popup.is_shown());
	f.popup.show('advanced_preferences'); const pref = f.popup.popup_def;
	test.assert(!pref.toggle.active); pref.toggle.emit('click',{}); pref.commit();
	f.popup.show('advanced_preferences'); test.assert(pref.toggle.active); f.escape();
	open(f.p); find_control(f,'Zoom').emit('click',{}); f.flush();
	test.assert(f.popup.popup.id == 'base_screen' && f.management.base == f.base);
	f.view.root.remove();
});
behavior.scenario('Headquarters report controls project the live treasury, projects and military roster', () => {
	const f = fixture(false, true); const before = f.snapshot();
	const sample_footer = (width, height) => {
		f.view.ui.get_width = () => { return width; }; f.view.ui.get_height = () => { return height; };
		f.p.modules.headquarters.open(1); const labels = ['Lab','E','Base','SP','Orb','Mil','Pts'];
		let panel = null; for (node of f.view.nodes) { if (!node.removed && node.kind == 'panel' && node.bottom == 20 && node.height == 34) { panel = node; } }
		for (label of labels) {
			const control = find_control(f, label); const x = panel.left + control.left; const y = height - panel.bottom - panel.height + control.top;
			#print('HQ_FOOTER ' + #to_string(width) + ' ' + label + ' ' + #to_string(x) + ' ' + #to_string(y) + ' ' +
				#to_string(x + control.width) + ' ' + #to_string(y + control.height) + ' ' + (control.active ? '1' : '0'));
		}
	};
	sample_footer(1024, 768); sample_footer(800, 600); test.assert(f.popup.popup.id == 'headquarters' && f.popup.popup_def.kind == 1);
	find_control(f,'SP').emit('click',{}); test.assert(f.popup.popup_def.kind == 3);
	find_control(f,'Orb').emit('click',{}); find_control(f,'Orbital Attack View').emit('click',{}); test.assert(f.popup.popup_def.attack);
	find_control(f,'Mil').emit('click',{}); find_control(f,'Non-Combat Units').emit('click',{}); test.assert(f.popup.popup_def.filter == 'Non-Combat Units');
	find_control(f,'Base').emit('click',{}); test.assert(f.popup.popup.id == 'base_operations');
	test.assert(f.snapshot() == before); f.view.root.remove();
});
behavior.scenario('Edit Base Facilities installs Tanks, recycling restores yields and credits exactly twenty once', () => {
	const f = fixture(); const editor = #include('../default/game/event/manage_facility'); const base = f.base;
	const owner = base.get_owner(); const reserve = owner.get_energy_state().credits;
	const intake = base.get_intake(); const project = base.get_production();
	const make = (action, id, installed) => {
		const event = {caller: owner.id + 0}; event.game = f.game;
		event.data = {base_id: base.id + 0, id: id, action: action, present: installed,
			turn: f.game.get_turn(), sale_turn:base.last_facility_sale + 0, refund:20, balance:reserve};
		return event;
	};
	const apply = (e) => {
		test.assert(!#is_defined(editor.validate(e))); f.native.with_write(() => { e.applied = editor.apply(e); });
	};
	const added = make('edit','RECYCLING_TANKS',false); apply(added);
	const improved = base.get_intake();
	test.assert(improved.NUTRIENTS == intake.NUTRIENTS + 1 && improved.MINERALS == intake.MINERALS + 1 && improved.ENERGY == intake.ENERGY + 1);
	const section = {}; section.base = base;
	const menu = #include('../default/ui/parts/game/popup/base_screen/facility_actions')(f.p, section);
	menu.sell('RECYCLING_TANKS');
	test.assert(find_control(f,'Never Mind').active && find_control(f,'Consult Datalinks') != null);
	find_control(f,'Scrap and Recycle').emit('click',{}); find_control(f,'OK').emit('click',{});
	find_control(f,'OK').emit('click',{}); test.assert(base.has_facility('RECYCLING_TANKS') && #sizeof(f.requests) == 0);
	menu.sell('RECYCLING_TANKS'); find_control(f,'Scrap and Recycle Recycling Tanks at ALL bases').emit('click',{});
	find_control(f,'OK').emit('click',{}); find_control(f,'Scrap and Recycle').emit('click',{}); find_control(f,'OK').emit('click',{});
	const batch = #include('../default/game/event/sell_facilities');
	const bulk = {caller:owner.id + 0}; bulk.game = f.game; bulk.data = f.requests[0].data;
	test.assert(f.requests[0].name == 'sell_facilities', 'Unexpected request ' + f.requests[0].name);
	const reason = batch.validate(bulk); if (#is_defined(reason)) { throw Error(reason); }
	f.native.with_write(() => { bulk.applied = batch.apply(bulk); });
	test.assert(owner.get_energy_state().credits == reserve + 20 && !base.has_facility('RECYCLING_TANKS'), 'Sale balance ' + #to_string(owner.get_energy_state().credits) + ' from ' + #to_string(reserve));
	f.native.with_write(() => { batch.rollback(bulk); });
	#print('SCRAP_RESERVE sale-cancelled ' + #to_string(owner.get_energy_state().credits - reserve));
	const sale = make('sell','RECYCLING_TANKS',true); apply(sale);
	test.assert(base.get_intake() == intake && !base.has_facility('RECYCLING_TANKS') && base.has_facility('HEADQUARTERS'));
	test.assert(owner.get_energy_state().credits == reserve + 20 && base.get_production() == project);
	#print('SCRAP_RESERVE sale-confirmed ' + #to_string(owner.get_energy_state().credits - reserve));
	const second = make('sell','HEADQUARTERS',true); test.assert(#is_defined(editor.validate(second)));
	#print('SCRAP_RESERVE denial-closed ' + #to_string(owner.get_energy_state().credits - reserve));
	f.native.with_write(() => { editor.rollback(sale); editor.rollback(added); });
	test.assert(base.get_intake() == intake && owner.get_energy_state().credits == reserve && base.last_facility_sale == 0);
	f.view.root.remove();
});
behavior.scenario('Laboratory card can follow a dependent and return through its prerequisites', () => {
	const f = #include('./_research_ui_fixture')(false);
	test.assert(f.controller.open_laboratories());
	find_control(f,'Synthetic 3').emit('click',{});
	test.assert(find_control(f,'Synthetic 1') != null);
	find_control(f,'Synthetic 0').emit('click',{});
	test.assert(find_control(f,'Synthetic 3') != null && #sizeof(f.pending.requests) == 0);
	f.key('ESCAPE'); f.view.root.remove();
});
behavior.scenario('Short city viewport hides allocation, restores it on resize, and renders the Support and Psych tabs', () => {
	const f = fixture(false, true);
	f.view.ui.get_width = () => { return 800; }; f.view.ui.get_height = () => { return 600; };
	const window = f.popup.popups.base_screen; window.resize();
	test.assert(window.el.top == 0 && !f.management.sections.energy.body.visible && f.management.body.height == 346);
	const params = {}; params.area = f.view.root; params.game = f.events;
	const data = {}; data.base = f.base;
	const support = #include('../default/ui/parts/game/popup/base_screen/middle_area/support');
	const psych = #include('../default/ui/parts/game/popup/base_screen/middle_area/psych');
	support.init(params); support.set(data); psych.init(params); psych.set(data);
	const roster = f.base.get_unit_support();
	test.assert(#sizeof(support.map.children) > 20 && support.summary.text == 'Forces Supported: ' + #to_string(#sizeof(roster.units)));
	test.assert(f.view.find('text','text','UNMODIFIED') != null);
	f.view.ui.get_width = () => { return 1024; }; f.view.ui.get_height = () => { return 768; };
	window.resize(); test.assert(f.management.sections.energy.body.visible && f.management.body.height == 442);
	f.view.root.remove();
});
