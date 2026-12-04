// A page owns its controls and timers. Replacing the content invalidates
// controls from the previous page, including retained keyboard callbacks.
return {
	init: (p) => {
		this.active = false;
		this.page = null;
		this.frame = p.ui.root.window({class:'game-popup',align:'top center',width:740,header_height:0});
		this.frame.hide();
		const data = {height:0}; data.el = this.frame;
		data.resize = () => { this.frame.top = #max(0,(p.ui.get_height() - data.height) / 2); };
		this.data = data;
		this.frame.on('keydown',(e) => {
			if (this.active && e.modifiers == {}) {
				if (e.code == 'ENTER') { this.page.accept(); }
				if (e.code == 'ESCAPE') { this.page.escape(); }
				if (e.code == 'DOWN' || e.code == 'UP') { this.page.move(e.code == 'DOWN' ? 1 : (0 - 1)); }
			}
			return true;
		});
		return data;
	},
	set: (model) => {
		if (#is_defined(this.body)) { this.body.remove(); }
		this.frame.width = model.width; this.frame.height = model.height;
		this.data.height = model.height; this.data.resize();
		this.body = this.frame.panel({left:0,top:0,right:0,bottom:0});
		this.page = model; this.stage = model.id;
		if (#is_defined(this.frame.presentation_role)) { this.frame.presentation_role('dialog','game.endgame.' + model.id); }
		model.draw(this.body);
	},
	on_show: () => { this.active = true; },
	on_hide: () => { this.active = false; },
};
