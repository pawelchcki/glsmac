const commands = #include('../../../../game/event/edit_scenario');
const special = ['No native life: fungus, mind worms, Planet, etc.', 'No Colony Pods can be built.', 'No terraforming (raising/lowering terrain).',
	'No technological advances.', 'No technology trading.', 'No Secret Projects can be built.', 'Unity Pods never produce Artifacts.',
	'Unity Pods never produce Monoliths.', 'Unity Pods never produce resources.', 'Unity Pods never produce vehicles.', 'Unity Pods never produce tech.',
	'Force current difficulty level.', 'Force player to play current faction.', 'No Planetary Council', 'No Social Engineering'];
const victory = ['Objective units must reach friendly objective base.', 'Objective units must reach friendly HQ base.', 'All artifacts are objective units.',
	'Secret projects count as objectives.', 'All bases count as objectives.', 'All terrain enhancements count as objectives.', 'Base facilities as objectives.',
	'Each square of territory counts as objective.', 'Each energy credit counts as objective.', 'Each population unit counts as objective.',
	'Each technology counts as objective.', 'Solo Mission: only human player victory/defeat.', 'Highest Alpha Centauri Score wins.'];
const parameters = ['Objectives Required for Victory:', 'Objectives for Sudden Death Victory:', 'Points for Each Objective Achieved:',
	'Bonus Points for Achieving Victory:', 'Starting Year of Time Frame:', 'Final Year of Scenario:', 'Current Sunspot Turns-to-go:'];
const movies = ['Clinical Immortality','The Ascent to Transcendence','The Ascetic Virtues','The Bulk Matter Transmitter',
	'The Citizens\' Defense Force','The Cloning Vats','The Command Nexus','The Cyborg Factory','The Dream Twister','The Empath Guild',
	'The Human Genome Project','The Hunter-Seeker Algorithm','The Living Refinery','The Longevity Vaccine','The Maritime Control Center',
	'The Merchant Exchange','The Nano Factory','The Network Backbone','The Neural Amplifier','The Pholus Mutagen','The Planetary Datalinks',
	'The Planetary Transit System','The Self-Aware Colony','The Singularity Inductor','The Space Elevator','The Supercollider',
	'The Telepathic Matrix','The Theory of Everything','The Universal Translator','The Virtual World','The Voice of Planet',
	'The Weather Paradigm','The Xenoempathy Dome'];
return (menu,p) => {
	const game = menu.game;
	if (game == null) { return; }
	const form = (data,action) => {
		const popup = p.modules.popup; popup.set('scenario_form',data);
		popup.show('scenario_form',(answer) => { if (#typeof(answer) == 'Object') { action(answer); } });
	};
	const edit = (kind,player) => {
		const d = {kind:kind,turn:game.get_turn(),player:player};
		const before = commands.read(game,d); d.before = kind == 'parameters' ? #clone(before) : before + 0;
		let data = null;
		switch (kind) {
			case 'custom': { data = {title:'Edit Custom Rules',mode:'checks',labels:['Blind Research','Do or Die','Classic city Governor priorities','Allow Cooperative Victory'],mask:before}; break; }
			case 'rules': { data = {title:'Special Scenario Rules',mode:'checks',labels:special,mask:before}; break; }
			case 'victory': { data = {title:'Scenario Victory Conditions',mode:'checks',labels:victory,mask:before}; break; }
			case 'parameters': { data = {title:'Scenario Parameters',mode:'fields',labels:parameters,values:before}; break; }
			case 'energy': { data = {title:'Set Energy Reserves',mode:'fields',labels:[game.get_player(player).get_faction().identity[2]],values:[before]}; break; }
			case 'year': { data = {title:'Set Mission Year',mode:'fields',labels:['Mission Year'],values:[before]}; break; }
		}
		form(data,(answer) => {
			if (data.mode == 'checks') { d.after = answer.mask; } else { d.after = kind == 'parameters' ? answer.values : answer.values[0]; }
			if (d.after != d.before) { game.event('edit_scenario',d); }
		});
	};
	const save = (name,replace,map) => {
		try { if (map) { game.save_editor_map(name,replace); } else { game.save_scenario(name,replace); } }
		catch { : (err) => { p.process_message(err.reason); } }
	};
	const file = (writing,map) => {
		const names = map ? game.editor_maps() : game.list_scenarios();
		const noun = map ? 'Map' : 'Scenario'; const ext = map ? '.MP' : '.SC';
		if (writing) {
			form({mode:'fields',title:'Save ' + noun,labels:['Filename'],values:[noun + ext],allow_text:true},(answer) => {
				const name = answer.values[0]; const full = #uppercase(name);
				let exists = false; for (stored of names) { if (#uppercase(stored) == full || #uppercase(stored) == full + ext) { exists = true; } }
				if (exists) { form({mode:'list',title:'Replace existing ' + noun + '?',labels:['No','Yes']},(choice) => { if (choice.selected == 1) { save(name,true,map); } }); }
				else { save(name,false,map); }
			});
		} else {
			if (#sizeof(names) == 0) { p.process_message('No files found.'); return; }
			form({mode:'list',title:'Load ' + noun,labels:names},(answer) => {
				try { p.set_editor_on_start(true); if (map) { p.glsmac.load_editor_map(names[answer.selected]); } else { p.glsmac.load_scenario(names[answer.selected]); } }
				catch { : (err) => { p.set_editor_on_start(false); p.process_message(err.reason); } }
			});
		}
	};
	const create_unit = (tile) => {
		const designs = [
			['ColonyPod','Colony Pod'],['Formers','Formers'],['ScoutPatrol','Scout Patrol'],['TransportFoil','Transport Foil'],
			['SeaFormers','*Sea Formers'],['SupplyCrawler','Supply Crawler'],['ProbeTeam','Probe Team'],['AlienArtifact','Alien Artifact'],
			['MindWorms','Mind Worms'],['IsleOfTheDeep','Isle of the Deep'],['LocustsOfChiron','Locusts of Chiron'],['UnityRover','Unity Rover'],
			['UnityScoutChopper','Unity Scout Chopper'],['UnityFoil','Unity Foil'],['SynthmetalSentinels','Synthmetal Sentinels'],['ScoutRover','Scout Rover']
		];
		const names = []; for (design of designs) { names :+ (design[1] + ''); }
		const players = [null]; const factions = ['Aliens']; let current = 0;
		for (player of game.get_players()) {
			if (player.id == game.get_player().id) { current = #sizeof(players); }
			players :+ player; factions :+ (player.get_faction().identity[2] + '');
		}
		const draft = {design:0,owner:current,morale:2}; const turn = game.get_turn();
		const popup = p.modules.popup; let show = null;
		show = () => {
			popup.set('scenario_form',{mode:'list',title:'Create Unit',labels:names,selected:draft.design,actions:['All','Player','Morale']});
			popup.show('scenario_form',(answer) => {
				if (#typeof(answer) != 'Object' || !menu.scenario_editor_enabled() || game.get_turn() != turn) { return; }
				draft.design = answer.selected;
				if (answer.action == 'All') { draft.design = 0; show(); return; }
				if (answer.action == 'Player' || answer.action == 'Morale') {
					const owner = answer.action == 'Player';
					popup.set('scenario_form',{mode:'list',title:owner ? 'Select a Faction' : 'Unit Morale',labels:owner ? factions : game.um.get_moraleset('STANDARD'),selected:owner ? draft.owner : draft.morale});
					popup.show('scenario_form',(choice) => {
						if (#typeof(choice) == 'Object') { if (owner) { draft.owner = choice.selected; } else { draft.morale = choice.selected; } }
						show();
					});
					return;
				}
				const type = designs[draft.design][0]; const owner = players[draft.owner];
				if (!game.um.has_unit_definition(type)) { p.process_message('This design is unavailable.'); return; }
				if (owner == null && type != 'MindWorms') { p.process_message('Aliens require a native life design.'); return; }
				const base = tile.get_base();
				const data = {type:type,morale:draft.morale,health:1.0,select:true}; data.owner = owner; data.tile = tile;
				if (base != null && base.get_owner() == owner) { data.home = base.id + 0; }
				game.event('spawn_unit',data);
			});
		};
		show();
	};
	const actions = {
		create:() => {
			let tile = menu.selected_tile;
			if (tile == null && menu.selected_unit_id != null && game.um.has_unit(menu.selected_unit_id)) { tile = game.um.get_unit(menu.selected_unit_id).get_tile(); }
			if (tile != null) { create_unit(tile); }
		},
		energy:() => {
			const labels = []; const ids = []; for (player of game.get_players()) { ids :+ (player.id + 0); labels :+ (player.get_faction().identity[2] + ''); }
			form({mode:'list',title:'Select a Faction',labels:labels},(answer) => { edit('energy',ids[answer.selected]); });
		},
		year:() => { edit('year',0); },
		movie:() => { form({mode:'list',title:'Select Secret Project Movie',labels:movies},(answer) => { p.process_message('Movie playback is unavailable.'); }); },
		custom:() => { edit('custom',0); }, rules:() => { edit('rules',0); }, victory:() => { edit('victory',0); },
		parameters:() => { edit('parameters',0); }, load:() => { file(false,false); }, save:() => { file(true,false); },
	};
	const slots = ['','','create','','','','','','energy','year','','','','','movie','','','','','','custom','rules','parameters','victory','','','load','save'];
	menu.edit_scenario_parameters = actions.parameters;
	for (header of menu.headers) {
		for (entry of header.entries) {
			if (header.source == 'EDITOR' && (entry.source_index == 0 || entry.source_index == 1)) {
				const writing = entry.source_index == 0;
				entry.open = () => { if (menu.scenario_editor_enabled()) { file(writing,true); } };
				entry.planet_edit = true;
			}
			if (header.source == 'SCENARIO' && #is_defined(entry.source_index)) {
				const command = slots[entry.source_index];
				if (#typeof(command) == 'String' && command != '') {
					entry.open = () => { if (menu.scenario_editor_enabled()) { actions[command](); } };
					entry.planet_edit = true;
				}
			}
		}
	}
	#include('../shortcuts')(p,menu.menus.left_menu.el,(key) => {
		if (!menu.scenario_editor_enabled() || p.modules.popup.is_shown()) { return false; }
		if (key.code == 'F8' && key.modifiers == {shift:true}) { actions.movie(); return true; }
		if (key.code == 'F1' && key.modifiers == {shift:true}) { actions.create(); return true; }
		if (key.code == 'F1' && key.modifiers == {ctrl:true,shift:true}) { return menu.unit_logistics('edit_unit_home'); }
		return false;
	});
};
