// Research terms are settled while the channel remains open. Commlink access
// begins on closing the channel. The opening captures use one computer rival.
const transfer = #include('transfer_research');
const has = (word, bit) => { return (word / bit) % 2 == 1; };
const flag = (word, bit, on) => { return has(word, bit) == on ? word : (on ? word + bit : word - bit); };
const adjacent = (unit, peer) => {
	for (tile of unit.get_tile().get_surrounding_tiles()) {
		for (other of tile.get_units()) { if (other.owner == peer && !(tile.is_water == true && #include('../unit_abilities').has(other, 64))) { return true; } }
		const city = tile.get_base(); if (city != null && city.get_owner().id == peer) { return true; }
	}
	return false;
};
const technologies = (game, owner, other) => {
	const choices = [];
	for (entry of game.get('technology_rules')) {
		if (entry.id < 88 && game.technologies.has_tech(entry.id, owner + 1) &&
			!#is_defined(game.validate_technology_grant(other, entry.id, (0 - 1)))) { choices :+ {id: entry.id + 0, name: entry.name + ''}; }
	}
	return choices;
};
const exchange = (e) => {
	const data = e.data;
	const barter = data.action == 'exchange';
	const request = {caller: 0, data: {from_player: barter ? data.peer : e.caller, to_player: barter ? e.caller : data.peer,
		technology: barter ? data.receive : data.give, reciprocal: barter ? data.give : (0 - 1)}};
	request.game = e.game;
	return request;
};
const targets = (game, actor, peer) => {
	const choices = [];
	if (!has(game.get_relationship(actor,peer),2) || !has(game.get_relationship(peer,actor),2)) { return choices; }
	for (candidate of game.get_players()) {
		const id = candidate.id;
		if (id != actor && id != peer && candidate.type == 'computer' &&
			has(game.get_relationship(actor,id),16) && has(game.get_relationship(id,actor),16) &&
			game.get_relationship(peer,id) == 8 && game.get_relationship(id,peer) == 8) { choices :+ id + 0; }
	}
	return choices;
};
const counter_key = (peer,target) => { return 'joint_attack_counter_' + #to_string(peer) + '_' + #to_string(target); };
const validate = (e) => {
	const d = e.data; const game = e.game;
	if (#typeof(e.caller) != 'Int' || #typeof(d.peer) != 'Int' || d.peer == e.caller || #typeof(d.turn) != 'Int' ||
		!game.is_started() || d.turn != game.get_turn() || game.is_turn_complete(e.caller)) { return 'Contact has expired'; }
	const peer = #include('../energy_income').resolve(game,d.peer);
	if (peer == null || peer.type != 'computer') { return 'Choose a computer contact'; }
	if ((#is_defined(game.diplomacy) && game.diplomacy.view(e.caller).sunspots) || game.get_tm().get_climate().sunspots > 0) { return 'Sunspots disrupt communications'; }
	const current = game.get_relationship(e.caller,d.peer);
	if (current != d.expected) { return 'Diplomatic terms changed'; }
	if (!has(current,8)) {
		const unit = #include('../unit_orders').resolve(game,d);
		if (unit == null || unit.owner != e.caller || !adjacent(unit,d.peer)) { return 'Channel requires an encounter'; }
	}
	if (d.action == 'exchange' || d.action == 'gift') { return transfer.validate(exchange(e)); }
	if (d.action == 'joint_attack') {
		if (#typeof(d.target) != 'Int') { return 'Choose a joint attack target'; }
		for (id of targets(game,e.caller,d.peer)) {
			if (id == d.target) { return transfer.validate(exchange(e)); }
		}
		return 'Joint attack terms have changed';
	}
	if (d.action == 'close') { return; }
	if (d.action == 'truce' && has(current,16)) { return; }
	if (d.action == 'offer_treaty' && !has(current,16)) { return; }
	if (d.action == 'treaty' && !has(current,16)) { return; }
	if (d.action == 'pact' && has(current,2) && !has(current,16)) { return; }
	return 'Diplomatic proposal unavailable';
};
const terms = (word, action) => {
	if (action == 'exchange') { return flag(word,16777216,true); }
	if (action == 'gift') {
		if (has(word,2)) { return word; }
		const gift = flag(flag(word,16777216,true),67108864,true);
		return has(word,16) ? gift : flag(flag(gift,4,true),65536,true);
	}
	if (action == 'offer_treaty') { return flag(flag(word,4,true),65536,true); }
	if (action == 'truce') { return flag(flag(flag(word,16,false),4,true),512,true); }
	if (action == 'treaty') { return flag(flag(flag(flag(word,4,true),2,true),512,true),16777216,true); }
	if (action == 'pact') { return flag(word,1,true); }
	if (action == 'close') {
		let settled = flag(word,8,true);
		if (has(word,4)) {
			settled = flag(flag(settled,2147483648,true),134217728,true);
			if (!has(word,2)) { settled = flag(settled,1073741824,true); }
		}
		return settled;
	}
	return word;
};
return {
	adjacent: adjacent, technologies: technologies, targets:targets, has: has, validate: validate,
	apply: (e) => {
		const error = validate(e); if (#is_defined(error)) { throw Error(error); }
		const d = e.data; const a = e.caller; const b = d.peer;
		const changes = [];
		const change = (from,to,after) => {
			changes :+ {from:from + 0,to:to + 0,before:e.game.get_relationship(from,to),after:after + 0};
		};
		const current = e.game.get_relationship(a,b); const reverse = e.game.get_relationship(b,a);
		change(a,b,terms(current,d.action));
		change(b,a,d.action == 'joint_attack' ? flag(reverse,128,true) : terms(reverse,d.action));
		const receipt = {changes:changes,research:null};
		if (d.action == 'joint_attack') {
			// The observed paid declaration has two distinct directed words.
			// The additional counter is opaque and has no inferred countdown.
			change(b,d.target,2147483992); change(d.target,b,2147483928);
			receipt.key = counter_key(b,d.target); receipt.previous = e.game.get(receipt.key);
		}
		if (d.action == 'exchange' || d.action == 'gift' || d.action == 'joint_attack') { receipt.research = transfer.apply(exchange(e)); }
		for (row of changes) { e.game.set_relationship(row.from,row.to,row.before,row.after); }
		if (#is_defined(receipt.key)) { e.game.set(receipt.key,50); }
		return receipt;
	},
	rollback: (e) => {
		const r = e.applied;
		for (row of r.changes) {
			if (e.game.get_relationship(row.from,row.to) != row.after) { throw Error('Contact receipt is stale'); }
		}
		if (#is_defined(r.key) && e.game.get(r.key) != 50) { throw Error('Joint attack receipt is stale'); }
		if (r.research != null) { const grant = exchange(e); grant.applied = r.research; transfer.rollback(grant); }
		for (row of r.changes) { e.game.set_relationship(row.from,row.to,row.after,row.before); }
		if (#is_defined(r.key)) {
			if (#is_defined(r.previous)) { e.game.set(r.key,r.previous); } else { e.game.unset(r.key); }
		}
	},
};
