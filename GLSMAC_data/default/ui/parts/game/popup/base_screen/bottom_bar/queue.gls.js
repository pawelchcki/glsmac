return {

	init: (p) => {

		const compact = #typeof(p.ui.get_width) == 'Callable' && p.ui.get_width() <= 800; this.compact = compact; this.rows = []; this.selection = (0 - 1);
		this.frame = p.body.panel({
			class: 'default-panel',
			align: 'top left',
			top: 59,
			bottom: 7,
			left: 137,
			width: 106,
		});

		this.status = this.frame.text({
			class: 'base-screen-frame-text', align: 'top center', top: 14,
		});

		this.waiting = this.frame.panel({left: 0, right: 0, top: compact ? 30 : 31, bottom: compact ? 55 : 69});
		this.controls = p.utils;
		this.queue = null;
		this.hurry = null;
		this.ui = p.ui;
		const change = this.frame.button({
			class: 'game-popup-button',
			text: 'CHANGE',
			align: 'bottom',
			bottom: 23,
			left: 2,
			right: 2,
		});
		#include('../../../tooltip')(change,p.ui,'CHANGES THIS BASE\'S PRODUCTION ORDERS',215,() => { return 80; },() => { return 54; });
		change.on('click', (e) => {
			p.utils.show_production_selection();
			return true;
		});

	},

	highlight: (index) => {
		this.selection = index;
		for (let row = 0; row < #sizeof(this.rows); row++) { this.rows[row].active = index == row; }
	},
	set: (data) => {

		const compact = this.compact; const native = #typeof(data.base.get_governor) == 'Callable'; const active = data.base.get_production().choice_id;
		this.status.text = 'No project';
		this.waiting.clear(); this.rows = [];
		if (#typeof(data.base.workshop_hurry_quote) == 'Callable' && active != '' && active != 'STOCKPILE_ENERGY') {
			if (this.hurry == null) {
				this.hurry = this.frame.button({class: 'game-popup-button', text: 'HURRY', align: 'bottom', bottom: 1, left: 2, right: 2});
				#include('../../../tooltip')(this.hurry,this.ui,'HURRIES THIS BASE\'S PRODUCTION',167,() => { return 104; },() => { return 32; });
				this.hurry.on('click', () => { this.controls.show_hurry(); return true; });
			}
		} else if (this.hurry != null) { this.hurry.remove(); this.hurry = null; }
		if (#typeof(data.base.get_production_queue) == 'Callable') {
			if (this.queue == null) {
				this.queue = (compact || native) ? this.frame.button({class:'game-popup-button',text:'QUEUE',align:'top left',top:3,left:6,width:95,height:20}) :
					this.frame.button({class:'game-popup-button',text:'QUEUE',align:'bottom',bottom:48,left:2,right:2});
				this.queue.on('click', () => { this.controls.show_queue(); return true; });
			}
			const orders = data.base.get_production_queue(); const offers = #typeof(data.base.get_production_choices) == 'Callable' ?
				data.base.get_production_choices(true) : data.base.get_owner().get_production_choices();
			for (let slot = 0; slot < ((compact || native) ? 8 : #sizeof(orders)); slot++) {
				let name = #to_string(slot + 1) + '. Empty Slot';
				if (slot < #sizeof(orders)) {
					name = orders[slot] + '';
					for (offer of offers) { if (offer.id == orders[slot]) { name = offer.name + ''; } }
				}
				const index = slot + 0;
				const item = this.waiting.button({height:compact ? 12 : 13,right:1,class:'game-popup-button',font:'arialnb.ttf:12',
					align:'top left',left:compact ? 8 : 2,top:slot * (compact ? 12 : 13),text:name});
				item.active = this.selection == slot;
				item.on('click',(e) => {
					if (e.button == 'right') { this.controls.show_queue(index,true); }
					else { this.controls.show_queue(index); }
					return true;
				}); this.rows :+ item;
			}
		} else if (this.queue != null) { this.queue.remove(); this.queue = null; }
		for (choice of (#typeof(data.base.get_production_choices) == 'Callable' ? data.base.get_production_choices(true) : data.base.get_owner().get_production_choices())) {
			if (choice.id == active) {
				this.status.text = compact ? '' : (choice.type == 'unit' ? 'Unit project' : (choice.type == 'stockpile' ? 'Stockpile Energy' : 'Facility project'));
			}
		}
	},

};
