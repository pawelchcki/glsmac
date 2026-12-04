const operations = #include('../../../../game/probe_operations');
const missions = ['Infiltrate Datalinks', 'Procure Research Data', 'Activate Sabotage Virus',
	'Drain Energy Reserves', 'Incite Drone Riots', 'Assassinate Prominent Researchers'];
return {
	init: (p) => {
		this.active = false; this.generation = 0; this.selected = 0;
		const data = p.create(' ', 660, 322, (body, finish) => { this.body = body; this.finish = finish; });
		this.header = data.header_text;
		this.ack = () => {
			if (this.stage == 'mission') {
				if (this.selected == 2 && this.sabotage != null) { this.finish('sabotage'); return; }
				if (this.selected != 1 || this.tech < 0) { return; }
			}
			if (this.stage == 'scope' && this.selected != 1) { return; }
			if (this.stage == 'target' && this.selected != #sizeof(this.sabotage.facilities)) {
				if (this.selected == #sizeof(this.rows) - 1) { this.finish('close'); }
				return;
			}
			if (this.stage == 'security' && this.selected == 0) { this.finish('close'); return; }
			this.finish(this.stage == 'loss' ? 'close' : this.stage);
		};
		data.on_keydown = (e) => {
			if (!this.active || e.modifiers != {}) { return false; }
			if (e.code == 'ENTER') { this.ack(); return true; }
			if (e.code == 'ESCAPE') {
				if (this.stage == 'mission' || this.stage == 'scope' || this.stage == 'target' || this.stage == 'security') { this.finish('close'); }
				return true;
			}
			if (#sizeof(this.rows) > 0) {
				if (e.code == 'UP' && this.selected > 0) { this.select(this.selected - 1); return true; }
				if (e.code == 'DOWN' && this.selected + 1 < #sizeof(this.rows)) { this.select(this.selected + 1); return true; }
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
			if (e.name == 'probe_operations' && e.success == true && e.data.action == 'compromised' && state == null) {
				for (unit of p.game.get_um().get_units_of_type('ScoutPatrol')) {
					if (unit.owner == p.game.get_player().id && unit.needs_orders()) { p.game.select_unit(unit); break; }
				}
			}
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
		this.body.clear(); this.rows = []; this.stage = state.stage; this.sabotage = state.sabotage; this.tech = state.tech; this.selected = 0;
		this.header.text = state.stage == 'acquisition' ? 'We Have Acquired Technology' : 'Operations Director';
		const lines = []; let choices = [];
		switch (state.stage) {
			case 'mission': { lines :+ 'Linked to ' + state.city + ' network'; lines :+ 'Instructions?'; choices = missions; break; }
			case 'scope': {
				lines :+ 'Do you require a targetted virus, or will widespread sabotage be sufficient?';
				choices = ['Just stir things up in there   (100%, 50%)','Have a specific target in mind   (50%, 0%)']; break;
			}
			case 'target': {
				lines :+ 'Team has entered the compound. Select a target.';
				choices = #clone(state.sabotage.facilities);
				choices :+ (state.sabotage.production + ' (Production)'); choices :+ 'Attempt to abort mission'; break;
			}
			case 'security': {
				lines :+ state.sabotage.faction + ' headquarters'; lines :+ 'High security interlocks detected.';
				choices = ['Abort mission','Proceed to viral activation   (0%, -50%)']; break;
			}
			case 'compromised': { lines :+ 'Probe team has been compromised.'; lines :+ 'The team will be eliminated.'; break; }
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
		if (#sizeof(choices) > 0) {
			let i = 0;
			for (label of choices) {
				const index = i + 0;
				const row = this.body.button({class:'popup-choice', text:label, left:4, right:4, top:142 + index * 22, height:20, textalign:'left'});
				row.on('click', () => { if (this.active && this.generation == generation) { this.select(index); } return true; });
				this.rows :+ row; i++;
			}
			this.select(0); footer = 148 + #sizeof(choices) * 22;
		}
		if (state.stage == 'mission') {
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
