return (p) => {
	const owner = p.modules.menu.menus.left_menu.el;
	const popup = p.modules.popup; const game = p.game;
	let pending = []; let active = false; let facility_popups = true; const archives = {};
	const message = (e) => {
		let notice = (e.governor == true ? 'Governor of ' : '') + e.base_name + ' builds ' + e.name + '.';
		if (e.waiting > 0) { notice += ' ' + #to_string(e.waiting) + (e.waiting == 1 ? ' item left' : ' items left') + ' in production queue.'; }
		return notice;
	};
	let open = null;
	const finish = () => {
		popup.clear(); active = false;
		if (#sizeof(pending) > 0) { const next = pending[0]; const tail = []; for (let i = 1; i < #sizeof(pending); i++) { const item = pending[i]; tail :+ item; } pending = tail; open(next); }
	};
	const page = (id,title,message,rows,buttons) => {
		const model = {id:id,title:title,message:message,rows:rows,buttons:buttons}; model.escape = buttons[0].run;
		popup.set('commlink',model); popup.show('commlink');
	};
	open = (event) => {
		active = true;
		const player = game.get_player(event.player_id); const ascent = event.city_item == 'ASCENT_TO_TRANSCENDENCE';
		if (!event.project) {
			const zoom = () => {
				finish(); if (active) { return; }
				for (base of game.get_bm().get_bases()) {
					if (base.id == event.base_id && base.get_owner().id == game.get_player().id) {
						game.select_base(base);
						popup.set('base_screen',{base:base}); popup.show('base_screen'); break;
					}
				}
			};
			const acknowledge = (index) => {
				if (index != 0) { finish(); return; }
				if (#is_defined(archives[event.facility])) { zoom(); return; }
				archives[event.facility] = true;
				const back = () => { page('facility_archives','Archives','Base Facilities',[],[{label:'Close',run:zoom}]); };
				page('facility_article','Archives',event.name,['Base Facilities'],[{label:'Back',run:back}]);
			};
			page('facility_complete','OPERATIONS DIRECTOR',message(event),['Zoom to Base Control','Proceed'],[{label:'OK',run:acknowledge},{label:'Don\'t Show As Popup',run:() => { facility_popups = false; finish(); }}]);
			return;
		}
		const score = (index) => {
			if (#is_defined(p.modules.endgame)) { finish(); p.modules.endgame.open('transcendence',{}); return; }
			const tally = #include('../../../game/transcendence').score(game,player);
			page('transcendence_score','ALPHA CENTAURI SCORE',player.get_faction().name,[
				'Population    +' + #to_string(tally.population),'Technology    +' + #to_string(tally.technology),
				'Secret Projects    +' + #to_string(tally.projects),'Objectives Achieved    +' + #to_string(tally.objectives),
				'Native Life Forms    ' + #to_string(tally.life),'Alpha Centauri Score    ' + #to_string(tally.total)],
				[{label:'Close',run:finish}]);
		};
		const credits = (index) => { page('transcendence_credits','TRANSCENDENCE','Alpha Centauri',[],[{label:'Continue',run:score}]); };
		const memorial = (index) => { page('project_memorial','Faction Memorial',event.name,[],[{label:'Close',run:ascent ? credits : finish}]); };
		const chronicle = (index) => { page('project_chronicle','Memorial Chronicle','MY ' + #to_string(event.year) + '    ' + event.name,[],[{label:'Back',run:memorial}]); };
		const article = (index) => {
			const buttons = [{label:'Back',run:chronicle}];
			if (event.city_item == 'VOICE_OF_PLANET') {
				buttons :+ {label:'Ascent to Transcendence',run:(j) => {
					page('ascent_link','Datalinks','Ascent to Transcendence',['Secret Projects'],[{label:'Back',run:article}]);
				}};
			}
			page('completed_project','Datalinks',event.name,['Secret Projects'],buttons);
		};
		const built = (index) => {
			page('project_complete','OPERATIONS DIRECTOR',event.base_name + ' builds ' + event.name + '.',[],
				[{label:'OK',run:article}]);
		};
		if (ascent) { page('voice_operational','OPERATIONS DIRECTOR','Voice of Planet is operational.',[],[{label:'OK',run:built}]); }
		else { built(0); }
	};
	owner.listen(game,'city_production_built',(e) => {
		if (e.player_id != game.get_player().id && !e.project) { return; }
		p.process_message(message(e));
		if (e.project || (facility_popups && (!#is_defined(p.modules.preferences) || p.modules.preferences.enabled('STOP FOR NEW FACILITIES BUILT.')) && #typeof(e.facility) == 'String' && e.facility != '')) { if (active) { pending :+ e; } else { open(e); } }
	});
};
