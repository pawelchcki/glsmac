const operations = #include('../../../../game/probe_operations');
return {
	init: (p) => {
		this.active = false; this.generation = 0; this.selected = 0;
		const data = p.create(' ', 660, 322, (body, finish) => { this.body = body; this.finish = finish; });
		this.header = data.header_text;
		this.ack = () => {
			if (#sizeof(this.options) > 0) {
				const action = this.options[this.selected].action;
				if (action != '') { this.finish(action); }
			} else { this.finish(this.stage == 'covert_result' || this.stage == 'loss' || this.stage == 'survived' || this.stage == 'duel_result' ? 'close' : this.stage); }
		};
		data.on_keydown = (e) => {
			if (!this.active || e.modifiers != {}) { return false; }
			if (e.code == 'ENTER') { this.ack(); return true; }
			if (e.code == 'ESCAPE') {
				if (#sizeof(this.options) > 0) { this.finish('close'); }
				return true;
			}
			if (#sizeof(this.options) > 0) {
				if (e.code == 'UP' && this.selected > 0) { this.select(this.selected - 1); return true; }
				if (e.code == 'DOWN' && this.selected + 1 < #sizeof(this.options)) { this.select(this.selected + 1); return true; }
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
		const window = #is_defined(manager.owner) ? manager.owner : manager.popups.probe_operations.el;
		window.listen(p.game, 'event_result', (e) => {
			if (e.name != 'probe_operations' && e.name != 'complete_turn') { return; }
			const state = operations.pending(p.game);
			if (e.name == 'probe_operations' && e.success == true && e.data.action == 'compromised' && state == null) {
				for (unit of p.game.get_um().get_units_of_type('ScoutPatrol')) {
					if (unit.owner == p.game.get_player().id && unit.needs_orders()) { p.game.select_unit(unit); break; }
				}
			}
			if (state == null || (manager.is_shown() && manager.popup.id == 'probe_operations')) { return; }
			const submit = (action) => {
				if (#typeof(action) == 'String') {
					p.game.event('probe_operations',{action:action, turn:state.turn + 0, unit_id:state.unit_id + 0, base_id:state.base_id + 0});
				}
			};
			if (state.stage == 'intelligence') {
				p.modules.intelligence.open(state.donor, () => { submit('intelligence'); });
			} else {
				manager.set('probe_operations', state); manager.show('probe_operations', submit);
			}
		});
	},
	set: (state) => {
		this.generation = this.generation + 1; const generation = this.generation + 0;
		this.body.clear(); this.rows = []; this.stage = state.stage; this.options = operations.choices(state);
		this.header.text = state.stage == 'acquisition' ? 'We Have Acquired Technology' : 'Operations Director';
		const lines = [];
		switch (state.stage) {
			case 'mission': { lines :+ 'Linked to ' + state.city + ' network'; lines :+ 'Instructions?'; break; }
			case 'defense': { lines :+ 'Enemy Probe Team detected'; break; }
			case 'duel_result': { lines :+ (state.won ? 'Enemy Probe Team neutralized' : 'Our Probe Team has been lost'); break; }
			case 'survived': { lines :+ 'Mission success. Team returned to headquarters.'; break; }
			case 'field': { lines :+ 'Subvert ' + state.name + '?'; break; }
			case 'control': { lines :+ 'Mind Control at ' + state.city + '?'; break; }
			case 'scope': { lines :+ 'Do you require a targetted virus, or will widespread sabotage be sufficient?'; break; }
			case 'target': { lines :+ 'Team has entered the compound. Select a target.'; break; }
			case 'security': { lines :+ state.sabotage.faction + ' headquarters'; lines :+ 'High security interlocks detected.'; break; }
			case 'warning': { lines :+ (state.headquarters ? 'High security at enemy headquarters!' : 'Authorize viral activation?'); break; }
			case 'compromised': { lines :+ 'Probe team has been compromised.'; lines :+ 'The team will be eliminated.'; break; }
			case 'covert_result': { lines :+ (state.captured ? 'Unit captured. Probe Team lost.' : 'Capture failed. Probe Team lost.'); break; }
			case 'rioting': { lines :+ ('Drone riots have interrupted production at ' + state.city); break; }
			case 'assassinated': { lines :+ 'Researchers lost. Accumulated research has been destroyed.'; break; }
			case 'disrupted': { lines :+ 'Sabotage successful.'; break; }
			case 'drained': { lines :+ 'Drained ' + #to_string(state.amount) + ' energy credits from ' + state.city; break; }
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
		if (#sizeof(this.options) > 0) {
			let i = 0;
			for (option of this.options) {
				const index = i + 0;
				const row = this.body.button({class:'popup-choice', text:option.label, left:4, right:4, top:142 + index * 22, height:20, textalign:'left'});
				row.on('click', () => { if (this.active && this.generation == generation) { this.select(index); } return true; });
				this.rows :+ row; i++;
			}
			this.select(0); footer = 148 + #sizeof(this.options) * 22;
		}
		if (state.stage == 'mission') {
			this.body.button({class:'game-popup-button',text:'Cancel',left:332,right:4,top:footer}).on('click', () => {
				if (this.active && this.generation == generation) { this.finish('close'); } return true;
			});
		}
		this.body.button({class:'game-popup-button',text:'OK',top:footer,left:4,right:this.stage == 'mission' ? 332 : 4}).on('click', () => {
			if (this.active && this.generation == generation) { this.ack(); } return true;
		});
	},
	on_show: () => { this.active = true; },
	on_hide: () => { this.active = false; },
};
