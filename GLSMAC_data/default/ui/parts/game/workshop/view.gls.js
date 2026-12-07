const fields = [
	['chassis', 'CHASSIS'], ['weapon', 'WEAPON'], ['armor', 'SHIELDING'],
	['reactor', 'REACTOR'], ['ability1', 'SPECIAL ABILITY 1'], ['ability2', 'SPECIAL ABILITY 2'],
];
const actions = [
	['rename', 1, 347], ['done', 0, 347], ['cancel', 4, 347], ['upgrade', 3, 347],
	['obsolete', 2, 347], ['', 3, 321], ['retire', 4, 321], ['', 1, 321], ['apply', 0, 321],
];
const presets = [
	'Garrison', 'Air Assault', 'Infantry', 'Air Defense', 'Artillery', 'Chopper', 'Tank',
	'Missile', 'Scout', 'Buster', 'Naval', 'Paradrop', 'Transport', 'Amphibious',
];
const tips = {
	apply: [253, 'Apply: Apply changes but do not exit screen.'],
	done: [128, 'Accept this unit design'], cancel: [108, 'Cancel unit design'],
	rename: [124, 'Rename this unit type'], retire: [288, 'Retire: Retire this unit: disband all units of this type.'],
	obsolete: [187, 'Mark this unit design as obsolete:', 'it will no longer show up on lists.'],
	upgrade: [211, 'Upgrade all units of this type to', 'another unit design you have created.'],
	preset: [244, 'Presets: Click these buttons for advice on', 'how to design a particular type of unit.'],
};
return (s) => {
	const v = s.surface; v.clear();
	const l = s.layout; const x = l.x; const y = l.y;
	const button = (label, left, top, width, height, cb, container) => {
		const host = #is_defined(container) ? container : v;
		const b = host.button({class: 'game-popup-button', text: label, align: 'top left', left: left, top: top, width: width, height: height});
		b.on('click', () => { if (s.live() && s.modal == null && s.pending == null) { cb(); } return true; });
		return b;
	};
	const tooltip = (b, id, left_offset, top_offset) => {
		const info = tips[id]; let tip = null;
		const hide = () => { if (tip != null) { tip.remove(); tip = null; } };
		b.on('mouseover', () => {
			if (!s.live() || s.modal != null || tip != null) { return; }
			const h = (#sizeof(info) - 1) * 14; let left = b.left + (b.width - info[0]) / 2;
			if (#is_defined(left_offset)) { left += left_offset; }
			if (left + info[0] > s.width) { left = s.width - info[0]; }
			if (left < 0) { left = 0; }
			tip = v.panel({align: 'top left', left: left, top: b.top + (#is_defined(top_offset) ? top_offset : 0) - h, width: info[0], height: h,
				background: 'black', border: 'white,1'});
			for (let i = 1; i < #sizeof(info); i++) {
				tip.text({font: 'arialnb.ttf:12', color: 'white', align: 'top center', top: (i - 1) * 14, text: #uppercase(info[i])});
			}
		});
		b.on('mouseout', hide);
	};
	const preview = s.preview();
	const center = v.panel({class: 'default-panel-inner', align: 'top left', left: x + 108, top: y + 4, width: 321, height: 316});
	const caption = (panel, text, top) => { panel.text({class: 'base-screen-frame-text-important', text: text, align: 'top center', top: top}); };
	caption(center, #uppercase(preview.name), 33);
	caption(center, 'COST: ' + #to_string(preview.rows * s.factor), 53);
	const committed = s.existing();
	const prototype = preview.prototyped ? 'PROTOTYPE COMPLETE' : 'PROTOTYPE COST: ' + #to_string(s.prototype_price(preview));
	caption(center, prototype, 69);
	const stat_line = #to_string(preview.offense) + '-' + #to_string(preview.defense) + '-' + #to_string(preview.movement) +
		(s.draft.reactor > 1 ? '*' + #to_string(s.draft.reactor) : '');
	caption(center, stat_line, 250);
	const render = #include('../../../../units/render')(s.unit_definition());
	center.surface({align: 'top center', top: 130, width: render.w, height: render.h, background: render.file + ':crop(' +
		#to_string(render.x) + ',' + #to_string(render.y) + ',' + #to_string(render.x + render.w - 1) + ',' + #to_string(render.y + render.h - 1) + ')'});
	for (let i = 0; i < #sizeof(fields); i++) {
		const field = fields[i][0] + ''; const title = fields[i][1] + '';
		const options = s.options(field); let name = ''; let detail = ''; let cost = 0;
		for (row of options) {
			if (row.id == s.draft[field]) { name = #uppercase(row.name); detail = #uppercase(row.description); cost = row.cost; }
		}
		if (field == 'armor') { if (s.draft.armor == 0) { name = 'NONE'; } detail = 'LEVEL ' + #to_string(preview.defense); }
		if (field == 'reactor') { detail = 'POWER ' + #to_string(s.draft.reactor); }
		if (field == 'weapon') {
			detail = preview.offense == 0 ? 'EQUIPMENT ' + #to_string(cost) : 'WEAPON ' + #to_string(preview.offense);
		}
		if (field == 'chassis') {
			detail = (preview.triad == 0 ? 'LAND' : (preview.triad == 1 ? 'SEA' : 'AIR')) + ' ' + #to_string(preview.movement);
		}
		if (field == 'ability1' || field == 'ability2') {
			if (s.draft[field] < 0) { name = 'NONE'; detail = ''; } else { name += ':'; }
		}
		const left = x + (i >= 3 ? 432 : 0); const top = y + 4 + (i % 3) * 94;
		const b = button(title, left, top, 105, 91, () => { s.pick(field); });
		b.font = 'arialnb.ttf:13'; b.textalign = 'top center'; b.texttop = 4;
		v.text({class: 'base-screen-frame-text-important', font: 'arialnb.ttf:12', align: 'top left', left: left + 4, top: top + 64, text: name});
		if (detail != '') {
			v.text({class: 'base-screen-frame-text-important', font: 'arialnb.ttf:11', align: 'top left', left: left + 4, top: top + 77, text: detail});
		}
	}
	// The seven actions and two locally hidden children share the measured
	// Workshop registration order. Cards and roster form separate surfaces.
	s.actions = v.panel({align: 'top left', left: x - 27, top: y, width: 623, height: 387});
	if (#is_defined(s.actions.presentation_role)) { s.actions.presentation_role('group', 'game.design_workshop.actions'); }
	for (spec of actions) {
		const action = spec[0] + '';
		const inset = s.compact_classic && action == 'done' ? 5 : 0;
		const right_inset = s.compact_classic && action == 'cancel' ? 1 : 0;
		const b = button(#uppercase(action), 27 + spec[1] * 108 + inset, spec[2], 105 - inset - right_inset, 20, () => { s.act(action); }, s.actions);
		if (action == '') { b.hide(); }
		else {
			if (#is_defined(b.presentation_role)) { b.presentation_role('button', 'game.design_workshop.' + action); }
			tooltip(b, action, x - 27, y);
		}
	}
	const footer = v.panel({class: 'default-panel-inner', align: 'top left', left: s.width / 2 - 144, top: s.height - 204, width: 285, height: 123});
	caption(footer, 'DESIGN WORKSHOP', 25);
	let status = 'DESIGNING NEW UNIT (SLOT #' + #to_string(s.draft.slot - s.state.faction * 64 + 1) + ')';
	if (committed != null) { status = committed.slot < 64 ? 'EXAMINING BASIC UNIT' : 'EXAMINING PREVIOUS DESIGN'; }
	else { for (old of s.state.designs) { if (old.slot == s.source_slot) { status = 'NEW DESIGN BASED ON OLD'; } } }
	caption(footer, status, 70);
	if (committed != null) {
		const context = v.panel({class: 'default-panel-inner', align: 'top left', left: 2, top: s.height - 206, width: 243, height: 138});
		caption(context, #uppercase(committed.name), 10); caption(context, '(' + stat_line + ')', 32);
		const usage = s.usage(committed.slot);
		if (usage != null) { caption(context, #to_string(usage.active) + ' ACTIVE', 53); caption(context, #to_string(usage.in_production) + ' IN PRODUCTION', 72); }
		if (committed.obsolete) { caption(context, 'OBSOLETE', 95); }
	}
	v.text({class: 'base-screen-frame-title', align: 'top left', left: l.presetX + 48, top: l.presetY - 24, text: 'VEHICLE PRESETS'});
	for (let preset_index = 0; preset_index < #sizeof(presets); preset_index++) {
		const name = presets[preset_index] + '';
		const b = button(#uppercase(name), l.presetX + (preset_index % 2) * 115, l.presetY + (preset_index / 2) * 23, 112, 21, () => { s.preset(name); });
		b.font = 'arialnb.ttf:14'; tooltip(b, 'preset');
	}
	const rows = s.roster();
	const cards = #js_call('ui/workshop', 'roster', {faction: s.state.faction, rows: rows, selected: s.draft.slot, center: s.center, offset: s.offset});
	let col = 0;
	for (card of cards) {
		const slot = card.slot + 0;
		const b = button(card.label, 27 + col * l.pitch, l.rosterTop, l.pitch - 2, 50, () => { s.select(slot); });
		b.font = 'arialnb.ttf:12'; b.active = card.active; col++;
	}
	button('<', 12, l.rosterTop + 6, 14, 38, () => { s.offset = s.offset - 1; s.draw(); });
	button('>', 27 + 10 * l.pitch + 6, l.rosterTop + 6, 14, 38, () => { s.offset = s.offset + 1; s.draw(); });
};
