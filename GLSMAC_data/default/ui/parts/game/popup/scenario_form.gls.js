// One draft per opening. Paging a choice list does not change its selection.
return {
	init:(p) => {
		const pane = p.create('Scenario',680,355,(body,finish) => { this.body = body; this.finish = finish; });
		this.title = pane.header_text;
		pane.on_keydown = (e) => {
			if (e.modifiers != {}) { return false; }
			if (e.code == 'ENTER') { this.confirm(); return true; }
			if (this.mode == 'list' && (e.code == 'UP' || e.code == 'DOWN')) {
				this.selected = #max(0,#min(#sizeof(this.labels)-1,this.selected + (e.code == 'UP' ? (0-1) : 1)));
				if (this.selected < this.first || this.selected >= this.first + 12) { this.first = (this.selected / 11) * 11; }
				this.draw(); return true;
			}
			return false;
		};
		return pane;
	},
	set:(data) => {
		this.title.text = data.title; this.mode = data.mode; this.labels = data.labels;
		this.selected = #is_defined(data.selected) ? data.selected : 0;
		this.first = this.mode == 'list' ? (this.selected / 11) * 11 : 0;
		this.mask = #is_defined(data.mask) ? data.mask : 0;
		this.values = #is_defined(data.values) ? #clone(data.values) : [];
		this.allow_text = data.allow_text == true;
		this.actions = #is_defined(data.actions) ? data.actions : [];
		this.draw();
	},
	on_show:() => {
		if (this.mode == 'fields' && #sizeof(this.fields) > 0) { const field = this.fields[0]; if (#typeof(field.select_all) == 'Callable') { field.select_all(); } }
	},
	confirm:() => {
		if (this.mode == 'fields') {
			const values = [];
			for (field of this.fields) {
				if (this.allow_text) { values :+ (field.value + ''); }
				else {
					const s = #trim(field.value); const start = (#sizeof(s) > 0 && s[0] == '-') ? 1 : 0;
					if (#sizeof(s) == start) { this.error.text = 'Enter a whole number.'; return; }
					for (let i = start; i < #sizeof(s); i++) {
						let digit = false;
						for (let j = 0; j < 10; j++) { if (s[i] == #to_string(j)) { digit = true; } }
						if (!digit) { this.error.text = 'Enter a whole number.'; return; }
					}
					const n = #to_int(s);
					if (n < (0-1) || n > 32767) { this.error.text = 'Value outside the supported range.'; return; }
					values :+ n;
				}
			}
			this.finish({values:values});
		} else {
			const mask = this.mask; const selected = this.selected;
			this.finish(this.mode == 'checks' ? {mask:mask} : {selected:selected});
		}
	},
	draw:() => {
		this.body.clear(); this.fields = [];
		const state = this; const list = this.mode == 'list';
		const end = list ? #min(this.first + 12,#sizeof(this.labels)) : #sizeof(this.labels);
		let bit = 1;
		for (let i = this.first; i < end; i++) {
			const index = i + 0; const y = 5 + (i - this.first) * (this.mode == 'fields' ? 30 : 19);
			if (this.mode == 'fields') {
				this.body.text({class:'game-popup-text',left:9,top:y+4,text:state.labels[i]});
				const field = this.body.input({class:'popup-input',left:365,right:8,top:y,height:25,value:#to_string(state.values[i]),max_length:state.allow_text ? 128 : 5});
				this.fields :+ field;
				field.on('input',() => { this.confirm(); return true; });
			} else {
				const mask = bit + 0; bit *= 2;
				const checked = !list && (this.mask / mask) % 2 == 1;
				const row = this.body.button({class:'game-popup-button',left:6,right:list ? 46 : 6,top:y,height:19,
					text:(list ? '' : (checked ? '[x] ' : '[ ] ')) + state.labels[index],active:list && state.selected == index});
				row.on('click',() => {
					if (list) { this.selected = index; } else { this.mask = this.mask + (checked ? (0-mask) : mask); }
					this.draw(); return true;
				});
			}
		}
		if (list && #sizeof(this.labels) > 12) {
			this.body.button({class:'game-popup-button',right:5,top:5,width:36,height:38,text:'Up'}).on('click',() => { this.first = #max(0,this.first-11); this.draw(); return true; });
			this.body.button({class:'game-popup-button',right:5,top:46,width:36,height:180,text:'Dn'}).on('click',() => {
				this.first = #min(#sizeof(this.labels)-1,this.first+11); this.draw(); return true;
			});
		}
		for (let action_index = 0; action_index < #sizeof(this.actions); action_index++) {
			const action = this.actions[action_index] + '';
			this.body.button({class:'game-popup-button',left:8 + 130*action_index,top:269,width:126,height:23,text:action}).on('click',() => {
				const selected = this.selected; this.finish({action:action,selected:selected}); return true;
			});
		}
		this.error = this.body.text({class:'game-popup-text',left:8,top:297,text:''});
		this.body.button({class:'game-popup-button',left:6,width:326,top:322,height:24,text:'OK',is_ok:true}).on('click',() => { this.confirm(); return true; });
		this.body.button({class:'game-popup-button',right:6,width:326,top:322,height:24,text:'Cancel',is_cancel:true}).on('click',() => { this.finish(false); return true; });
	},
};
