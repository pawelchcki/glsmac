const contact = #include('../../../../game/event/contact_research');
return {
	init: (p) => {
		this.p = p; this.active = false; this.waiting = null;
		const data = p.create(' ', 630, 300, (body, finish) => { this.body = body; this.finish = finish; });
		this.header = data.header_text;
		data.on_keydown = (e) => {
			if (!this.active || e.modifiers != {}) { return false; }
			if (this.waiting != null) { return true; }
			if (e.code == 'DOWN' || e.code == 'UP') {
				this.selected = #max(0,#min(#sizeof(this.actions)-1,this.selected + (e.code == 'DOWN' ? 1 : (0-1)))); this.paint();
			}
			if (e.code == 'ENTER') { this.choose(this.selected); }
			if (e.code == 'ESCAPE') {
				if (this.phase == 'targets') { this.page('proposals'); } else if (this.phase == 'greeting' || this.phase == 'acquired') { this.choose(0); } else { this.send('close','done'); }
			}
			return true;
		};
		data.el.listen(p.game,'event_result',(e) => {
			if (!this.active || this.waiting == null || e.name != this.waiting.event || e.caller != this.caller ||
				e.data.peer != this.peer || e.data.turn != this.turn ||
				(e.name == 'contact_research' && e.data.action != this.waiting.action)) { return; }
			const next = this.waiting.next; this.waiting = null;
			if (!e.success) { this.page('failed'); }
			else if (next == 'done') { this.finish(true); } else { this.page(next); }
		});
		return data;
	},
	attach: (p, manager) => {
		const el = #is_defined(manager.owner) ? manager.owner : manager.popups.research_channel.el;
		this.open = (peer, id, first) => {
			if (manager.is_shown() || p.game.get_tm().get_climate().sunspots > 0) { return; }
			if (#typeof(manager.mount) == 'Callable') { manager.mount('research_channel'); }
			this.caller = p.game.get_player().id + 0; this.peer = peer + 0; this.unit_id = id;
			this.turn = p.game.get_turn(); this.waiting = null; this.target = null; this.negotiated = false;
			const rival = p.game.get_player(peer);
			this.header.text = #uppercase(rival.get_faction().name);
			const gains = contact.technologies(p.game,peer,this.caller);
			const gifts = contact.technologies(p.game,this.caller,peer);
			this.gain = #sizeof(gains) > 0 ? gains[0] : null;
			this.gift = #sizeof(gifts) > 0 ? gifts[0] : null;
			this.page(first ? 'incoming' : 'business');
			manager.show('research_channel',(result) => {
				if (result == 'intelligence' && #is_defined(p.modules.intelligence)) {
					p.modules.intelligence.open(peer,() => { this.open(peer,id,first); });
				}
			});
		};
		p.modules.research_channel = this;
		el.listen(p.game,'contact_encounter',(e) => { this.open(e.peer,e.unit_id,true); });
	},
	page: (phase) => {
		this.phase = phase; this.selected = 0;
		const game = this.p.game; const word = game.get_relationship(this.caller,this.peer);
		const war = contact.has(word,16); const truce = contact.has(word,4);
		let prompt = ''; let actions = [];
		if (phase == 'incoming') { prompt = 'Incoming transmission'; actions = [['Switch to main viewscreen','greeting'],['Close the channel','close']];
			if (#is_defined(this.p.modules.intelligence)) { actions :+ ['Consult intelligence profile','intelligence']; } }
		if (phase == 'greeting') { prompt = 'Greetings, fellow leader.'; actions = [['Continue',this.gain != null && this.gift != null ? 'barter' : 'business']]; }
		if (phase == 'barter') {
			prompt = 'Exchange ' + this.gain.name + ' for ' + this.gift.name + '?';
			actions = [['Decline',war ? 'demand' : 'request'],['Exchange research','exchange'],['Consult the Datalinks','unavailable']];
		}
		if (phase == 'demand' || phase == 'request') {
			prompt = 'Transmit ' + this.gift.name + (war ? ' for Blood Truce?' : '?');
			actions = [['Refuse',war ? 'peace' : 'offer_treaty'],['Transmit research','gift']];
			if (!war) { actions :+ ['Request 25 energy credits','expenses']; actions :+ ['Request research in return','refused']; }
			actions :+ ['Consult Datalinks','unavailable'];
		}
		if (phase == 'expenses') { prompt = 'We cannot pay those expenses.'; actions = [['Insist','offer_treaty'],['Transmit without payment','gift']]; }
		if (phase == 'refused') { prompt = 'Your counteroffer is refused.'; actions = [['Insist on a trade','offer_treaty'],['Transmit without payment','gift']]; }
		if (phase == 'acquired') { prompt = 'Technology acquired: ' + this.gain.name; actions = [['OK','maps']]; }
		if (phase == 'maps') { prompt = 'Shall we exchange maps?'; actions = [['Keep maps private','business'],['Exchange maps','unavailable'],['Consult Datalinks','unavailable']]; }
		if (phase == 'peace') { prompt = 'Shall we declare Blood Truce?'; actions = [['Accept','truce'],['Decline','business']]; }
		if (phase == 'offer_treaty') { prompt = 'Treaty of Friendship'; actions = [['Accept','treaty'],['Decline','business']]; }
		if (phase == 'truce_notice') { prompt = 'Blood Truce declared'; actions = [['Continue','offer_treaty']]; }
		if (phase == 'business') {
			prompt = 'Further business'; actions = [['Finished here','close'],[this.negotiated ? 'Another proposal' : 'Proposal to make','proposals']];
			for (other of game.get_players()) {
				if (other.id != this.caller && other.id != this.peer && game.get('joint_attack_counter_' + #to_string(this.peer) + '_' + #to_string(other.id)) == 50) {
					actions :+ ['Coordinate our battle plans','battle']; break;
				}
			}
			if (contact.has(word,1)) { actions :+ ['Declare our Pact of Brotherhood null and void','unavailable']; }
			if (!this.negotiated && !contact.has(word,4) && !war) { actions :+ ['Treaty of Friendship','offer_treaty']; }
			actions :+ [contact.has(word,2) ? 'You violated my territory' : 'Leave at once','unavailable'];
			if (war && !truce) { actions :+ ['Blood Truce','peace']; }
		}
		if (phase == 'battle') { prompt = 'Our forces are at Vendetta'; actions = [['Continue','business']]; }
		if (phase == 'proposals') {
			prompt = 'Make a proposal'; actions = [['Never mind','business']];
			const gifts = contact.technologies(game,this.caller,this.peer);
			this.gift = #sizeof(gifts) == 1 ? gifts[0] : null;
			actions :+ ['A small token',this.gift != null ? 'gift_kind' : 'unavailable'];
			if (contact.has(word,2) && !contact.has(word,1)) { actions :+ ['Pact of Brotherhood','pact_price']; }
			actions :+ ['Access to your research data','unavailable']; actions :+ ['Commlink frequencies','unavailable'];
			actions :+ ['Urgent need of energy credits','unavailable'];
			if (this.gift != null && #sizeof(contact.targets(game,this.caller,this.peer)) > 0) { actions :+ ['Joint attack on my enemy','targets']; }
		}
		if (phase == 'targets') {
			prompt = 'Choose a target'; actions = [];
			this.targets = contact.targets(game,this.caller,this.peer);
			for (id of this.targets) {
				const faction = game.get_player(id).get_faction();
				actions :+ [faction.id == 'UNIVERSITY' ? 'Provost Zakharov of the University' : faction.name,'attack_price'];
			}
		}
		if (phase == 'attack_price') { prompt = 'What will you offer in return?'; actions = [['Never mind','business'],['My goodwill and friendship','unavailable'],['Name your price','attack_research'],['Refrain from crushing you like a bug','unavailable'],['My valuable research data','unavailable'],['Modest sum of energy credits','unavailable']]; }
		if (phase == 'attack_research') { prompt = 'Transmit ' + this.gift.name + ' in exchange for Vendetta?'; actions = [['Classified','business'],['Begin transmission','joint_attack']]; }
		if (phase == 'attack_notice') { prompt = 'We accept your request.'; actions = [['Continue','business']]; }
		if (phase == 'gift_kind') { prompt = 'Offer a gift'; actions = [['Never mind','business'],['Some of my valuable research data','gift'],['All of my research data','gift'],['Modest sum of energy credits','unavailable']]; }
		if (phase == 'gift_receipt') { prompt = 'Your research has been received.'; actions = [['Continue','business']]; }
		if (phase == 'pact_price') { prompt = 'What will you offer in return?'; actions = [['Never mind','business'],['My goodwill and friendship','pact'],['Name your price','unavailable'],['Refrain from crushing you like a bug','unavailable'],['My valuable research data','unavailable'],['Modest sum of energy credits','unavailable']]; }
		if (phase == 'pact_notice') { prompt = 'We accept this Pact of Brotherhood.'; actions = [['Continue','share_maps']]; }
		if (phase == 'map_upload') { prompt = 'Map upload complete'; actions = [['Continue','pact_summary']]; }
		if (phase == 'pact_summary') { prompt = 'Our Pact grants territory access and commerce.'; actions = [['Continue','business']]; }
		if (phase == 'failed') { prompt = 'Channel or research terms have changed.'; actions = [['Return to map','done']]; }
		this.actions = actions; this.prompt = prompt; this.paint();
	},
	paint: () => {
		this.body.clear(); const phase = this.phase;
		const prompt = this.prompt; this.body.text({class:'game-popup-text',left:14,top:15,text:prompt});
		let i = 0;
		for (entry of this.actions) {
			const row = i + 0; i++;
			const button = this.body.button({class:'game-popup-button',left:12,right:12,top:65+row*27,text:entry[0] + ''});
			if (row == this.selected) { button.border = 'rgb(120,164,212),2'; }
			button.on('click',() => { if (this.active && this.phase == phase && this.waiting == null) { this.selected = row; this.paint(); } return true; });
		}
		this.body.button({class:'game-popup-button',left:12,right:phase == 'targets' ? 320 : 12,top:264,text:'OK'}).on('click',() => {
			if (this.active && this.phase == phase && this.waiting == null) { this.choose(this.selected); } return true;
		});
		if (phase == 'targets') {
			this.body.button({class:'game-popup-button',left:320,right:12,top:264,text:'Cancel'}).on('click',() => {
				if (this.active && this.phase == phase && this.waiting == null) { this.page('proposals'); } return true;
			});
		}
	},
	choose: (row) => {
		const choices = this.actions; const entry = choices[row]; const action = entry[1] + '';
		if (action == 'intelligence') { this.finish('intelligence'); return; }
		if (action == 'unavailable') { return; }
		if (action == 'done') { this.finish(false); }
		else if (action == 'exchange') { this.send(action,'acquired'); }
		else if (action == 'gift') { this.negotiated = true; this.send(action,this.phase == 'gift_kind' ? 'gift_receipt' : (this.phase == 'demand' ? 'peace' : 'offer_treaty')); }
		else if (action == 'attack_price') { this.target = this.targets[row] + 0; this.page(action); }
		else if (action == 'joint_attack') { this.negotiated = true; this.send(action,'attack_notice'); }
		else if (action == 'pact') { this.send(action,'pact_notice'); }
		else if (action == 'share_maps') {
			this.waiting = {event:'share_pact_maps',next:'map_upload'};
			const peer = this.peer + 0; const turn = this.turn + 0;
			this.p.game.event('share_pact_maps',{peer:peer,turn:turn});
		}
		else if (action == 'offer_treaty') { this.send(action,'offer_treaty'); }
		else if (action == 'truce') { this.send(action,'truce_notice'); }
		else if (action == 'treaty') { this.send(action,'business'); }
		else if (action == 'close') { this.send(action,'done'); }
		else { this.page(action); }
	},
	send: (action,next) => {
		const request = {action:action};
		request.peer = this.peer; request.unit_id = this.unit_id; request.turn = this.turn;
		request.expected = this.p.game.get_relationship(this.caller,this.peer);
		request.give = this.gift == null ? (0-1) : this.gift.id;
		request.receive = this.gain == null ? (0-1) : this.gain.id;
		request.target = this.target == null ? (0-1) : this.target;
		this.waiting = {event:'contact_research',action:action,next:next};
		this.p.game.event('contact_research',request);
	},
	on_show: () => { this.active = true; },
	on_hide: () => { this.active = false; this.waiting = null; },
};
