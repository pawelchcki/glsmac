const operations = #include('../../../../game/probe_operations');
const missions = ['Infiltrate Datalinks', 'Procure Research Data', 'Activate Sabotage Virus',
	'Drain Energy Reserves', 'Incite Drone Riots', 'Assassinate Prominent Researchers'];
return {
	init: (p) => {
		this.active = false; this.generation = 0; this.selected = 0;
		const data = p.create(' ', 660, 322, (body, finish) => { this.body = body; this.finish = finish; });
		this.header = data.header_text;
		this.ack = () => {
			if (this.stage == 'mission' && this.selected != 1) { return; }
			this.finish(this.stage == 'loss' ? 'close' : this.stage);
		};
		data.on_keydown = (e) => {
			if (!this.active || e.modifiers != {}) { return false; }
			if (e.code == 'ENTER') { this.ack(); return true; }
			if (e.code == 'ESCAPE') {
				if (this.stage == 'mission') { this.finish('close'); }
				return true;
			}
			if (this.stage == 'mission') {
				if (e.code == 'UP' && this.selected > 0) { this.select(this.selected - 1); return true; }
				if (e.code == 'DOWN' && this.selected < 5) { this.select(this.selected + 1); return true; }
			}
			return false;
		};
		return data;
	},
	select: (choice) => {
		this.selected = choice; let i = 0;
		for (row of this.rows) { row.border = i == choice ? 'rgb(120,164,212),2' : 'transparent,2'; i++; }
	},
	attach: (p, manager) => {
		const window = manager.popups.probe_operations.el;
		window.listen(p.game, 'event_result', (e) => {
			if (e.name != 'probe_operations' && e.name != 'complete_turn') { return; }
			const state = operations.pending(p.game);
			if (state == null || (manager.is_shown() && manager.popup.id == 'probe_operations')) { return; }
			manager.set('probe_operations', state);
			manager.show('probe_operations', (action) => {
				if (#typeof(action) == 'String') {
					p.game.event('probe_operations',{action:action, turn:state.turn + 0, unit_id:state.unit_id + 0, base_id:state.base_id + 0});
				}
			});
		});
	},
	set: (state) => {
		this.generation = this.generation + 1; const generation = this.generation + 0;
		this.body.clear(); this.rows = []; this.stage = state.stage;
		this.header.text = state.stage == 'acquisition' ? 'We Have Acquired Technology' : 'Operations Director';
		const lines = [];
		switch (state.stage) {
			case 'mission': { lines :+ 'Linked to ' + state.city + ' network'; break; }
			case 'extraction': { lines :+ 'Files extracted from ' + state.city; lines :+ state.name; break; }
			case 'acquisition': { lines :+ state.name; break; }
			case 'loss': { lines :+ 'Mission success'; lines :+ 'Team lost'; break; }
			case 'download': { lines :+ 'The Hive Probe Team has downloaded our files on'; lines :+ state.name + '!'; break; }
		}
		let y = 12;
		for (line of lines) {
			this.body.text({class:'game-popup-text',left:20,top:y,text:line}); y += 22;
		}
		let footer = 152;
		if (state.stage == 'mission') {
			let i = 0;
			for (label of missions) {
				const index = i + 0;
				const row = this.body.button({class:'popup-choice', text:label, left:4, right:4, top:142 + index * 22, height:20, textalign:'left'});
				row.on('click', () => { if (this.active && this.generation == generation) { this.select(index); } return true; });
				this.rows :+ row; i++;
			}
			this.select(0); footer = 282;
			this.body.button({class:'game-popup-button',text:'Cancel',left:332,right:4,top:footer}).on('click', () => {
				if (this.active && this.generation == generation) { this.finish('close'); } return true;
			});
		}
		this.body.button({class:'game-popup-button',text:'OK',top:footer,left:4,right:state.stage == 'mission' ? 332 : 4}).on('click', () => {
			if (this.active && this.generation == generation) { this.ack(); } return true;
		});
	},
	on_show: () => { this.active = true; },
	on_hide: () => { this.active = false; },
};
