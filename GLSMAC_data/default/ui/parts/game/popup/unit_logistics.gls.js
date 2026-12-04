return {
	init: (p) => {
		const popup = p.create(' ', 600, 180, (body, finish) => { this.body = body; this.finish = finish; });
		this.title = popup.header_text; this.game = p.game;
		this.active = false;
		popup.on_keydown = (e) => {
			if (!this.active || e.modifiers != {}) { return false; }
			if (e.code == 'UP' || e.code == 'DOWN') {
				this.selected = #max(0,#min(#sizeof(this.choices) - 1, this.selected + (e.code == 'DOWN' ? 1 : (0 - 1))));
				this.paint(); return true;
			}
			if (e.code == 'ENTER') { this.finish(this.choices[this.selected]); return true; }
			return false;
		};
		return popup;
	},
	set: (data) => {
		this.title.text = data.title; this.choices = data.choices; this.selected = data.selected; this.editor = data.editor == true; this.previews = data.previews == true;
		this.paint();
	},
	paint: () => {
		this.body.clear();
		const height = this.previews && #sizeof(this.choices) <= 3 ? 40 : 23;
		const top = #max(0, this.selected - 4);
		for (let i = top; i < #min(top + 5, #sizeof(this.choices)); i++) {
			const index = i + 0; const label = this.choices[index].label + '';
			const row = this.body.button({class:'game-popup-button',top:3 + (index - top) * height,height:height-1,left:5,right:5,text:label});
			if (this.previews && this.game.get_um().has_unit(this.choices[index].value)) {
				const data = {}; data.unit = this.game.get_um().get_unit(this.choices[index].value);
				row.widget({type:'unit-preview',left:3,top:0,height:height-2,width:46,data:data});
			}
			row.active = index == this.selected;
			row.on('click', () => { this.selected = index; if (this.editor) { this.finish(this.choices[index]); } else { this.paint(); } return true; });
		}
		const ok = this.body.button({class:'game-popup-button',text:'OK',top:143,left:4,width:290,is_ok:true});
		const cancel = this.body.button({class:'game-popup-button',text:'Cancel',top:143,right:4,width:290,is_cancel:true});
		ok.on('click', () => { this.finish(this.choices[this.selected]); return true; });
		cancel.on('click', () => { this.finish(false); return true; });
	},
	on_show: () => { this.active = true; },
	on_hide: () => { this.active = false; },
};
