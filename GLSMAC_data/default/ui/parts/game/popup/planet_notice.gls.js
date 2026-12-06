return {
	init: (p) => {
		const data = p.create('Chief Planetologist',660,156,(body,finish) => {
			this.message = body.text({class:'game-popup-text',left:210,top:10});
			this.detail = body.text({class:'game-popup-text',left:210,top:30});
			body.button({class:'game-popup-button',text:'OK',top:132,is_ok:true}).on('click',() => {
				finish(true); return true;
			});
		});
		this.window = data.el; this.header = data.header_text;
		return data;
	},
	attach: (p,manager) => {
		const owner = #is_defined(manager.owner) ? manager.owner : this.window;
		owner.listen(p.game,'faction_eradicated',(e) => {
			if (#typeof(manager.mount) == 'Callable') { manager.mount('planet_notice'); }
			const victor = p.game.get_player(e.victor).get_faction(); const loser = p.game.get_player(e.defeated).get_faction();
			const active = victor.identity; const prior = loser.identity;
			const victor_name = active[2] == '' ? victor.name : active[2];
			const loser_name = prior[2] == '' ? loser.name : prior[2];
			const leader = prior[0] == '' ? loser_name : #trim(prior[4] + ' ' + prior[0]);
			const genders = p.game.get('leader_genders');
			let pronoun = 'their';
			if (#is_defined(genders) && genders[loser.id] == 'M') { pronoun = 'his'; }
			if (#is_defined(genders) && genders[loser.id] == 'F') { pronoun = 'her'; }
			this.header.text = 'Security Chief';
			this.message.text = 'The ' + victor_name + ' has eradicated the ' + loser_name + '! ' + leader + (e.restart ? ' and ' + pronoun : ' has');
			this.detail.text = e.restart ? 'staff have escaped in a Colony Pod.' : 'been captured and interrogated.';
			manager.show('planet_notice');
		});
		owner.listen(p.game,'sea_level_changed',(e) => {
			if (#typeof(manager.mount) == 'Callable') { manager.mount('planet_notice'); }
			this.detail.text = '';
			this.header.text = 'Chief Planetologist';
			this.message.text = e.direction > 0 ? 'Global sea levels are rising dramatically!' : 'Global sea levels are falling dramatically!';
			manager.show('planet_notice');
		});
		owner.listen(p.game,'solar_flare',(e) => {
			if (#typeof(manager.mount) == 'Callable') { manager.mount('planet_notice'); }
			this.detail.text = '';
			this.header.text = 'Solar Flare';
			this.message.text = 'Sunspots disrupt communications for ' + #to_string(e.duration) + ' turns.';
			manager.show('planet_notice');
		});
		owner.listen(p.game,'fungal_bloom',(e) => {
			if (e.owner == p.game.get_player().id) {
				if (#typeof(manager.mount) == 'Callable') { manager.mount('planet_notice'); }
				this.detail.text = '';
				this.header.text = 'Operations Director';
				this.message.text = 'Fungus grows near ' + e.base_name + '.';
				manager.show('planet_notice');
			}
		});
	},
};
