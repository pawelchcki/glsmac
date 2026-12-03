// Article identity is (category, source row). The same article in the
// combined library and its own category therefore shares one history entry.
const categories = ['Basic Concepts', 'Advanced Concepts', 'All Categories', 'Basic Unit Types',
	'Chassis Types', 'Reactor Types', 'Weapons and Modules', 'Armor Types', 'Special Abilities',
	'Terraforming', 'Base Facilities', 'Secret Projects', 'Society Models', 'Society Effects',
	'Tech Advances', 'Faction Profiles'];
const catalog = (document, technologies, players) => {
	const indexes = []; const articles = {};
	for (category of categories) { indexes :+ {}; }
	const add = (category, id, name, summary) => {
		const title = #trim(name);
		if (title == '' || (title == 'None' && category != 12) || title == 'Disable') { return; }
		const key = category * 10000 + id;
		const address = #to_string(key);
		if (#is_defined(articles[address])) { throw Error('Duplicate Datalinks article'); }
		const article = {category: category + 0, id: id + 0, key: key, title: title, links: [], prerequisites: [], dependents: [], summary: #is_defined(summary) ? summary : ''};
		articles[address] = article;
		let sort_title = #uppercase(title);
		if ((sort_title + '')[0::4] == 'THE ') { sort_title = (sort_title + '')[4::]; }
		const unique = sort_title + '|' + address;
		// Categories in the lower right keep their source order.
		const own_key = category == 12 || category == 13 || category == 15 ? #to_string(10000 + id) : unique;
		indexes[category][own_key] = key;
		indexes[2][unique] = key;
	};
	add(0, 2, 'Altitude', 'The elevation of a map square relative to sea level.');
	add(0, 34, 'Zone of Control', 'Hostile units can restrict movement through adjacent map squares.');
	add(1, 13, 'Bureaucracy', 'Managing an expanding faction can cause additional drones.');
	add(1, 4, 'Scoring', 'The score report records the accomplishments of your faction.');
	const available_blocks = {};
	for (block of document.ids()) { available_blocks[block] = true; }
	// Preserve disabled slots in source row numbering without showing them.
	for (spec of [['UNITS', 3, 1, 0], ['CHASSIS', 4, 0, 0], ['REACTORS', 5, 0, 1],
		['WEAPONS', 6, 0, 0], ['DEFENSES', 7, 0, 0], ['ABILITIES', 8, 0, 0],
		['TERRAIN', 9, 0, 0], ['FACILITIES', 10, 0, 1]]) {
		const section = spec[0] + '';
		if (#is_defined(available_blocks[section])) {
			const rows = document.rows(spec[0]);
			for (let index = spec[2]; index < #sizeof(rows); index++) {
				const row = rows[index]; const id = index - spec[2] + spec[3];
				let category = spec[1]; let name = row[0] + '';
				if (category == 10 && id >= 70) { category = 11; }
				if (category == 9 && #sizeof(row) > 5) { name = #include('terraforming_rules').format_order(row[5], name); }
				if (#sizeof(row) > 1) { add(category, id, name); }
			}
		}
	}
	let model_id = 0;
	for (model of ['Politics','Frontier','Police State','Democratic','Fundamentalist','Economics','Simple','Free Market','Planned','Green',
		'Values','Survival','Power','Knowledge','Wealth','Future Society','None','Cybernetic','Eudaimonic','Thought Control']) {
		add(12, model_id, model); model_id++;
	}
	let effect_id = 0;
	for (effect of ['Economy','Efficiency','Support','Morale','Police','Growth','Planet','Probe','Industry','Research']) {
		add(13, effect_id, effect); effect_id++;
	}
	for (entry of technologies) {
		if (entry.prerequisites[0] != (0 - 2) && entry.prerequisites[1] != (0 - 2)) { add(14, entry.id, entry.name); }
	}
	for (entry of technologies) {
		const key = 140000 + entry.id; const address = #to_string(key); const article = articles[address];
		if (#is_defined(article)) {
			for (id of entry.prerequisites) {
				const other_key = 140000 + id; const other_address = #to_string(other_key);
				const other = articles[other_address];
				if (id >= 0 && #is_defined(other) && other_key != key) {
					article.links :+ other_key; article.prerequisites :+ other_key;
					other.links :+ key; other.dependents :+ key;
				}
			}
		}
	}
	for (player of players) { add(15, player.id + 1, player.get_faction().name); }
	const lists = [];
	for (index of indexes) {
		const list = [];
		// Object keys have ordered-map iteration in GSE.
		for (address in index) { list :+ (index[address] + 0); }
		lists :+ list;
	}
	return {categories: categories, articles: articles, lists: lists};
};

const browse = (library, slots, initial) => {
	if (slots < 1) { throw Error('Datalinks requires a visible library row'); }
	const view = {category: 2, article: 34, history: [], top: 0, slots: slots};
	const open = (category, key, record) => {
		const address = #to_string(key); const article = library.articles[address];
		if (!#is_defined(article)) { return false; }
		if (category != 2 && article.category != category) { return false; }
		if (category != view.category) { view.top = 0; }
		view.category = category; view.article = key;
		if (record) { view.history :+ key; }
		const list = library.lists[category]; let index = 0;
		for (item of list) {
			if (item == key) {
				if (index < view.top) { view.top = index + 0; }
				if (index >= view.top + view.slots) { view.top = index - view.slots + 1; }
				break;
			}
			index++;
		}
		return true;
	};
	view.category_select = (category) => {
		if (category < 0 || category >= #sizeof(categories)) { return false; }
		const list = library.lists[category];
		if (#sizeof(list) == 0) { return false; }
		view.top = 0;
		return open(category, list[0], true);
	};
	view.select = (row) => {
		const list = library.lists[view.category]; const index = view.top + row;
		if (row < 0 || row >= view.slots || index >= #sizeof(list)) { return false; }
		return open(view.category, list[index], true);
	};
	view.link = (key) => {
		const address = #to_string(view.article);
		for (link of library.articles[address].links) {
			if (link == key) { const other = #to_string(key); return open(library.articles[other].category, key, true); }
		}
		return false;
	};
	view.back = () => {
		const size = #sizeof(view.history);
		if (size < 2) { return false; }
		const history = view.history; history:~;
		const last = size - 2; const key = view.history[last]; const address = #to_string(key);
		return open(library.articles[address].category, key, false);
	};
	view.scroll = (delta) => {
		const size = #sizeof(library.lists[view.category]); const top = view.top + delta;
		const limit = size > view.slots ? size - view.slots : 0;
		view.top = top < 0 ? 0 : (top > limit ? limit : top);
	};
	view.resize = (capacity) => { view.slots = capacity; view.scroll(0); };
	if (#is_defined(initial) && initial != null) {
		const address = #to_string(initial);
		if (!#is_defined(library.articles[address])) { throw Error('Unknown contextual Datalinks article'); }
		open(library.articles[address].category, initial, true);
	} else { open(2, 34, true); }
	view.top = 0;
	return view;
};
return {
	catalog: catalog, browse: browse,
	load: (glsmac, game) => { return catalog(glsmac.load_smac_text('alphax.txt', 'rules'),game.get('technology_rules'),game.get_players()); },
};
