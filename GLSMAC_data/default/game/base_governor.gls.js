const modes = ['Explore', 'Discover', 'Build', 'Conquer'];
const enabled = (bits, index) => {
	for (let i = 0; i < index; i++) { bits = bits / 2; }
	return bits % 2 == 1;
};
const snapshot = (base) => {
	const governor = base.get_governor();
	return {id: base.id + 0, flags: governor.flags, options: governor.options, production: base.get_production()};
};
return {
	modes: modes, enabled: enabled, snapshot: snapshot,
	label: (flags) => {
		if (flags < 128) { return 'Governor Off'; }
		let label = '';
		for (let i = 0; i < 4; i++) {
			if (enabled(flags, i)) { if (label != '') { label += ', '; } label += modes[i]; }
		}
		return label;
	},
	submit: (game, bases, action, value) => {
		game.event('set_base_governor', {turn: game.get_turn(), bases: bases, action: action, value: value});
	},
};
