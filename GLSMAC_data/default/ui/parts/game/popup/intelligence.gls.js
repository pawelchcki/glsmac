const policy = #include('../../../../game/social_engineering');
const status = (word) => {
	for (item of [[16,'Vendetta'],[1,'Pact'],[2,'Treaty'],[4,'Truce']]) {
		if ((word / item[0]) % 2 == 1) { return item[1] + ''; }
	}
	return 'No agreement';
};
return {
	init: (p) => {
		this.active = false;
		const data = p.create('',800,600,(body,finish) => { this.body = body; this.finish = finish; });
		data.resize = () => {
			this.height = p.ui.get_height(); this.width = #is_defined(p.ui.get_width) ? p.ui.get_width() : 1024;
			data.el.width = this.width; data.el.top = 0; data.el.bottom = 0;
			this.body.top = 0; this.body.height = this.height;
			if (this.active) { this.paint(); }
		};
		data.resize();
		data.on_keydown = (e) => {
			if (!this.active || e.modifiers != {}) { return false; }
			if (e.code == 'ESCAPE') { this.finish(true); }
			return true;
		};
		return data;
	},
	attach: (p,manager) => {
		this.open = (peer,done) => {
			if (manager.is_shown()) { return; }
			const game = p.game; const observer = game.get_player(); const rival = game.get_player(peer);
			const faction = rival.get_faction(); const identity = faction.identity;
			this.title = #uppercase(observer.get_faction().id + ' Intelligence Files');
			this.leader = #uppercase(identity[4] + ' ' + identity[0] + ' of the ' + identity[2]);
			this.agreement = status(game.get_relationship(observer.id,peer));
			this.energy = rival.get_energy_state().credits;
			this.models = rival.get_social_state().models; this.votes = null; this.overview = [];
			const scenario = game.get('scenario_settings');
			if (#typeof(scenario) == 'Object' && scenario.stock == 'dogpile' && faction.id == 'BELIEVERS') {
				this.overview = [['Mood','Ambivalent'],['Personality','Aggressive'],['Interests','Explore, Conquer'],
					['Agenda','Politics: Fundamentalist']];
			}
			if (#is_defined(game.council) && #typeof(game.council.view) == 'Callable') {
				const council = game.council.view(observer.id);
				if (#typeof(council.seats) == 'Array') {
					for (seat of council.seats) { if (seat.id == peer) { this.votes = seat.weight + 0; } }
				}
			}
			this.technologies = []; this.bases = []; this.relationships = [];
			const definitions = game.get('technology_rules');
			if (#is_defined(definitions)) {
				for (entry of definitions) {
					if (game.technologies.has_tech(entry.id,peer + 1)) {
						this.technologies :+ #uppercase(entry.name + (game.technologies.has_tech(entry.id,observer.id + 1) ? '' : ' (*)'));
					}
				}
			}
			for (city of game.get_bm().get_bases()) {
				if (city.get_owner().id == peer) {
					if (#sizeof(this.overview) > 0 && city.has_facility('HEADQUARTERS')) { this.overview :+ ['Headquarters',city.name + '']; }
					this.bases :+ {name:#uppercase(city.name),size:city.get_size(),x:city.get_tile().x,y:city.get_tile().y};
				}
			}
			for (other of game.get_players()) {
				if (other.id == peer) { continue; }
				const word = game.get_relationship(peer,other.id);
				if (word != 0) {
					const other_identity = other.get_faction().identity;
					this.relationships :+ #uppercase(status(word) + (status(word) == 'Vendetta' ? ' on ' : ' with ') +
						other_identity[4] + ' ' + other_identity[0] + ' of the ' + other_identity[2]);
				}
			}
			if (#typeof(manager.mount) == 'Callable') { manager.mount('intelligence'); }
			this.selected = [0,0]; this.offset = [0,0]; this.paint();
			manager.show('intelligence',done);
		};
		p.modules.intelligence = this;
	},
	paint: () => {
		const body = this.body; const height = this.height + 0; const width = this.width + 0; body.clear();
		const text = (value,x,y) => { body.text({class:'game-popup-text',left:x,top:y,text:value,font:'arialnb.ttf:14'}); };
		text(this.title,this.width / 2 - 84,8);
		text(this.leader,this.width / 3,35);
		text('Diplomatic Status   ' + this.agreement,this.width / 3,62);
		for (let line = 0; line < #sizeof(this.overview); line++) {
			const item = this.overview[line]; text(item[0] + '   ' + item[1],this.width / 3,76 + line * 14);
		}
		text('Energy reserves:   ' + #to_string(this.energy),this.width / 3,145);
		if (this.votes != null) { text('Planetary Council votes:   ' + #to_string(this.votes),this.width / 3,161); }
		for (let i = 0; i < 4; i++) {
			text(policy.categories[i] + '   ' + policy.models[i][this.models[i]],this.width / 5,194 + i * 18);
		}
		for (let r = 0; r < #sizeof(this.relationships); r++) { text(this.relationships[r],this.width / 2,194 + r*18); }
		for (let col = 0; col < 2; col++) {
			const side = col + 0; const values = side == 0 ? this.technologies : this.bases; const x = side == 0 ? 12 : this.width - 237;
			text(side == 0 ? 'TECHNOLOGY' : 'BASES',x + 45,this.height - 192);
			const list = body.panel({class:'game-popup-block',left:x,top:height-174,width:225,height:165});
			const scroll = (e) => {
				const max_offset = #max(0,#sizeof(values) - 1);
				const index = #max(0,#min(max_offset,this.offset[side] - e.scroll_y));
				if (index != this.offset[side]) { this.offset[side] = index; this.paint(); }
				return true;
			};
			list.on('mousescroll',scroll);
			for (let j = 0; j < 9 && j + this.offset[side] < #sizeof(values); j++) {
				const index = this.offset[side] + j;
				const entry = values[index];
				const label = side == 0 ? entry : entry.name + '   ' + #to_string(entry.size);
				const row = list.button({class:'game-popup-button',left:0,right:0,height:17,top:j*17,text:label,font:'arialnb.ttf:12'});
				if (this.selected[side] == index) { row.border = 'rgb(120,164,212),2'; }
				row.on('click',() => { this.selected[side] = index; this.paint(); return true; });
				row.on('mousescroll',scroll);
			}
		}
		body.button({class:'game-popup-button',text:'Close',left:width/2-60,top:height-35,width:120})
			.on('click',() => { this.finish(true); return true; });
	},
	on_show: () => { this.active = true; },
	on_hide: () => { this.active = false; },
};
