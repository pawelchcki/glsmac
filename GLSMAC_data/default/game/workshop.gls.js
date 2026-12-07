// The policy edits copied drafts. Only accepted game events write faction
// catalogs, native unit definitions and base production recipes.
const render = #include('../units/render');
const choice = (slot) => {
	if (slot == 0) { return 'COLONY_POD'; }
	if (slot == 1) { return 'FORMERS'; }
	if (slot == 2) { return 'SCOUT_PATROL'; }
	return 'WORKSHOP_' + #to_string(slot);
};
const technologies = (game, player) => {
	const owned = [];
	if (game.get('technologies_initialized') == true) {
		for (entry of game.get('technology_rules')) {
			if (game.technologies.has_tech(entry.id, player.id + 1)) { owned :+ (entry.token + ''); }
		}
	}
	return owned;
};
const policy = (game, action, input) => {
	const rules = game.get('workshop_rules');
	if (#is_defined(rules) && rules != null) { input.rules = rules; }
	return #js_call('game/workshop', action, input);
};
const state = (game, player) => {
	const saved = player.get_workshop();
	if (saved != null) { return saved; }
	return policy(game, 'initialize', {faction: player.id + 1, technologies: technologies(game, player)});
};
const find = (catalog, slot) => {
	if (catalog != null) {
		for (design of catalog.designs) { if (design.slot == slot) { return design; } }
	}
	return null;
};
const definition_id = (row, mode) => {
	let id = choice(row.slot);
	for (field of ['chassis','weapon','armor','reactor','ability1','ability2']) { id += '/' + #to_string(row[field]); }
	if (mode == 8) { id += '/colony'; }
	return id;
};
const install = (game, player, catalog, row) => {
	const stats = policy(game, 'preview', {state: catalog, draft: row});
	const id = definition_id(row, stats.weaponMode); const um = game.get_um();
	let created = false;
	if (!um.has_unit_definition(id)) {
		const triad = #is_defined(stats.triad) ? stats.triad : (row.chassis == 3 ? 1 : (row.chassis == 5 ? 2 : 0));
		const signed = stats.offense < 0 || stats.defense < 0;
		const kind = stats.offense == 0 ? 'civilian' : (signed ? 'mixed' : 'conventional');
		const data = {name: row.name + '', type: 'static', morale: 'STANDARD',
			movement_type: triad == 1 ? 'water' : (triad == 2 ? 'air' : 'land'), movement_per_turn: stats.movement + 0,
			combat: {kind: kind, offense: stats.offense + 0, defense: stats.defense + 0, reactor: row.reactor + 0},
			ability_flags: stats.abilities + 0, can_terraform: stats.weaponMode == 9, render: render({id: id})};
		um.define_unit(id, data); created = true;
	}
	try {
		player.add_production_choice(choice(row.slot), {type: 'unit', id: id, cost: row.rows * 10,
			cost_rows: row.rows + 0, population_cost: stats.weaponMode == 8 ? 1 : 0});
	} catch { : (err) => { if (created) { um.undefine_unit(id); } throw Error(#to_string(err)); } }
	return {slot: row.slot + 0, id: id, created: created};
};
// Install recipes before publishing the new catalog, and unwind partial
// installs when another definition or active production prevents a change.
const sync = (game, player, before, after) => {
	const added = []; const removed = [];
	try {
		if (after != null) {
			for (row of after.designs) {
				if ((row.slot >= 64 || row.slot == 3) && find(before, row.slot) == null) {
					added :+ install(game, player, after, row);
				}
			}
		}
		if (before != null) {
			for (row of before.designs) {
				if ((row.slot >= 64 || row.slot == 3) && find(after, row.slot) == null) {
					player.remove_production_choice(choice(row.slot)); removed :+ #clone(row);
				}
			}
		}
		player.set_workshop(after);
	} catch { : (err) => {
		for (row of removed) { install(game, player, before, row); }
		for (entry of added) {
			player.remove_production_choice(choice(entry.slot));
			if (entry.created) { game.get_um().undefine_unit(entry.id); }
		}
		throw Error(#to_string(err));
	} }
	return {previous: before, expected: after, added: added};
};
const undo = (game, player, receipt) => {
	if (player.get_workshop() != receipt.expected) { throw Error('Workshop catalog changed after the command'); }
	if (receipt.crawler == true) { player.remove_production_choice('SUPPLY_CRAWLER'); }
	if (#is_defined(receipt.facilities)) {
		for (id of receipt.facilities) { player.remove_production_choice(id); }
	}
	sync(game, player, receipt.expected, receipt.previous);
	for (entry of receipt.added) { if (entry.created) { game.get_um().undefine_unit(entry.id); } }
};
const retire = (game, player, slot) => {
	const saved = player.get_workshop();
	const next = policy(game, 'retire', {state: state(game, player), slot: slot});
	return sync(game, player, saved, next);
};
const grant_facilities = (game, player, owned, receipt) => {
	const facilities = game.get('workshop_facilities');
	if (#typeof(facilities) != 'Array') { return; }
	for (facility of facilities) {
		let available = facility.prerequisite == 'None';
		for (token of owned) { if (token == facility.prerequisite) { available = true; } }
		for (entry of player.get_production_choices()) { if (entry.id == facility.id) { available = false; } }
		if (available) {
			player.add_production_choice(facility.id, {type: 'facility', id: facility.id + ''});
			receipt.facilities :+ (facility.id + '');
		}
	}
};
const publish = (game, player, saved, next, owned) => {
	const receipt = sync(game, player, saved, next);
	receipt.facilities = [];
	try { grant_facilities(game, player, owned, receipt); }
	catch { : (err) => { undo(game, player, receipt); throw Error(#to_string(err)); } }
	return receipt;
};
const discovery = (game, player, token) => {
	const owned = technologies(game, player);
	const changed = policy(game, 'research', {state: state(game, player), technologies: owned, discovery: token});
	const catalog = publish(game, player, player.get_workshop(), changed.state, owned);
	const crawler = game.get('supply_crawler_rule');
	if (#is_defined(crawler) && crawler.prerequisite == token) {
		let missing = true; for (choice of player.get_production_choices()) { if (choice.id == 'SUPPLY_CRAWLER') { missing = false; } }
		if (missing) {
			try { player.add_production_choice('SUPPLY_CRAWLER',#include('crawler').recipe(crawler)); catalog.crawler = true; }
			catch { : (err) => { undo(game,player,catalog); throw Error(err.reason); } }
		}
	}
	return {catalog: catalog, proposal: changed.proposal};
};
const initialize = (game, player) => {
	const owned = technologies(game, player);
	const next = policy(game, 'initialize', {faction: player.id + 1, technologies: owned});
	return publish(game, player, player.get_workshop(), next, owned);
};
// On reopening, an obsolete built design still assigned as a city's
// current project returns to service. Waiting orders alone do not count.
const reopen = (game, player, catalog) => {
	let next = catalog;
	for (row of catalog.designs) {
		if (row.slot >= 64 && row.obsolete && row.prototyped) {
			const project = choice(row.slot);
			const usage = game.workshop_quote(player.id, game.get_turn(), project, '', 0);
			if (usage.error == '' && usage.active > 0) {
				let current = false;
				for (base of game.get_bm().get_bases()) {
					if (base.get_owner().id == player.id && base.get_production().choice_id == project) { current = true; }
				}
				if (current) { next = policy(game, 'obsolete', {state: next, slot: row.slot + 0}); }
			}
		}
	}
	return next;
};
return {choice: choice, state: state, technologies: technologies, row_minerals: (game, player) => { return player.get_mineral_row_cost(); },
	policy: policy, reopen: reopen, initialize: initialize, discovery: discovery, sync: sync, undo: undo, retire: retire, find: find};
