// Stock-equivalent inputs shared by ordinary solo and Hotseat startup.
return (f, economy, starting_sites) => {
	const game = f.game;
	const sources = #include('./_natural_first_city_sources_fixture')({text_profile:'stock'});
	if (#is_defined(starting_sites)) { sources.starting_sites = starting_sites; }
	if (economy == true) {
		const lines = #split(sources.sources['morgan.txt'],'\n'); lines[3] = 'Economics,Free Market,nil';
		let text = ''; for (line of lines) { text += line + '\n'; } sources.sources['morgan.txt'] = text; sources.reload();
	}
	const source = #include('./_startup_unit_rules_fixture').source;
	let with_speeder = '';
	for (line of #split(source,'\n')) {
		if (line == '#WEAPONS') { with_speeder += 'Speeder,M1,Rover,M1,Rover,M1,Rover,M1,2,0,0,0,2,1,Mobile\n'; }
		if (economy == true && line == '#REACTORS') { with_speeder += 'Synthmetal Armor,Synthmetal,2,0,2,Indust\n'; }
		with_speeder += line + '\n';
	}
	sources.unit_document = test.parse_smac_text(with_speeder,'rules');
	const definitions = [];
	const tokens = ['Biogen','Indust','InfNet','Physic','Psych','Mobile','Ecology'];
	for (let id = 0; id < 89; id++) {
		const token = id < 7 ? tokens[id] : (id == 43 ? 'DocLoy' : 'Tech' + #to_string(id));
		definitions :+ {id:id + 0,token:token + '',name:token + '',prerequisites:[(0-1),(0-1)],weights:[1,1,1,1]};
	}
	if (economy == true) {
		for (entry of [[0,'Biogenetics'],[1,'Industrial Base'],[2,'Information Networks'],[3,'Applied Physics'],[4,'Social Psych'],
			[5,'Doctrine: Mobility'],[6,'Centauri Ecology'],[32,'Planetary Networks'],[43,'Doctrine: Loyalty'],[45,'Industrial Economics'],[48,'Secrets of the Human Brain'],[78,'Progenitor Psych']]) {
			const id = entry[0]; definitions[id].name = entry[1] + '';
		}
		definitions[32].prerequisites = [2,(0-1)]; definitions[45].prerequisites = [1,(0-1)]; definitions[48].prerequisites = [0,4];
		const doc = sources.unit_document;
		game.set('workshop_rules',{chassis:doc.rows('CHASSIS'),weapon:doc.rows('WEAPONS'),armor:doc.rows('DEFENSES'),reactor:doc.rows('REACTORS')});
		game.on('configure',(e) => {
			game.event('define_base_facility',{id:'NETWORK_NODE',def:{name:'Network Node',description:'Computing facility',cost:80,cost_rows:8,
				maintenance:1,grants:['UNIVERSITY'],render:{type:'sprite',file:'synthetic.pcx',x:0,y:0,w:1,h:1}}});
		});
		game.set('research_rules',{rate:100,profiles:#include('../default/game/research_policy').profiles(sources.glsmac)});
		#include('../default/game/research').configure(game);
		#include('../default/game/computer_land_orders').configure(game);
		#include('../default/game/event/computer_social_policy').configure(game);
	}
	#include('./_natural_startup_mechanics')(f,sources);
	game.set('energy_rules',{starting_credits:10}); game.set('technology_rules',definitions);
	game.on('create_world',(e) => {
		game.event('initialize_technologies',{rows:#include('../default/game/technology_rules').plan(definitions,game.get_players())});
	});
	#include('../default/game/computer_production').configure(game);
	#include('../default/game/energy_income').configure(game);
};
