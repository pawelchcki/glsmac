// One persistent modal. Selection is local until the player confirms a row.
// Every rebuilt frame invalidates its old row and footer callbacks.
return {
	init: (p) => {
		this.generation = 0; this.rows = []; this.active = false; this.council_hud = null; this.ui = p.ui;
		const data = p.create(' ', 694, 420, (body, finish) => { this.body = body; });
		this.header = data.header_text; this.frame = data.el;
		this.frame.on('remove',() => {
			this.active = false;
			if (this.council_hud != null) { this.council_hud.remove(); this.council_hud = null; }
		});
		data.on_keydown = (e) => {
			if (!this.active || e.modifiers != {}) { return true; }
			const count = #sizeof(this.rows);
			if (e.code == 'UP' && count > 0) { this.select((this.selected + count - 1) % count); }
			if (e.code == 'DOWN' && count > 0) { this.select((this.selected + 1) % count); }
			if ((e.code == 'UP' || e.code == 'DOWN') && #is_defined(this.model.choose)) { this.model.choose(this.selected); }
			if (e.code == 'ENTER' && #sizeof(this.model.buttons) > 0) { this.model.buttons[0].run(this.selected); }
			if (e.code == 'ESCAPE' && #is_defined(this.model.escape)) { this.model.escape(this.selected); }
			return true;
		};
		this.keydown = data.on_keydown;
		return data;
	},
	select: (index) => {
		this.selected = index; let ordinal = 0;
		for (row of this.rows) { row.active = ordinal == index; ordinal++; }
	},
	set: (model) => {
		this.generation = this.generation + 1; const generation = this.generation;
		if (this.council_hud != null) { this.council_hud.remove(); this.council_hud = null; }
		const over_board = #is_defined(model.picker) && #is_defined(this.model) && #is_defined(this.model.seats);
		if (!over_board) {
			this.frame.width = #is_defined(model.seats) ? 804 : 700;
			this.body.clear(); this.header.text = model.title;
		}
		this.model = model; this.rows = [];
		if (#is_defined(this.frame.presentation_role)) { this.frame.presentation_role('dialog', 'commlink.' + model.id); }
		if (#is_defined(model.lines)) {
			let line = 0;
			for (text of model.lines) {
				this.body.text({class:'game-popup-text',left:210,top:10 + line * (model.id == 'incoming_council' ? 40 : 20),font:'arialnb.ttf:16',text:text});
				line++;
			}
		}
		if (model.message != '' && !#is_defined(model.seats) && !#is_defined(model.picker)) {
			const message_line = (y, line) => { return this.body.text({class: 'game-popup-text', left: 18, top: y, font: 'arialnb.ttf:18', text: line}); };
			let node = message_line(16, model.message);
			if (#typeof(node.get_width) == 'Callable' && node.get_width() > 650) {
				let line = ''; let y = 16;
				for (word of #split(model.message, ' ')) {
					const next = line == '' ? word : line + ' ' + word; node.text = next;
					if (line != '' && node.get_width() > 650) { node.text = line; y += 20; node = message_line(y, word); line = word; }
					else { line = next; }
				}
			}
		}
		if (#is_defined(model.field)) {
			const field = this.body.input({class: 'popup-input', left: 32, top: 72, width: 140, height: 24,
				value: model.field.value, max_length: 5});
			field.on('change', () => { if (this.active && generation == this.generation) { model.field.value = field.value + ''; } });
			field.on('input', () => { if (this.active && generation == this.generation) { model.field.value = field.value + ''; model.buttons[0].run(0); } return true; });
		}
		if (#is_defined(model.seats)) {
			// The seven-seat board and its lower HUD controls are separate windows.
			// Keep the command strip anchored to the viewport through map resizing.
			this.council_hud = this.ui.root.panel({align:'bottom center',width:model.hud.width,height:model.hud.height,bottom:model.hud.bottom,zindex:0.96});
			if (!this.active) { this.council_hud.hide(); }
			const count = #sizeof(model.seats);
			const centered = #is_defined(model.governor_seat) && model.governor_seat >= 0;
			const center = count / 2; const gap = centered ? 2 : 5;
			const width = count * 98 + (count - 1) * gap + (centered ? 22 : 0);
			let left = (796 - width) / 2;
			let i = 0;
			for (seat of model.seats) {
				const offset = centered ? #max(i - center, center - i) * 8 : 0;
				const seat_width = centered && i == center ? 120 : 98;
				const box = this.body.panel({class: 'default-panel-inner', left: left, top: 5 + offset, width: seat_width, height: centered && i == center ? 322 : 282});
				box.text({class:'game-popup-text',top:118,align:'top center',font:'arialnb.ttf:14',text:seat.title});
				box.text({class: 'game-popup-text', top: 134, align: 'top center', font: 'arialnb.ttf:16', text: seat.name});
				box.text({class: 'game-popup-text', bottom: 18, align: 'bottom center', font: 'arialnb.ttf:15', text: seat.weight});
				box.text({class: 'game-popup-text', bottom: 49, align: 'bottom center', font: 'arialnb.ttf:15', text: seat.vote});
				left += seat_width + gap; i++;
			}
			if (model.id == 'result') {
				this.body.text({class:'game-popup-text',align:'top center',top:329,font:'arialnb.ttf:18',text:model.message});
			}
			this.council_hud.text({class:'game-popup-text',align:'top center',top:3,font:'arialnb.ttf:18',text:model.title});
			if (model.effect != '') { this.council_hud.text({class:'game-popup-text',align:'top center',top:23,font:'arialnb.ttf:16',text:model.effect}); }
			i = 0; const totals = #sizeof(model.tallies);
			for (line of model.tallies) {
				if (i + 1 == totals) { this.council_hud.text({class:'game-popup-text',align:'top right',right:0,top:40,font:'arialnb.ttf:14',text:line}); }
				else { this.council_hud.text({class:'game-popup-text',left:i * (487 / totals),top:40,font:'arialnb.ttf:14',text:line}); }
				i++;
			}
		}
		if (#is_defined(model.checks)) {
			const left = #sizeof(model.rows) > 0 ? 260 : 32;
			let i = 0;
			for (field of model.checks) {
				const ordinal = i;
				const mark = this.body.button({class: 'game-menu-item', left: left, right: 12, top: 44 + i * 24, height: 22,
					textalign: 'left center', text: (field.checked ? '[X]   ' : '[  ]   ') + field.label});
				mark.on('click', () => { if (this.active && generation == this.generation) { model.toggle(ordinal); } return true; });
				i++;
			}
		}
		const top = #is_defined(model.checks) ? 44 : #max(55, 195 - #max(0, #sizeof(model.rows) - 7) * 22);
		let row_owner = this.body; let row_top = top; let footer = this.council_hud;
		if (#is_defined(model.picker)) {
			const layout = model.picker;
			const controls = this.ui.root.window({class:'game-popup',align:'top left',width:682,height:layout.height + 165,zindex:0.96});
			const relocate = (width,height) => { controls.left = #max(0,(width-1024) / 2 + layout.left - 12); controls.top = #max(0,(height-768) / 2 + layout.top - 157); };
			relocate(#typeof(this.ui.get_width) == 'Callable' ? this.ui.get_width() : 1024,this.ui.get_height());
			controls.listen(this.ui,'resize',(e) => { relocate(e.width,e.height); });
			controls.on('keydown',(e) => { return this.keydown(e); });
			const header = controls.panel({class:'game-popup-header',left:0,top:0,width:675,height:26});
			header.text({class:'game-popup-text',align:'center',text:model.title});
			controls.text({class:'game-popup-text',left:214,top:38,text:model.message});
			this.council_hud = controls; if (!this.active) { controls.hide(); }
			row_owner = controls.panel({left:12,top:157,width:layout.width,height:layout.height}); row_top = 0; footer = row_owner;
		} else if (top + #sizeof(model.rows) * 22 > 369) {
			const list = this.body.scrollview({left: 20, right: 20, top: 55, bottom: 52, has_hscroll: false, vscroll_class: 'default-scroll-v'});
			row_owner = list.area({left: 0, top: 0, right: 0, height: #sizeof(model.rows) * 22});
			row_top = 0;
		}
		let index = 0;
		for (label of model.rows) {
			const ordinal = index;
			const picker = #is_defined(model.picker);
			const row = row_owner.button({class: 'game-menu-item', left: picker ? 0 : 28, right: picker ? 0 : (#is_defined(model.checks) ? 455 : 28),
				top: row_top + index * (picker ? model.picker.stride : 22), height: 20, textalign: 'left center', text: label});
			row.on('click', () => { if (this.active && generation == this.generation) { this.select(ordinal); if (#is_defined(model.choose)) { model.choose(ordinal); } } return true; });
			this.rows :+ row; index++;
		}
		this.select(#is_defined(model.selected) ? model.selected : 0);
		const count = #sizeof(model.buttons); index = 0;
		for (action of model.buttons) {
			const item = action; let button = null;
			if (this.council_hud != null) {
				const r = item.bounds;
				button = footer.button({class:'game-popup-button',text:item.label,left:r[0],top:r[1],width:r[2],height:r[3]});
			} else {
				const width = 620 / count;
				button = this.body.button({class: 'game-popup-button', text: item.label, left: 32 + index * width, width: width - 3, top: 383});
			}
			button.on('click', () => { if (this.active && generation == this.generation) { item.run(this.selected); } return true; });
			index++;
		}
	},
	on_show: () => { this.active = true; if (this.council_hud != null) { this.council_hud.show(); } },
	on_hide: () => {
		this.active = false; this.generation = this.generation + 1;
		if (this.council_hud != null) { this.council_hud.remove(); this.council_hud = null; }
	},
};
