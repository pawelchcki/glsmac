const datalinks = #include('../../../../game/datalinks');
return {
	init: (p) => {
		this.active = false;
		const data = p.create(' ', 638, 490, (body, finish) => { this.body = body; this.finish = finish; });
		this.header = data.header_text;
		this.links = this.body.button({class:'game-popup-button',text:'DATALINKS',left:69,bottom:9,width:246,height:20});
		this.close = this.body.button({class:'game-popup-button',text:'CLOSE',left:317,bottom:9,width:246,height:20});
		this.close.on('click',() => { if (this.active) { this.finish(true); } return true; });
		return data;
	},
	attach: (p, manager) => {
		p.modules.score = this;
		let links_bound = false;
		const bind_links = () => {
			if (links_bound || !#is_defined(this.links)) { return; }
			links_bound = true;
			this.links.on('click',() => {
				if (this.active) {
					const input = {initial:10004}; input.library = datalinks.load(p.glsmac,p.game);
					manager.set('datalinks',input); manager.show_score_help();
				}
				return true;
			});
		};
		bind_links();
		this.open = (adjustments) => {
			if (manager.is_shown()) { return false; }
			if (#typeof(manager.mount) == 'Callable') { manager.mount('score'); } bind_links();
			const game = p.game; const player = game.get_player();
			let population = 0; let technology = 0;
			for (base of game.get_bm().get_bases()) { if (base.get_owner().id == player.id) { population += base.get_size(); } }
			for (let id = 0; id < 88; id++) { if (game.technologies.has_tech(id,player.id + 1)) { technology++; } }
			const rows = [['Population',population],['Technology',technology]];
			if (#is_defined(adjustments)) { for (row of adjustments) { rows :+ [row[0] + '',row[1] + 0]; } }
			const faction = player.get_faction().identity[3];
			this.display(faction,game.get_year(),rows); manager.show('score'); return true;
		};
	},
	display: (faction,year,rows) => {
		if (#is_defined(this.breakdown)) { this.breakdown.remove(); }
		this.breakdown = this.body.panel({class:'game-popup-block',left:2,right:2,top:2,bottom:36});
		this.header.text = #uppercase(faction + ' Alpha Centauri Score');
		this.year = year + 0; this.total = 0;
		this.caption = this.breakdown.text({class:'game-popup-text',left:5,top:343,text:#uppercase(faction + ' Alpha Centauri Score, M.Y. ' + #to_string(year))});
		let y = 8;
		for (row of rows) {
			this.total = this.total + row[1];
			this.breakdown.text({class:'game-popup-text',left:5,top:y,text:#uppercase(row[0])});
			this.breakdown.text({class:'game-popup-text',align:'top right',right:5,top:y,text:(row[1] >= 0 ? '+' : '') + #to_string(row[1])});
			y += 21;
		}
		this.breakdown.text({class:'game-popup-text',left:5,top:y + 18,text:'ALPHA CENTAURI SCORE'});
		const total = this.total + 0;
		this.value = this.breakdown.text({class:'game-popup-text',align:'top right',right:5,top:y + 18,text:#to_string(total)});
	},
	on_show: () => { this.active = true; },
	on_hide: () => { this.active = false; },
};
