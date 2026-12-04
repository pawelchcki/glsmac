return (p) => {
	const mode = {regular:false,bases:false,ocean:false};
	const draw = () => {
		let known = [];
		if (mode.regular || mode.bases) { known = p.game.get_known_tiles(p.game.get_player().id,true); }
		p.glsmac.map_grid(known,mode.regular,mode.ocean,mode.bases);
	};
	const refresh = () => { if (mode.regular || mode.bases) { draw(); } };
	p.root.listen(p.game,'turn',refresh);
	p.root.listen(p.game,'unit_move',refresh);
	return {
		toggle:(which) => { mode[which] = !mode[which]; draw(); return true; },
		apply:(values,old) => {
			let changed = false;
			for (row of [['regular','SHOW MAP GRID.'],['ocean','SHOW MAP GRID IN OCEAN SQUARES.'],['bases','SHOW BASE GRID.']]) {
				if (values[row[1]] != old[row[1]]) { mode[row[0]] = values[row[1]]; changed = true; }
			}
			if (changed) { draw(); }
		},
	};
};
