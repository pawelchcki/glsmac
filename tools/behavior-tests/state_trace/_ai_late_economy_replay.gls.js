// Replay the observed roster losses. Terrain and city jobs advance autonomously.
test.economy_before_round = (f,year) => {
	for (loss of losses) {
		if (year == loss.year) {
			f.with_write(() => {
				let count = 0;
				for (unit of f.game.um.get_units_of_type('ScoutPatrol')) {
					if (unit.owner == loss.owner) { f.game.um.despawn_unit(unit.id); count++; }
				}
				test.assert(count == 1,'Expected one opening Scout for supplied loss');
			});
		}
	}
};
test.economy_after_round = (f,year) => {
	const game = f.game;
	for (unit of game.um.get_units()) {
		#print('LATE_UNIT ' + #to_string(year) + ' ' + #to_string(unit.owner + 1) + ' ' + unit.get_def().name);
		if (unit.def == 'Formers' && game.get_player(unit.owner).type == 'computer') {
			const tile = unit.get_tile(); const work = unit.get_terraforming();
			#print('LATE_FORMER ' + #to_string(year) + ' ' + #to_string(unit.owner + 1) + ' ' + #to_string(tile.x) + ' ' + #to_string(tile.y) +
				' ' + (work.active ? work.action : 'idle'));
		}
		if (unit.owner == 3 && year >= first_loss) {
			const city = unit.get_tile().get_base();
			const home = city != null && city.get_owner().id == unit.owner;
			#print('LATE_MORGAN ' + #to_string(year) + ' ' + #to_string(home) + ' ' + unit.get_order());
		}
	}
};
const behavior = #include('./_behavior');
#include('./_ai_economy_ledger')(behavior,32);
