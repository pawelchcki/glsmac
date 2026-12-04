// Supply the roster losses and the local forest when each city reconsiders
// its worker. All stores, production, assignments and resulting units stay live.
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
		if (unit.owner == 3 && year >= first_loss) {
			const city = unit.get_tile().get_base();
			const home = city != null && city.get_owner().id == unit.owner;
			#print('LATE_MORGAN ' + #to_string(year) + ' ' + #to_string(home) + ' ' + unit.get_order());
		}
	}
	for (job of jobs) {
		if (year == job.year) {
			f.with_write(() => {
				let assigned = 0;
				for (base of game.bm.get_bases()) {
					if (base.get_owner().id == job.owner) {
						const center = base.get_tile();
						const site = job.mask == 257 ? center.get_N() : center.get_E();
						const improvements = game.tm.get_terraforming(site.x,site.y);
						improvements.forest = true;
						game.tm.apply_terrain([{x:site.x,y:site.y,terraforming:improvements}],[]);
						const assignment = #include('../default/game/computer_workforce').reassign(game,base);
						test.assert(#is_defined(assignment) && assignment.tile == site,'Computer must choose its newly productive square');
						assigned++;
					}
				}
				test.assert(assigned == 1,'Expected one capital for supplied forest job');
			});
		}
	}
};
const behavior = #include('./_behavior');
#include('./_ai_economy_ledger')(behavior,32);
