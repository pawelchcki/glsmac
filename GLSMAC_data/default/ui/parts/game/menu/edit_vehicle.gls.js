const flags = ['Unit counts as objective.', 'Randomize starting location.', 'Start at random monolith.',
	'Start at random fungus.', 'Unit is a "Lurker": don\'t move until player adjacent.',
	'Unit invisible until player enters square.', 'Unit has received a monolith upgrade.'];
return (game,popup,unit,request,kind) => {
	const before = unit.get_editor_data();
	const after = #clone(before);
	let form = null; let apply = null;
	if (kind == 'data') {
		form = {mode:'fields',title:'Edit Vehicle Data',labels:['Damage Incurred (times ten):','Moves Expended (times three):','Year to End Lurking'],
			values:[before.damage,before.moves,before.lurking]};
		apply = (answer) => { after.damage = answer.values[0]; after.moves = answer.values[1]; after.lurking = answer.values[2]; };
	}
	if (kind == 'flags') {
		form = {mode:'checks',title:'Editing Unit',labels:flags,mask:before.flags};
		apply = (answer) => { after.flags = answer.mask; };
	}
	if (kind == 'morale') {
		form = {mode:'list',title:'Scenario Editor: Unit Morale',labels:game.get_um().get_moraleset(unit.get_def().morale),selected:before.morale};
		apply = (answer) => { after.morale = answer.selected; };
	}
	if (kind == 'player') {
		const labels = ['Aliens']; const ids = [(0-1)]; let selected = 0;
		for (player of game.get_players()) {
			if (player.id == before.owner) { selected = #sizeof(ids); }
			ids :+ (player.id + 0); labels :+ (player.get_faction().identity[2] + '');
		}
		form = {mode:'list',title:'Select Unit Owner',labels:labels,selected:selected};
		apply = (answer) => { if (ids[answer.selected] >= 0) { after.owner = ids[answer.selected]; } };
	}
	popup.set('scenario_form',form);
	popup.show('scenario_form',(answer) => {
		if (#typeof(answer) != 'Object') { return; }
		apply(answer);
		if (after != before) {
			request.before = before; request.after = after; game.event('edit_vehicle',request);
		}
	});
};
