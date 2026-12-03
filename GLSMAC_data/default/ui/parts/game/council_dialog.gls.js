return (p, show, close, submit) => {
	const game = p.game;
	const cancel = (index) => { close(true); };
	const notice = (text) => {
		show({id: 'protocol', title: 'Protocol Director', message: text, rows: [], buttons: [{label: 'OK', run: cancel}], escape: cancel});
	};
	const agenda = () => {
		const actor = game.get_player().id; const state = game.council.view(actor);
		if (!state.eligible) { notice('You need the comm frequencies of all active factions to call the Council.'); return; }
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
			seats :+ {name: name(seat.id), weight: #to_string(seat.weight) + (seat.weight == 1 ? ' vote' : ' votes'), vote: marker};
			if (seat.id == actor) { own_vote = vote; }
		}
		if (governor_seat >= 0) {
			const center = #sizeof(seats) / 2; const old = seats[center]; const governor = seats[governor_seat];
			seats[center] = governor; seats[governor_seat] = old;
		}
		let title = 'Planetary Council';
		for (motion of state.agenda) { if (motion.id == state.proposal) { title = motion.label + ''; } }
		let message = state.proposal == 0 ? 'Elect Planetary Governor' : 'Yea ' + #to_string(state.yea) + ' / Nay ' + #to_string(state.nay);
		const buttons = [];
		if (state.phase == 'result') {
			if (state.proposal == 0 && state.governor >= 0 && state.outcome > 0) { message = name(state.governor) + ' Elected'; }
			else if (state.proposal == 1 && state.winner >= 0) { message = 'Victory: ' + name(state.winner) + '!'; }
			else { message += state.outcome > 0 ? '     Measure Passes' : (state.proposal == 1 ? '     Measure Fails (3/4 Needed)' : '     Measure Fails'); }
			if (state.convener == actor || game.get_player(state.convener).type == 'computer') {
				buttons :+ {label: 'OK', run: (index) => { command('ack', 0); }};
			} else { message += '     Waiting for the convener'; }
		} else {
			if (own_vote == 0 && state.proposal == 0) {
				buttons :+ {label: 'Vote', run: (index) => {
					const rows = ['Abstain']; const values = [(0 - 3)];
					for (id of state.candidates) { rows :+ name(id); values :+ (id + 1); }
					const back = (unused) => { board(game.council.view(actor)); };
					show({id: 'candidates', title: 'Eligible Candidates', message: 'Cast your vote for Planetary Governor.', rows: rows,
						buttons: [{label: 'OK', run: (i) => { command('vote', values[i]); }}, {label: 'Cancel', run: back}], escape: back});
				}};
			}
			if (own_vote == 0 && state.proposal != 0) {
				buttons :+ {label: 'Yea', run: (index) => { command('vote', (0 - 1)); }};
				buttons :+ {label: state.governor == actor ? 'Veto' : 'Nay', run: (index) => { command('vote', (0 - 2)); }};
				buttons :+ {label: 'Abstain', run: (index) => { command('vote', (0 - 3)); }};
			}
			if (own_vote != 0) { message += '     Waiting for votes'; }
		}
		show({id: state.phase, title: title, message: message, seats: seats, governor_seat: governor_seat, rows: [], buttons: buttons});
	};
	const incoming = (vote) => {
		const convener = vote.incoming_convener; const turn = game.get_turn();
		const leader = game.get_player(convener).get_faction().identity;
		show({id: 'incoming_council', title: 'Protocol Director', message: leader[4] + ' ' + leader[0] + ' calls an election for Planetary Governor.', rows: [],
			buttons: [{label: 'OK', run: (index) => { submit('council_action', {turn: turn, revision: vote.revision, action: 'incoming', value: convener}); }}]});
	};
	return {agenda: agenda, board: board, notice: notice, incoming: incoming};
};
