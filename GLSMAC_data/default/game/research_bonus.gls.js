// The first University Secrets of the Human Brain breakthrough in the stock
// census also awards row 44. Its device for scoring alternatives is untraced.
const candidate = (game, player_id, target) => {
	if (target != 48) { return false; }
	const definitions = game.get('technology_rules'); const previous = game.technologies.get(target);
	if (!#is_defined(definitions) || definitions[target].name != 'Secrets of the Human Brain' ||
		previous[1] != 0) { return false; }
	const player = game.get_player(player_id);
	return player.type == 'computer' && player.get_faction().id == 'UNIVERSITY';
};
const available = (game, player_id) => { return game.technologies.available(44,player_id + 1,true); };
const change = (game, player_id, add) => {
	const row = game.technologies.get(44); let bit = 2;
	for (let i = 0; i < player_id; i++) { bit = bit * 2; }
	const present = (row[1] / bit) % 2 == 1;
	if (present == add) { throw Error('University bonus technology ownership changed'); }
	game.technologies.set(44,row[0],row[1] + (add ? bit : (0 - bit)),row[2]);
};
return {candidate:candidate,available:available,change:change};
