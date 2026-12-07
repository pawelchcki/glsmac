const behavior = #include('./_behavior');
behavior.scenario('restored blind discovery reaches its next target and settles after the gallery', () => {
	const source = #include('./_research_fixture')(true);
	const ui = #include('./_research_ui_fixture')(true,true);
	const configure = (f) => {
		const definitions = f.game.get('technology_rules'); let owner = 2;
		for (let i = 0; i < f.owner.id; i++) { owner = owner * 2; }
		f.with_write(() => {
			for (let id = 0; id < 89; id++) {
				const shown = id == 0 || id == 5 || id == 6;
				const prereqs = shown ? [(0 - 1),(0 - 1)] : [(0 - 2),(0 - 2)];
				definitions[id].prerequisites = prereqs;
				f.game.technologies.set(id,prereqs,id == 6 ? owner : 0,[0,0,0,0]);
			}
		});
		definitions[0].name = 'Biogenetics'; definitions[5].name = 'Doctrine: Mobility'; definitions[6].name = 'Centauri Ecology';
		f.game.set('technology_rules',definitions);
	};
	configure(source); configure(ui);
	source.set_turn(11);
	source.command('advance_research',{player_id:source.owner.id + 0,turn_id:11,target_id:0,income:7,requirement:8},0);
	source.set_turn(12);
	source.command('advance_research',{player_id:source.owner.id + 0,turn_id:12,target_id:0,income:1,requirement:8},0);
	const rows = []; for (let id = 0; id < 89; id++) { rows :+ source.game.technologies.get(id); }
	ui.set_turn(12); ui.with_write(() => { ui.game.technologies.replace(rows); });
	ui.restore_research(source.research_snapshot('current'));
	const result = [];
	const record = () => {
		const g = ui.game; const id = ui.owner.id; const acquired = [];
		for (let tech = 0; tech < 88; tech++) { if (g.technologies.has_tech(tech,id + 1)) { acquired :+ (tech + 0); } }
		const phase = ui.popup.popup == null ? 'map' : ui.popup.popup.id;
		const state = {dialog:phase,accumulated:g.get_research_science(id).accumulated + 0,target_id:g.get_research_state(id).target_id + 0};
		state.owned_tech_ids = acquired; state.stage = g.get_research_report(id).stage + 0;
		result :+ state;
	};
	// No new grant notification is sent on the receiving session.
	test.assert(ui.key('R',{shift:true}) && ui.game.has_pending_actions(ui.owner.id)); record();
	ui.key('ENTER'); ui.deliver(); record();
	test.assert(ui.popup.popup_def.header.text == 'CONFIRM RESEARCH PRIORITIES' && ui.popup.popup_def.rows[0].check.text == 'X');
	ui.popup.popup_def.ok.emit('click',{}); ui.deliver(); record();
	test.assert(ui.popup.popup_def.button.text == 'BACK');
	ui.popup.popup_def.button.emit('click',{}); ui.deliver(); record();
	test.assert(ui.popup.popup_def.button.text == 'CLOSE');
	ui.popup.popup_def.button.emit('click',{}); ui.deliver(); record();
	test.assert(!ui.game.has_pending_actions(ui.owner.id));
	#print('DISCOVERY_STATE|' + #json_text_exact(result));
	ui.view.root.remove();
});
