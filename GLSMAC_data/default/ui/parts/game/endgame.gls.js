return (p) => {
	const game = p.game; const manager = p.modules.popup; const menu = p.modules.menu;
	let active = null; let snapshot = null; let entered = false;
	const label = (body,text,x,y) => { return body.text({class:'game-popup-text',left:x,top:y,text:text}); };
	const button = (body,text,x,y,width,act) => {
		const page = active;
		const node = body.button({class:'game-popup-button',left:x,top:y,width:width,height:21,text:text});
		node.on('click',() => { if (active == page && manager.popup != null && manager.popup.id == 'endgame') { act(); } return true; });
		return node;
	};
	const show = (id,width,height,draw,accept,escape,move) => {
		const model = {id:id,width:width,height:height,draw:draw,accept:accept,escape:escape,move:move};
		active = id;
		manager.set('endgame',model); manager.show('endgame');
	};
	const close = () => { active = null; manager.clear(); };
	const noop = () => {};
	const notice = (id,title,message,control,next) => {
		show(id,650,230,(body) => {
			label(body,title,14,12); label(body,message,14,85); button(body,control,8,198,634,next);
		},next,next,noop);
	};
	const choose = (id,title,prompt,choices,confirm,cancel) => {
		let selected = 0; const controls = [];
		const select = (i) => { selected = i; for (let j = 0; j < #sizeof(controls); j++) { controls[j].active = j == i; } };
		const accept = () => { confirm(selected); };
		show(id,490,138,(body) => {
			label(body,title,10,5); label(body,prompt,8,32);
			let i = 0;
			for (choice of choices) {
				const index = i; controls :+ button(body,choice,6,60 + 22 * i,477,() => { select(index); }); i++;
			}
			select(0); button(body,'OK',6,113,477,accept);
		},accept,cancel,(step) => { select((selected + #sizeof(controls) + step) % #sizeof(controls)); });
	};
	const leave = () => { close(); p.glsmac.reset(); };
	const game_over = () => {
		choose('game_over','Game Over, Man!','Further score will not be entered.',
			['Good! I am done.','Wait, let me play a few more turns.'],(choice) => {
				if (choice == 0) { leave(); }
				else { close(); game.event('victory_continue',{turn:game.victory.view().turn}); }
			},leave);
	};

	const replay = () => {
		const current = #include('../../../game/replay').frame(game);
		let history = game.get('replay_history');
		if (#typeof(history) != 'Array') { history = []; }
		// Copy the list before appending the current frame to the presentation.
		const frames = []; for (frame of history) { if (frame.year < current.year) { frames :+ frame; } }
		frames :+ current;
		const next = snapshot.record.ending == 'retirement' ? leave : game_over;
		show('replay',800,600,(body) => {
			const title = label(body,'',350,7);
			const map = body.panel({class:'game-popup-block',left:148,top:54,width:492,height:460});
			map.widget({type:'minimap',left:0,right:0,top:0,bottom:0});
			const markers = map.panel({left:0,top:0,right:0,bottom:0});
			const tm = game.get_tm(); const width = tm.get_map_width(); const height = tm.get_map_height();
			let index = 0; let year = frames[0].year + 0;
			const draw = () => {
				if (index + 1 < #sizeof(frames) && frames[index + 1].year <= year) { index++; }
				const frame = frames[index]; title.text = 'Replay: ' + #to_string(year);
				markers.clear();
				for (city of frame.cities) {
					const color = game.get_player(city.owner).get_faction().text_color;
					const channel = (v) => { return #to_string(#round(v * 255.0)); };
					const paint = 'rgb(' + channel(color.r) + ',' + channel(color.g) + ',' + channel(color.b) + ')';
					markers.panel({left:city.x * 482 / width,top:city.y * 450 / height,width:8,height:8,background:paint});
				}
			};
			draw();
			if (year < current.year) {
				markers.timer(250,() => {
					if (active != 'replay') { return false; }
					year++; draw(); return year < current.year;
				});
			}
			button(body,'Close',3,577,794,next);
		},next,next,noop);
	};

	const rating = (record) => { return record.rating >= 0 ? #to_string(record.rating) + '%' : '—'; };
	const board = () => {
		const records = game.hall_of_fame.list();
		let faction = snapshot.record.faction; let category = 'score';
		show('highest_score',758,590,(body) => {
			label(body,'Highest Score',310,5);
			const content = body.panel({left:8,right:8,top:220,bottom:45});
			const populate = () => {
				content.clear();
				label(content,'Top 5 Scores',14,4); label(content,'World Map',302,4); label(content,'Score Analysis',570,4);
				const entries = #js_call('game/score','rank',{records:records,faction:faction,category:category});
				let i = 0;
				for (record of entries) {
					label(content,record.leader,8,31 + i * 58); label(content,record.people + '  ' + rating(record) + '  M.Y.' + #to_string(record.year),8,52 + i * 58);
					i++;
				}
				if (#sizeof(entries) > 0) {
					const r = entries[0]; const lines = [
						'Secret Projects   ' + #to_string(r.projects),'Technologies   ' + #to_string(r.technologies),
						'Energy Reserves   ' + #to_string(r.energy),'Population   ' + #to_string(r.population),
						'Difficulty   ' + r.difficulty,'Alpha Centauri Score   ' + #to_string(r.score),'Alpha Centauri Rating   ' + rating(r)];
					i = 0; for (text of lines) { label(content,text,516,34 + i * 22); i++; }
					if (r.faction == snapshot.record.faction && r.year == snapshot.record.year && r.score == snapshot.record.score) {
						content.widget({type:'minimap',left:265,top:33,width:240,height:125});
					}
				}
			};
			const categories = [['score','Score'],['technologies','Technologies'],['energy','Energy'],['population','Population'],
				['conquest','Fastest Conquest'],['transcendence','Fastest Ascent']];
			let i = 0;
			for (entry of categories) {
				const key = entry[0] + '';
				button(body,entry[1],5 + i * 125,52,124,() => { category = key; populate(); }); i++;
			}
			i = 0; const stride = 740 / #sizeof(game.get_players());
			for (player of game.get_players()) {
				const f = player.get_faction(); const key = f.id + '';
				button(body,f.identity[2],6 + i * stride,138,stride - 1,() => { faction = key; populate(); }); i++;
			}
			populate(); button(body,'Close',526,555,218,replay);
		},replay,replay,noop);
	};
	const archives = () => {
		const record = snapshot.record;
		show('archives',758,590,(body) => {
			label(body,'Welcome to the Planetary Archives',18,18);
			label(body,'Following your retirement, the people collect your most',18,292);
			label(body,'memorable writings into a holobook of wisdom entitled:',18,314);
			if (record.ending == 'retirement' && record.faction == 'GAIANS') {
				label(body,record.leader + '\'s Big Book of Recycling Tanks Humor',18,478);
			}
			label(body,'Alpha Centauri Rating: ' + rating(record),318,555);
			button(body,'Close',627,554,120,board);
		},board,board,noop);
	};

	const score = (details) => {
		close();
		const r = snapshot.record; const scenario = r.ending == 'scenario_defeat' || r.ending == 'scenario_victory';
		const report = p.modules.score;
		report.display(snapshot.adjective,r.year,snapshot.rows);
		if (scenario || r.ending == 'defeat') { label(report.breakdown,r.ending != 'scenario_victory' ? 'Defeat!' : 'Victory!',5,77); }
		if (details.cheated == true) { label(report.breakdown,'Cheated!',252,405); }
		manager.show('score',(result) => {
			if (scenario) { replay(); return; }
			if (!entered && details.cheated != true && details.continued != true) { game.hall_of_fame.record(r); entered = true; }
			archives();
		});
	};
	const open = (kind,details) => {
		if (!#is_defined(details)) { details = {}; }
		snapshot = #include('../../../game/score')(game,kind,details); entered = false;
		if (kind == 'economic') {
			const credits = () => { notice('credits','Alpha Centauri','Credits','Continue',() => { score(details); }); };
			const page = () => { notice('epilogue_page','Epilogue','The Book of Planet','Continue',credits); };
			const epilogue = () => { notice('epilogue','Epilogue','The Book of Planet, M.Y. ' + #to_string(snapshot.record.year),'OK',page); };
			const memorial = () => { notice('memorial','Faction Memorial',snapshot.record.people,'Close',epilogue); };
			notice('chronicle','Memorial Chronicle','Economic Victory, M.Y. ' + #to_string(snapshot.record.year),'Back',memorial);
		} else { score(details); }
	};
	const resign = () => {
		if (manager.is_shown()) { return false; }
		const cancel = () => { close(); menu.open('left_menu'); };
		choose('resign','Sid Meier\'s Alpha Centauri','Are you ready to retire?',
			['Sorry, I\'m afraid I can\'t do that.','Yes, open the pod bay doors!'],
			(choice) => { if (choice == 1) { open('retirement',{continued:game.victory.view().continued}); } else { cancel(); } },cancel);
		return true;
	};
	return {open:open,resign:resign};
};
