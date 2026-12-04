return {
	init: (p) => {
		this.active = false;
		const data = p.create('Map Display Preferences',498,140,(body,finish) => {
			this.checkbox = body.button({class:'game-popup-button',left:8,right:8,top:14,text:'Show Base Names'});
			this.checkbox.on('click',() => {
				if (this.active) { this.checkbox.active = !this.checkbox.active; }
				return true;
			});
			this.accept = () => { if (this.active) { p.glsmac.set_base_names(this.checkbox.active); finish(true); } };
			body.button({class:'game-popup-button',top:77,text:'OK'}).on('click',() => { this.accept(); return true; });
			body.button({class:'game-popup-button',top:101,text:'Cancel'}).on('click',() => { if (this.active) { finish(false); } return true; });
		});
		this.current = () => { return p.glsmac.show_base_names(); };
		data.on_keydown = (e) => { if (e.code == 'ENTER' && e.modifiers == {}) { this.accept(); return true; } return false; };
		return data;
	},
	on_show: () => { this.checkbox.active = this.current(); this.active = true; },
	on_hide: () => { this.active = false; },
};
