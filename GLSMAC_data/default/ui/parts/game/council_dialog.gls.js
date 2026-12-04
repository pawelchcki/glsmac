return (p, show, close, submit) => {
	const game = p.game;
	const cancel = (index) => { close(true); };
	const notice = (text) => {
		show({id: 'protocol', title: 'Protocol Director', message: text, rows: [], buttons: [{label: 'OK', run: cancel}], escape: cancel});
	};
	const agenda = () => {
		const actor = game.get_player().id; const state = game.council.view(actor);
		if (!state.eligible) { notice('You must possess the comm frequencies of all active players to call the Planetary Council.'); return; }
		const turn = game.get_turn(); const rows = [];
		for (motion of state.agenda) { rows :+ (motion.label + (motion.effect == '' || motion.effect == motion.label ? '' : '   ' + motion.effect)); }
		const confirm = (index) => {
			const motion = state.agenda[index]; const reason = game.council.validate(actor, turn, state.revision, 'open', motion.id);
			if (#is_defined(reason)) { notice(reason); return; }
			submit('council_action', {turn: turn, revision: state.revision, action: 'open', value: motion.id});
		};
		show({id: 'agenda', title: 'Protocol Director', message: 'Select a proposal for the Planetary Council.', rows: rows,
			buttons: [{label: 'OK', run: confirm}, {label: 'Cancel', run: cancel}], escape: cancel});
	};
	const board = (state) => {
		const actor = game.get_player().id; const turn = game.get_turn();
		const command = (action, value) => { submit('council_action', {turn: turn, revision: state.revision, action: action, value: value}); };
		const name = (id) => { return game.get_player(id).get_faction().identity[0] + ''; };
		const seats = []; let own_vote = 0; let governor_seat = (0 - 1);
		for (seat of state.seats) {
			const vote = seat.vote; let marker = '';
			if (vote > 0) { marker = name(vote - 1); }
			if (vote == (0 - 1)) { marker = 'Yea'; }
			if (vote == (0 - 2)) { marker = 'Nay'; }
			if (vote == (0 - 3)) { marker = 'Abstain'; }
			if (state.governor == seat.id) { governor_seat = #sizeof(seats); }
			const identity = game.get_player(seat.id).get_faction().identity;
			seats :+ {name: name(seat.id), title: identity[4] + '', weight: #to_string(seat.weight) + (seat.weight == 1 ? ' vote' : ' votes'), vote: marker};
			if (seat.id == actor) { own_vote = vote; }
		}
		if (governor_seat >= 0) {
			const center = #sizeof(seats) / 2; const old = seats[center]; const governor = seats[governor_seat];
			seats[center] = governor; seats[governor_seat] = old;
		}
		let title = 'Planetary Council'; let effect = '';
		for (motion of state.agenda) { if (motion.id == state.proposal) { title = motion.label + ''; effect = motion.effect + ''; } }
		if (state.proposal == 1) { effect = 'Victory: ' + name(state.convener); }
		const tallies = [];
		if (state.proposal == 0) {
			for (id of state.candidates) { tallies :+ (name(id) + ': ' + #to_string(state.totals[id])); }
			effect = '';
		} else {
			tallies :+ ('Yea: ' + #to_string(state.yea)); tallies :+ ('Nay: ' + #to_string(state.nay));
		}
		let message = state.proposal == 0 ? 'Elect Planetary Governor' : 'Yea ' + #to_string(state.yea) + ' / Nay ' + #to_string(state.nay);
		const buttons = [];
		if (state.phase == 'result') {
			if (state.proposal == 0 && state.governor >= 0 && state.outcome > 0) { message = name(state.governor) + ' Elected'; }
			else if (state.proposal == 1 && state.winner >= 0) { message = 'Victory: ' + name(state.winner) + '!!!'; }
			else { message = state.outcome > 0 ? 'Measure Passes' : (state.proposal == 1 ? 'Measure Fails (3/4 Needed)' : 'Measure Fails'); }
			if (state.convener == actor || game.get_player(state.convener).type == 'computer') {
				buttons :+ {label: 'OK', run: (index) => { command('ack', 0); }};
			} else { message += '     Waiting for the convener'; }
		} else {
			if (own_vote == 0 && state.proposal == 0) {
				buttons :+ {label: 'Vote', run: (index) => {
					const rows = ['Abstain']; const values = [(0 - 3)];
					for (id of state.candidates) { rows :+ name(id); values :+ (id + 1); }
					const count = #sizeof(rows); const footer = 22 * count + 14;
					const picker = {left:183,top:443 - 11 * count,width:655,height:footer + 20,stride:22};
					const back = (unused) => { board(game.council.view(actor)); };
					show({id: 'candidates', title: 'Eligible Candidates', message: 'Cast your vote for Planetary Governor.', rows: rows,picker:picker,
						buttons: [{label: 'OK',bounds:[1,footer,324,20],run: (i) => { command('vote', values[i]); }},
							{label: 'Cancel',bounds:[331,footer,324,20],run: back}], escape: back});
				}};
			}
			if (own_vote == 0 && state.proposal != 0) {
				buttons :+ {label: 'Yea', run: (index) => { command('vote', (0 - 1)); }};
				buttons :+ {label: state.governor == actor ? 'Veto' : 'Nay', run: (index) => { command('vote', (0 - 2)); }};
				buttons :+ {label: 'Abstain', run: (index) => { command('vote', (0 - 3)); }};
			}
			if (own_vote != 0) { message += '     Waiting for votes'; }
		}
		const hud = {width:487,height:78,bottom:92};
		let index = 0;
		for (button of buttons) {
			const count = #sizeof(buttons); const stride = (hud.width + 3) / count;
			button.bounds = [index * stride,58,count == 1 ? hud.width : stride - 3,20]; index++;
		}
		show({id: state.phase, title: title, message: message, effect:effect, tallies:tallies,hud:hud, seats: seats, governor_seat: governor_seat, rows: [], buttons: buttons});
	};
	const incoming = (vote) => {
		const convener = vote.incoming_convener; const turn = game.get_turn();
		const leader = game.get_player(convener).get_faction().identity;
		show({id: 'incoming_council', title: 'Protocol Director', message: '', lines:[leader[4] + ' ' + leader[0] + ' convenes the Planetary Council!','Agenda:','Elect Planetary Governor'], rows: [],
			buttons: [{label: 'OK', run: (index) => { submit('council_action', {turn: turn, revision: vote.revision, action: 'incoming', value: convener}); }}]});
	};
	const welcome = (done) => {
		show({id:'governor',title:'Planetary Governor',message:'',lines:[
			'You have been elected Planetary Governor! As Governor, you hold',
			'an executive veto in the Planetary Council which can block all but',
			'a unanimous vote of the remaining members. You gain +1 energy',
			'in commerce transactions at each base, from the increased',
			'commerce global agencies bring to your bases. Your planetary',
			'bureaucracy, the nominal world government, provides you with',
			'infiltrator information on each of the other factions.'
		],rows:[],buttons:[{label:'OK',run:done}]});
	};
	return {agenda: agenda, board: board, notice: notice, incoming: incoming,welcome:welcome};
};
