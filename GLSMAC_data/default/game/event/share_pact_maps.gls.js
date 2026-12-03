// The allies acknowledge the Pact before their cartographers upload the maps.
const validate = (e) => {
	const a = e.caller; const b = e.data.peer; const game = e.game;
	if (#typeof(b) != 'Int' || a == b || b < 0 || b >= 7 || game.get_turn() != e.data.turn ||
		!game.is_started() || game.is_turn_complete(a)) { return 'Map exchange has expired'; }
	if ((#is_defined(game.diplomacy) && game.diplomacy.view(a).sunspots) || game.get_tm().get_climate().sunspots > 0) { return 'Sunspots disrupt communications'; }
	if (game.get_relationship(a,b) % 2 != 1 || game.get_relationship(b,a) % 2 != 1) { return 'Map upload requires a Pact'; }
};
return {
	validate: validate,
	apply: (e) => {
		const error = validate(e); if (#is_defined(error)) { throw Error(error); }
		const a = e.caller; const b = e.data.peer; const game = e.game;
		const receipt = {first:game.get_known_tiles(a,false),second:game.get_known_tiles(b,false)};
		let union = []; let seen = {};
		for (owner of [a,b]) {
			for (index of game.get_known_tiles(owner,true)) {
				const key = #to_string(index);
				if (!#is_defined(seen[key])) { seen[key] = true; union :+ index + 0; }
			}
		}
		game.replace_shared_tiles(a,receipt.first,union); game.replace_shared_tiles(b,receipt.second,union);
		receipt.upload = game.get_known_tiles(a,false);
		return receipt;
	},
	rollback: (e) => {
		const a = e.caller; const b = e.data.peer; const r = e.applied; const game = e.game;
		if (game.get_known_tiles(a,false) != r.upload || game.get_known_tiles(b,false) != r.upload) { throw Error('Map upload has changed'); }
		game.replace_shared_tiles(a,r.upload,r.first); game.replace_shared_tiles(b,r.upload,r.second);
	},
};
