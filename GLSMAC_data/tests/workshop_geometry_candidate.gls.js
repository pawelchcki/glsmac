// Capture the real Workshop controls and their viewport rectangles with the
// display fixture. The Python comparator binds them to the recorded evidence.
const fixture = #include('./_design_workshop_ui_fixture');
for (size of [[800, 600, 'classic'], [800, 600, 'crossfire'], [1024, 768, 'crossfire']]) {
	const f = fixture('Ecology', 8, 'Citizen', size[2]);
	f.view.ui.get_width = () => { return size[0]; }; f.view.ui.get_height = () => { return size[1]; };
	const editor = f.open(); const rows = {}; const roster = [];
	for (b of editor.surface.children) {
		if (b.kind == 'button') {
			const bounds = [b.left, b.top, b.left + b.width, b.top + b.height];
			rows[b.text] = bounds;
			if (b.height == 50) { roster :+ bounds; }
		}
	}
	for (b of editor.actions.children) {
		if (b.visible) {
			const x = b.left + editor.actions.left; const y = b.top + editor.actions.top;
			rows[b.text] = [x, y, x + b.width, y + b.height];
		}
	}
	#print('WORKSHOP_GEOMETRY ' + #json_text_exact({width: size[0], edition: size[2], rows: rows, roster: roster}));
	editor.close();
}
test.assert(true);

// Capture actual emitted text from each rendered state. Ability cards are
// indexed separately so swapping their two names cannot satisfy the replay.
const capture = (name, f, s) => {
	const labels = []; const ability = [];
	for (t of f.view.live('text')) { labels :+ (t.text + ''); }
	for (row of [1, 2]) {
		let name = '';
		for (node of s.surface.children) {
			if (node.kind == 'text' && node.left == s.layout.x + 436 && node.top == s.layout.y + 68 + row * 94) { name = node.text + ''; }
		}
		ability :+ name;
	}
	#print('WORKSHOP_TEXT ' + #json_text_exact({step: name, labels: labels, ability: ability}));
};
const stock = fixture('Ecology'); const stock_editor = stock.open();
capture('stock', stock, stock_editor);
stock.click('* Formers'); capture('former', stock, stock_editor);
stock.click('WEAPON'); stock.click('HAND WEAPONS'); capture('former-changed', stock, stock_editor);
stock.click('APPLY'); capture('scout', stock, stock_editor); stock_editor.close();

const classic = fixture('Ecology', 10); const classic_editor = classic.open('FORMERS');
capture('classic-former', classic, classic_editor);
classic.click('WEAPON'); classic.click('COLONY MODULE'); capture('classic-colony-draft', classic, classic_editor);
classic.click('APPLY'); capture('classic-colony', classic, classic_editor); classic_editor.close();

for (factor of [8, 10]) {
	const laser = fixture('Physic', factor); const s = laser.open();
	capture('laser-draft-' + #to_string(factor), laser, s);
	laser.click('APPLY'); capture('laser-' + #to_string(factor), laser, s);
	s.close(); const reopened = laser.open(); capture('after-laser-' + #to_string(factor), laser, reopened); reopened.close();
}

const fusion = fixture('Fusion'); const powered = fusion.open();
capture('fusion', fusion, powered); fusion.click('REACTOR'); fusion.click('FISSION PLANT'); capture('fission', fusion, powered);
fusion.click('REACTOR'); fusion.click('FUSION REACTOR'); fusion.click('APPLY'); capture('fusion-committed', fusion, powered); powered.close();

const training = fixture(['Integ', 'Neural']); const infantry = training.open();
training.click('SPECIAL ABILITY 1'); training.click('High Morale'); training.click('OK'); capture('morale', training, infantry);
training.click('SPECIAL ABILITY 2'); training.click('Non-Lethal Methods'); training.click('OK'); capture('two-abilities', training, infantry);
training.click('SPECIAL ABILITY 1'); training.click('No Special Ability'); training.click('OK'); capture('only-second', training, infantry);
infantry.close();
