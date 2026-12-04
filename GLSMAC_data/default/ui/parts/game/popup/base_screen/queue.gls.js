return (p, base, offers, current, on_close, index, highlight, context) => {
	const old = base.get_production_queue(); let queue = #clone(old);
	const owner = p.game.get_player().id; const turn = p.game.get_turn();
	const compact = p.ui.get_width() <= 800; const grid = compact || #typeof(base.get_governor) == 'Callable';
	const slots = compact ? 15 : 20; const footer = compact ? 332 : 440;
	if (grid) {
		const stock = ['SCOUT_PATROL','COLONY_POD','FORMERS','STOCKPILE_ENERGY','WEATHER_PARADIGM'];
		const cards = []; const present = {};
		for (id of stock) { for (offer of offers) { if (offer.id == id) { cards :+ offer; present[id] = true; } } }
		for (offer of offers) { if (!#is_defined(present[offer.id])) { cards :+ offer; } }
		offers = cards;
	}
	const frame = p.ui.root.window({class: 'default-panel', align: grid ? 'top center' : 'center', top: grid && !compact ? (p.ui.get_height() - 638) / 2 : 0, width: grid ? 680 : 580, height: grid ? footer + 22 : 368,
		header_height: 0, zindex: 0.96, blocker: 'rgba(0,0,0,120)'});
	if (#is_defined(frame.presentation_role)) { frame.presentation_role('dialog', 'game.production_queue'); }
	const panel = frame.panel({left: 0, right: 0, top: 0, bottom: 0});
	let menu = null; let child = null; let closed = false; let choice = ''; let waiting = #min(7, #sizeof(queue));
	for (row of offers) { if (choice == '' || row.id == 'COLONY_POD') { choice = row.id; } }
	if (#typeof(index) == 'Int' && index >= 0 && index < #sizeof(queue)) { waiting = index + 0; choice = queue[index] + ''; }
	const live_queue = #typeof(base.get_governor) == 'Callable';
	const publish = (before, after, active) => {
		const data = {previous: before, queue: after, turn_id: turn}; data.base = base;
		if (#is_defined(active)) { data.active = active; }
		p.game.event('set_base_production_queue', data);
	};
	const valid = () => { return !closed && current() && p.game.get_player().id == owner && base.get_owner().id == owner && p.game.get_turn() == turn; };
	const close = () => { if (!closed) { closed = true; if (child != null) { child(); } if (menu != null) { menu.remove(); menu = null; } frame.remove(); if (#is_defined(highlight)) { highlight(0 - 1); } on_close(); } };
	const cancel = () => {
		if (live_queue && valid() && queue != old) { publish(queue,old); }
		close();
	};
	const update = (next) => {
		const facilities = {};
		for (id of next) {
			for (offer of offers) {
				if (offer.id == id && offer.type == 'facility') {
					if (#is_defined(facilities[id]) || base.has_facility(offer.facility_id) || base.get_production().choice_id == id) { return false; }
					facilities[id] = true;
				}
			}
		}
		if (live_queue && next != queue) { publish(queue, next); }
		queue = next; return true;
	};
	const commit = () => {
		const submit = !live_queue && valid() && old != queue && base.get_production_queue() == old;
		close();
		if (submit) { publish(old, queue); }
	};
	let draw = null; let menu_open = context == true;
	const insert = () => {
		if (#sizeof(queue) >= 8 || choice == '') { return; }
		const next = [];
		for (let i = 0; i <= #sizeof(queue); i++) {
			if (i == waiting) { next :+ (choice + ''); }
			if (i < #sizeof(queue)) { next :+ (queue[i] + ''); }
		}
		if (update(next)) { waiting = #min(7, waiting + 1); draw(); }
	};
	const remove = () => {
		const next = [];
		for (let i = 0; i < #sizeof(queue); i++) { if (i != waiting) { next :+ (queue[i] + ''); } }
		update(next); waiting = #min(#sizeof(queue), waiting); draw();
	};
	const move = (offset) => {
		const target = waiting + offset;
		if (waiting >= #sizeof(queue) || target < 0 || target >= #sizeof(queue)) { return; }
		const next = #clone(queue); next[target] = queue[waiting] + ''; next[waiting] = queue[target] + '';
		update(next); waiting = target; draw();
	};
	const replace = () => {
		if (waiting == #sizeof(queue)) { insert(); return; }
		if (choice == '' || waiting >= #sizeof(queue)) { return; }
		const next = #clone(queue); next[waiting] = choice + ''; if (update(next)) { draw(); }
	};
	const clear = () => {
		if (#sizeof(queue) == 0) { return; }
		const model = {modal:null}; model.ui = p.ui; model.live = valid;
		const dialog = #include('../../workshop/modal')(model);
		const done = () => { dialog.close(); child = null; };
		child = done;
		dialog.confirm('PRODUCTION QUEUE',['Delete all waiting items?'],'Yes',() => { done(); update([]); waiting = 0; if (menu_open) { close(); } else { draw(); } },done,'No');
	};
	const template = (save) => {
		const player = base.get_owner();
		child = #include('queue_templates')(p.ui,player,save,valid,() => { child = null; },(slot, previous, name) => {
			if (!valid()) { return; }
			if (save) {
				p.game.event('save_queue_template',{base:base,production:base.get_production(),turn_id:turn,slot:slot,previous:previous,name:name}); if (menu_open) { close(); }
			} else { publish(queue,previous.waiting,previous.active); close(); }
		});
	};
	draw = () => {
		panel.clear();
		if (#is_defined(highlight)) { highlight(waiting); }
		const button = (label, left, top, width, cb) => {
			const b = panel.button({class: 'game-popup-button', align: 'top left', left: left, top: top, width: width, height: 22, text: label});
			b.on('click', () => { if (valid()) { cb(); } return true; }); return b;
		};
		if (grid) {
			let page = 0;
			for (let position = 0; position < #sizeof(offers); position++) { if (offers[position].id == choice) { page = position / slots; } }
			for (let slot = 0; slot < slots; slot++) {
				const ordinal = page * slots + slot; const occupied = ordinal < #sizeof(offers);
				const id = occupied ? offers[ordinal].id + '' : '';
				const left = 4 + (slot % 5) * 135; const top = 4 + (slot / 5) * 108;
				const card = panel.button({class:'game-popup-button',align:'top left',left:left,top:top,width:132,height:105,
					textalign:'top center',font:'arialnb.ttf:14',text:occupied ? #uppercase(offers[ordinal].name) : ''});
				card.active = occupied && id == choice;
				card.on('click',() => { if (valid() && id != '') { choice = id; draw(); } return true; });
				if (occupied) {
					const surplus = p.game.get('f_base_get_pending_production')(base);
					const cost = offers[ordinal].cost;
					if (id == 'STOCKPILE_ENERGY') {
						const income = #include('../../../../../game/stockpile').income(surplus);
						panel.text({class:'base-screen-frame-text',align:'top left',left:left+3,top:top+70,width:126,text:#to_string(income)+' Energy per turn'});
					}
					const detail = id == 'STOCKPILE_ENERGY' ? 'Minerals to Energy' : (surplus > 0 ? #to_string((cost + surplus - 1) / surplus) + ' turns' : #to_string(cost) + ' minerals');
					panel.text({class:'base-screen-frame-text',align:'top left',left:left + 3,top:top + 82,width:126,text:detail});
				}
			}
			const help = () => {
				const model = {modal:null}; model.ui = p.ui; model.live = valid;
				const dialog = #include('../../workshop/modal')(model);
				const done = () => { dialog.close(); child = null; }; child = done;
				dialog.notice('PRODUCTION QUEUE',['Select a project, then Insert or Replace. Delete removes the selected waiting order. Ctrl-Up and Ctrl-Down move it.'],done);
			};
			const actions = [['HELP',help],['OK',commit],['REPLACE',replace],['INSERT',insert],['DELETE',remove],['CANCEL',cancel]];
			let x = 31; for (action of actions) { const ctl = button(action[0],x,footer,100,action[1]); ctl.height = 20; x += 103; }
			return;
		}
		panel.text({class: 'base-screen-frame-title', align: 'top center', top: 8, text: 'PRODUCTION QUEUE'});
		const items = []; for (row of offers) { items :+ [row.id, row.name]; }
		if (#sizeof(items) > 0) {
			const pane = panel.scrollview({left: 12, width: 265, top: 38, height: 211, has_hscroll: false, vscroll_class: 'default-scroll-v'});
			const list = pane.choicelist({left: 0, right: 0, top: 0, height: #sizeof(items) * 25, items: items, value: choice,
				itemclass: 'popup-list-button', itemheight: 23, itempadding: 2, keyboard: false});
			list.on('select', () => { if (valid()) { choice = list.value + ''; } return true; });
		}
		for (let i = 0; i < 8; i++) {
			let name = '(Empty)'; const index = i + 0;
			if (i < #sizeof(queue)) {
				name = queue[i] + '';
				for (row of offers) { if (row.id == queue[i]) { name = row.name; } }
			}
			const b = button(name, 292, 38 + i * 25, 270, () => { waiting = #min(index, #sizeof(queue)); draw(); }); b.active = i == waiting;
		}
		button('INSERT', 12, 264, 133, insert); button('REMOVE', 149, 264, 133, remove);
		button('UP', 292, 264, 132, () => { move(0 - 1); }); button('DOWN', 430, 264, 132, () => { move(1); });
		if (#typeof(base.get_owner().get_queue_template) == 'Callable') {
			button('SAVE TEMPLATE',12,302,133,() => { template(true); }); button('LOAD TEMPLATE',149,302,133,() => { template(false); });
		}
		button('REPLACE',12,330,133,replace); button('DELETE ALL',149,330,133,clear);
		button('OK', 292, 302, 132, commit); button('CANCEL', 430, 302, 132, cancel);
	};
	frame.on('keydown', (e) => {
		if (!valid()) { close(); return true; }
		if (grid && e.modifiers == {ctrl:true} && (e.code == 'UP' || e.code == 'DOWN')) {
			move(e.code == 'UP' ? (0 - 1) : 1); return true;
		}
		if (e.modifiers == {}) {
			if (e.code == 'ESCAPE') { cancel(); } else if (e.code == 'ENTER') { commit(); }
			else if (e.code == 'LEFT' || e.code == 'RIGHT' || (grid && (e.code == 'UP' || e.code == 'DOWN'))) {
				for (let i = 0; i < #sizeof(offers); i++) {
					if (offers[i].id == choice) { const j = #max(0,#min(#sizeof(offers) - 1,i + (e.code == 'LEFT' ? (0 - 1) : (e.code == 'UP' ? (0 - 5) : (e.code == 'DOWN' ? 5 : 1))))); choice = offers[j].id + ''; break; }
				}
				draw();
			}
			else if (e.code == 'INSERT') { insert(); } else if (e.code == 'DELETE') { remove(); }
		}
		return true;
	});
	if (menu_open) {
		frame.hide();
		const rows = ['SELECT'];
		if (waiting < #sizeof(queue)) { rows :+ 'DELETE'; }
		rows :+ 'DELETE ALL ITEMS'; rows :+ 'SAVE CURRENT LIST TO TEMPLATE.'; rows :+ 'LOAD TEMPLATE INTO LIST.';
		const top = #min(p.ui.get_height() - #sizeof(rows) * 20,p.ui.get_height() - 162 + waiting * 12);
		menu = p.ui.root.window({class:'default-panel',align:'top left',left:183,top:top,width:222,height:#sizeof(rows) * 20,
			header_height:0,zindex:0.97,blocker:'rgba(0,0,0,0)'});
		menu.on('keydown',(e) => { if (e.code == 'ESCAPE') { close(); } return true; });
		for (let i = 0; i < #sizeof(rows); i++) {
			const action = rows[i] + '';
			const button = menu.button({class:'game-popup-button',align:'top left',left:0,right:0,top:i * 20,height:20,text:action});
			button.on('click',() => {
				if (!valid()) { close(); return true; }
				if (action == 'SELECT') { menu.remove(); menu = null; menu_open = false; frame.show(); draw(); }
				else if (action == 'DELETE') { remove(); close(); }
				else if (action == 'DELETE ALL ITEMS') { clear(); }
				else { template(action == 'SAVE CURRENT LIST TO TEMPLATE.'); }
				return true;
			});
		}
		if (#is_defined(highlight)) { highlight(waiting); }
	} else { draw(); }
	return cancel;
};
