return (game, unit) => {
	const home = unit.get_home_base_id();
	if (home > 0) {
		for (city of game.get_bm().get_bases()) {
			if (city.id == home && city.get_owner().id == unit.owner) { return city.name + ''; }
		}
	}
	return 'Independent';
};
