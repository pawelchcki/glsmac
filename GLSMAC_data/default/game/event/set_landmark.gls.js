return {
	validate:(e) => {
		const d = e.data; const game = e.game;
		if (d.turn != game.get_turn() || game.is_turn_complete(e.caller)) { return 'Landmark order expired'; }
		if (#typeof(d.x) != 'Int' || #typeof(d.y) != 'Int' || #typeof(d.previous) != 'String' || #typeof(d.name) != 'String' ||
			(d.name != '' && #trim(d.name) == '')) { return 'Invalid landmark name'; }
		const tm = game.get_tm();
		if (d.x < 0 || d.y < 0 || d.x >= tm.get_map_width() || d.y >= tm.get_map_height() || d.x % 2 != d.y % 2) { return 'Invalid landmark location'; }
		if (tm.get_landmark(d.x,d.y) != d.previous || d.name == d.previous) { return 'Landmark has changed'; }
	},
	apply:(e) => { const d = e.data; e.game.get_tm().set_landmark(d.x,d.y,d.previous,d.name); },
	rollback:(e) => { const d = e.data; e.game.get_tm().set_landmark(d.x,d.y,d.name,d.previous); },
};
