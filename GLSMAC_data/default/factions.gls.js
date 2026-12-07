const factions = [
	['Gaians', 'gaians', {}],
	['Hive', 'hive', {}],
	['University', 'univ', {}],
	['Morganites', 'morgan', {}],
	['Spartans', 'spartans', {}],
	['Believers', 'believe', {}],
	['Peacekeepers', 'peace', {}],
	['Consciousness', 'cyborg', {}],
	['Pirates', 'pirates', {is_naval: true}],
	['Drones', 'drone', {}],
	['Angels', 'angels', {}],
	['Planetcult', 'fungboy', {}],
	['Caretakers', 'caretake', {is_progenitor: true}],
	['Usurpers', 'usurper', {is_progenitor: true}],
];

return {

	source_catalog: () => {
		const result = [];
		for (faction of factions) {
			result :+ {id: #uppercase(faction[0]), file: faction[1] + '', block: #uppercase(faction[1])};
		}
		return result;
	},

	configure: (fm, glsmac) => {
		let ratings = null;
		let starting = null;
		let identities = null;
		let economy = null;
		const units = {combat:{},morale:{},domains:{},pods:{},probes:{},crawlers:{},facilities:{},leader_genders:{}};
		if (#is_defined(glsmac)) {
			const catalog = [];
			for (faction of factions) { catalog :+ {id: #uppercase(faction[0]), file: faction[1] + '', block: #uppercase(faction[1])}; }
			ratings = {};
			const reader = #include('game/faction_ratings');
			for (entry of catalog) {
				const document = glsmac.load_smac_text(entry.file + '.txt','dialogs');
				ratings[entry.id] = reader.profile(document,entry.block);
				const rows = document.rows(entry.block); const bonuses = rows[1];
				if (#sizeof(rows[0]) > 6) { units.leader_genders[entry.id] = #uppercase(#trim(rows[0][6])); }
				let pods = 0; let probes = 0; const combat = []; const domains = []; const grants = []; let crawlers = 0;
				for (let i = 0; i + 1 < #sizeof(bonuses); i = i + 2) {
					if (#uppercase(#trim(bonuses[i])) == 'FACILITY') { grants :+ #to_int(#trim(bonuses[i+1])); }
					const kind = #uppercase(#trim(bonuses[i]));
					if (kind == 'MORALE') { units.morale[entry.id] = #to_int(#trim(bonuses[i+1])); }
					if (kind == 'UNIT') {
						if (#trim(bonuses[i+1]) == '0') { pods++; }
						if (#trim(bonuses[i+1]) == '1') { domains :+ 'Formers'; }
						if (#trim(bonuses[i+1]) == '4') { domains :+ 'SeaFormers'; }
						if (#trim(bonuses[i+1]) == '12') { domains :+ 'UnityScoutChopper'; }
						if (#trim(bonuses[i+1]) == '2') { domains :+ 'ScoutPatrol'; }
						if (#trim(bonuses[i+1]) == '5') { crawlers++; }
						if (#trim(bonuses[i+1]) == '6') { probes++; }
						const slot = #trim(bonuses[i+1]);
						let n = 0; try { n = #to_int(slot); } catch { : (err) => {} }
						if (n == 8 || n >= 23) { combat :+ n; }
					}
				}
				units.combat[entry.id] = combat; units.domains[entry.id] = domains; units.crawlers[entry.id] = crawlers; units.facilities[entry.id] = grants; units.pods[entry.id] = pods; units.probes[entry.id] = probes;
			}
			starting = #include('game/faction_starting_technologies').load(glsmac, catalog);
			identities = #include('game/faction_identity').load(glsmac, catalog);
			economy = #include('game/faction_economy').load(glsmac, catalog);
		}
		for (f of factions) {
			const definition = {
				name: f[0],
				colors: fm.import_colors(f[1] + '.pcx'),
				bases: {
					render: {
						type: 'sprite_grid',
						file: f[1] + '.pcx',
						grid_x: 1, grid_y: 1,
						cell_width: 100, cell_height: 75,
						cell_padding: 1,
					},
					names: fm.import_base_names(f[1] + '.txt'),
				},
			} + f[2];
			const id = #uppercase(f[0]);
			if (ratings != null) {
				const profile = ratings[id];
				definition.social_ratings = {growth: profile.base[6] + 0, industry: profile.base[9] + 0};
				definition.social_profile = profile;
			}
			if (starting != null) { definition.starting_technologies = starting[id]; }
			if (identities != null) { definition.identity = identities[id]; }
			if (economy != null) { definition.economy_bonuses = economy[id]; }
			fm.add(id, definition);
		}
		return units;
	},

};
