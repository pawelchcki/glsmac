return {
	init: (p) => {
		const data = p.create('Chief Planetologist',660,156,(body,finish) => {
			this.message = body.text({class:'game-popup-text',left:210,top:10});
			body.button({class:'game-popup-button',text:'OK',top:132,is_ok:true}).on('click',() => {
				finish(true); return true;
			});
		});
		this.window = data.el; this.header = data.header_text;
		return data;
	},
	attach: (p,manager) => {
		this.window.listen(p.game,'sea_level_changed',(e) => {
			this.header.text = 'Chief Planetologist';
			this.message.text = e.direction > 0 ? 'Global sea levels are rising dramatically!' : 'Global sea levels are falling dramatically!';
			manager.show('planet_notice');
		});
		this.window.listen(p.game,'solar_flare',(e) => {
			this.header.text = 'Solar Flare';
			this.message.text = 'Sunspots disrupt communications for ' + #to_string(e.duration) + ' turns.';
			manager.show('planet_notice');
		});
		this.window.listen(p.game,'fungal_bloom',(e) => {
			if (e.owner == p.game.get_player().id) {
				this.header.text = 'Operations Director';
				this.message.text = 'Fungus grows near ' + e.base_name + '.';
				manager.show('planet_notice');
			}
		});
	},
};
