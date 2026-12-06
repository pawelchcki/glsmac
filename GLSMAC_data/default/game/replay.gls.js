// Keep one city-ownership snapshot per change. The display can step through
// the intervening years without storing another copy of an unchanged map.
const frame = (game) => {
	const cities = [];
	for (city of game.get_bm().get_bases()) {
		const tile = city.get_tile();
		cities :+ {x:tile.x + 0,y:tile.y + 0,owner:city.get_owner().id + 0};
	}
	return {year:game.get_year() - 1,cities:cities};
};
return {
	frame:frame,
	capture:(game) => {
		let history = game.get('replay_history');
		if (#typeof(history) != 'Array') { history = []; }
		const current = frame(game); const count = #sizeof(history);
		if (count > 0) {
			const last = history[count - 1];
			if (last.cities == current.cities) { return; }
			if (last.year == current.year) { history[count - 1] = current; game.set('replay_history',history); return; }
		}
		history :+ current;
		game.set('replay_history',history);
	},
};
