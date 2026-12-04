return {
	init: (p) => {
		this.p = p; this.active = false; this.waiting = false; this.generation = 0;
		const data = p.create('Edit Technologies', 790, 263, (body, finish) => { this.body = body; this.finish = finish; });
		this.header = data.header_text;
		data.el.listen(p.game, 'event_result', (e) => {
			if (!this.active || !this.waiting || e.name != 'edit_technology' || e.caller != 0 ||
				e.data.turn != this.turn || e.data.player_id != this.player || e.data.target_id != this.ids[this.selected]) { return; }
			this.waiting = false;
			if (e.success && !e.data.owned) { this.mode = 'breakthrough'; }
			this.paint();
		});
		data.on_keydown = (e) => {
			if (!this.active || this.waiting || e.modifiers != {}) { return false; }
			if (e.code == 'ESCAPE') {
				if (this.mode == 'inventory') { this.finish(false); } else { this.mode = 'inventory'; this.paint(); }
				return true;
			}
			if (e.code == 'ENTER' && this.mode == 'breakthrough') { this.mode = 'inventory'; this.paint(); return true; }
			return false;
		};
		return data;
	},
	attach: (p, manager) => {
		this.open = () => {
			if (manager.is_shown() || !p.game.is_master() || !p.modules.menu.scenario_editor_enabled()) { return false; }
			this.player = p.game.get_player().id + 0; this.players = p.game.get_players(); this.turn = p.game.get_turn();
			this.definitions = p.game.get('technology_rules'); const sorted = {};
			for (entry of this.definitions) {
				if (entry.id < 88 && entry.prerequisites[0] != (0 - 2) && entry.prerequisites[1] != (0 - 2)) {
					const key = #uppercase(entry.name) + '|' + #to_string(entry.id); sorted[key] = entry.id + 0;
				}
			}
			this.ids = []; for (key in sorted) { this.ids :+ (sorted[key] + 0); }
			if (#sizeof(this.ids) == 0) { return false; }
			if (#is_defined(manager.mount)) { manager.mount('technology_editor'); }
			this.selected = 0; this.top = 0; this.mode = 'inventory'; this.waiting = false;
			this.paint(); manager.show('technology_editor'); return true;
		};
		p.modules.technology_editor = this;
		const owner = #is_defined(manager.owner) ? manager.owner : manager.popups.technology_editor.el;
		#include('../shortcuts')(p, owner, (e) => {
			if (e.code == 'F2' && e.modifiers == {ctrl:true}) { return this.open(); }
			return false;
		});
	},
	paint: () => {
		this.body.clear(); this.generation = this.generation + 1; const generation = this.generation;
		const game = this.p.game;
		const button = (text,x,y,w,h,callback) => {
			const b = this.body.button({class:'game-popup-button',text:text,left:x,top:y,width:w,height:h,font:'arialnb.ttf:14'});
			b.on('click',() => {
				if (this.active && !this.waiting && this.generation == generation) { callback(); }
				return true;
			}); return b;
		};
		const done = () => { this.mode = 'inventory'; this.paint(); };
		if (this.mode == 'chooser') {
			this.header.text = 'Player'; let y = 5;
			for (player of this.players) {
				const id = player.id + 0; const b = button(player.get_faction().id,10,y,760,22,() => { this.candidate = id; this.paint(); });
				b.active = id == this.candidate; y += 24;
			}
			button('OK',8,235,380,20,() => { this.player = this.candidate; this.top = 0; this.selected = 0; done(); });
			button('Cancel',398,235,380,20,done); return;
		}
		const id = this.ids[this.selected]; const tech = this.definitions[id];
		if (this.mode == 'breakthrough') {
			this.header.text = 'Our researchers have made a breakthrough!';
			this.body.text({class:'game-popup-text',left:20,top:10,text:#uppercase(tech.name)});
			let y = 50;
			for (entry of this.definitions) {
				if (entry.prerequisites[0] == id || entry.prerequisites[1] == id) {
					this.body.text({class:'game-popup-text',left:20,top:y,text:entry.name}); y += 22;
				}
			}
			button('OK',10,235,768,20,done); return;
		}
		this.header.text = 'Edit Technologies';
		for (let i = this.top; i < this.top + 12 && i < #sizeof(this.ids); i++) {
			const index = i + 0; const entry_id = this.ids[index]; const y = 6 + (index - this.top) * 19;
			const owned = game.technologies.has_tech(entry_id,this.player + 1);
			const status = owned ? 'Discovered' : (game.technologies.available(entry_id,this.player + 1,true) ? 'Available' : 'Distant');
			const b = button(this.definitions[entry_id].name,8,y,635,16,() => { this.selected = index; this.paint(); });
			b.active = index == this.selected;
			button(status,646,y,104,16,() => { this.selected = index; this.paint(); });
		}
		const scroll = (delta) => { this.top = #max(0,#min(this.top + delta,#sizeof(this.ids) - 12)); this.paint(); };
		button('▲',755,7,23,20,() => { scroll(0 - 1); });
		button('▴',755,30,23,85,() => { scroll(0 - 12); });
		button('▾',755,118,23,85,() => { scroll(12); });
		button('▼',755,206,23,20,() => { scroll(1); });
		button('Player',8,235,250,20,() => { this.candidate = this.player; this.mode = 'chooser'; this.paint(); });
		button('Toggle',266,235,250,20,() => {
			const player = this.player + 0; const turn = this.turn + 0;
			const data = {turn:turn,player_id:player,target_id:id,owned:game.technologies.has_tech(id,player + 1)};
			this.waiting = true; game.event('edit_technology',data);
		});
		button('Done',524,235,250,20,() => { this.finish(true); });
	},
	on_show: () => { this.active = true; },
	on_hide: () => { this.active = false; this.waiting = false; this.generation = this.generation + 1; },
};
