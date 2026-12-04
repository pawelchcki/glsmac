return (p, section) => {
	let window = null; let target = null;
	const close = () => { if (window != null) { window.remove(); window = null; } };
	const open = (title, height) => {
		close(); const w = p.ui.root.window({class: 'default-panel', align: 'center', width: 610, height: height, header_height: 0,
			zindex: 0.99, blocker: 'rgba(0,0,0,95)'});
		window = w; w.text({class: 'game-popup-text', align: 'top center', top: 5, text: title}); return w;
	};
	const button = (w, text, left, top, width, run) => {
		const b = w.button({class: 'game-popup-button', text: text, left: left, top: top, width: width, height: 22});
		b.on('click', () => { if (window == w && section.base == target) { run(); } return true; }); return b;
	};
	const key = (w, ok) => {
		w.on('keydown', (event) => {
			if (window == w && event.modifiers == {}) { if (event.code == 'ESCAPE') { close(); } if (event.code == 'ENTER') { ok(); } }
			return true;
		});
	};
	const sell = (id) => {
		const base = section.base; target = base; const installed = base.get_facilities(true); const facility = installed[id];
		if (!#is_defined(facility) || facility.project == true || p.game.get_player().id != base.get_owner().id) { return; }
		const turn = p.game.get_turn(); const previous_sale = base.last_facility_sale;
		const choices = (title, message, accept, callback) => {
			const w = open(title, 165);
			w.text({class:'game-popup-text', text: message, left: 12, top: 34});
			let sell = false; let yes = null; let no = null;
			const select = (value) => { sell = value; yes.active = value; no.active = !value; };
			no = button(w, 'Never Mind', 10, 68, 590, () => { select(false); });
			yes = button(w, accept, 10, 92, 590, () => { select(true); }); select(false);
			const submit = () => { close(); if (sell) { callback(); } };
			button(w, 'OK', 10, 130, 590, submit); key(w, submit);
		};
		const local_sale = () => {
			if (previous_sale == turn) {
				const w = open('Operations Director', 108);
				w.text({class:'game-popup-text', text:'Only one facility can be recycled per base per turn.', left:12, top:35});
				button(w,'OK',10,73,590,close); key(w,close); return;
			}
			const refund = facility.refund; const balance = base.get_owner().get_energy_state().credits;
			choices('Operations Director', 'Recycle ' + facility.name + ' for ' + #to_string(refund) + ' energy credits?', 'Scrap and Recycle', () => {
				p.game.event('manage_facility',{action:'sell', base_id:base.id + 0, id:id, present:true, turn:turn,
					sale_turn:previous_sale, refund:refund, balance:balance});
			});
		};
		const all_sales = () => {
			const ids = []; let total = 0;
			for (city of p.game.get_bm().get_bases()) {
				if (city.get_owner().id == base.get_owner().id && city.has_facility(id) && city.last_facility_sale != turn) {
					const installed = city.get_facilities(true); ids :+ (city.id + 0); total += installed[id].refund;
				}
			}
			if (#sizeof(ids) == 0) { local_sale(); return; }
			const balance = base.get_owner().get_energy_state().credits;
			choices('Operations Director', 'Recycle ' + facility.name + ' at ' + #to_string(#sizeof(ids)) + ' bases for ' + #to_string(total) + ' energy credits?',
				'Scrap and Recycle', () => {
					const request = {turn:turn, total:total, balance:balance, id:id}; request.ids = ids;
					p.game.event('sell_facilities', request);
				});
		};
		const consult = () => {
			const library = #include('../../../../../game/datalinks').load(p.glsmac, p.game);
			let article = null;
			for (item of library.articles) { if (item.category == 10 && item.title == facility.name) { article = item.key + 0; break; } }
			const popup = p.modules.popup; const data = {initial:article}; data.library = library;
			popup.set('datalinks', data); popup.show('datalinks', () => { p.game.select_base(base); });
		};
		const w = open(facility.name, 181); let selected = 0;
		const labels = ['Never Mind','Consult Datalinks','Scrap and Recycle','Scrap and Recycle ' + facility.name + ' at ALL bases'];
		const rows = []; const focus = (index) => { selected = index; for (let j = 0; j < #sizeof(rows); j++) { rows[j].active = j == selected; } };
		for (let i = 0; i < #sizeof(labels); i++) {
			const index = i; rows :+ button(w, labels[i], 10, 34 + i * 24, 590, () => { focus(index); });
		}
		focus(0);
		const submit = () => { close(); if (selected == 1) { consult(); } if (selected == 2) { local_sale(); } if (selected == 3) { all_sales(); } };
		button(w, 'OK', 10, 144, 590, submit); key(w, submit);
	};
	const edit = () => {
		const base = section.base; target = base;
		if (!p.modules.menu.scenario_editor_enabled() || !p.game.is_master()) { return; }
		const w = open('Edit Facilities (' + base.name + ')', 315);
		const catalog = p.game.get_bm().get_editable_facilities();
		let selected = 'HEADQUARTERS'; const turn = p.game.get_turn();
		const content = w.panel({top:0,bottom:0,left:0,right:0});
		const names = content.scrollview({left:8,right:8,top:36,height:228,has_hscroll:false,vscroll_class:'default-scroll-v'});
		const draw = () => {
			names.clear(); let top = 0;
			for (entry of catalog) {
				if (entry.project != true) {
					const id = entry.id + ''; const present = base.has_facility(id);
					const label = #typeof(entry.name) == 'String' ? entry.name : id;
					const b = names.button({class:'game-popup-button',text:label + (present ? '  —  Present' : '  —  Not Available'),left:2,right:2,top:top,height:20});
					b.active = id == selected; top += 21;
					b.on('click', () => { if (window == w) { selected = id; draw(); } return true; });
				}
			}
		};
		draw();
		w.listen(p.game, 'update_base', (event) => { if (window == w && event.base == base) { draw(); } });
		button(w, 'Toggle', 10, 279, 292, () => {
			if (p.modules.menu.scenario_editor_enabled()) {
				if (#is_defined(p.utils) && #typeof(p.utils.hold_editor_resource_view) == 'Callable') { p.utils.hold_editor_resource_view(base,selected); }
				p.game.event('manage_facility', {action:'edit', base_id:base.id + 0, id:selected, present:base.has_facility(selected),
					turn:turn, sale_turn:base.last_facility_sale});
			}
		});
		button(w, 'Done', 308, 279, 292, close); key(w, close);
	};
	return {sell:sell, edit:edit, close:close};
};
