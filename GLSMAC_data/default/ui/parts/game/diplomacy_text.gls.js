// Concise descriptions of the observed offers. Only choices offered by the
// authoritative session appear, in the order returned by that session.
const messages = {
	incoming: 'Incoming transmission. Open the channel?',
	greeting: 'Your commlink channel is open.',
	maps: 'Exchange maps of Planet?',
	treaty: 'Shall we sign a Treaty of Friendship?',
	treaty_ack: 'A Treaty of Friendship has been signed.',
	commerce: 'Factions with a Treaty of Friendship can engage in commerce.',
	business: 'Do you have further business?',
	proposal: 'What do you propose?',
	gift: 'What would you like to give?',
	energy_amount: 'Select the amount of energy credits to transfer.',
	pact_terms: 'On what terms do you propose a Pact?',
	blood_truce: 'Shall we end the Vendetta and declare a Blood Truce?',
	truce_ack: 'A Blood Truce is in effect.',
	battle_maps: 'Exchange maps to coordinate battle plans?', battle_deferred: 'Our joint battle plans are deferred.',
	demand: 'Send your research data in exchange for peace.', expenses: 'We cannot afford 25 credits. Will you transmit the data anyway?',
	reciprocal: 'We cannot release the requested research data.', pact_cancel: 'Do you wish to dissolve the Pact?',
	gift_unit: 'Select a unit to transfer.', gift_base: 'Select a base to transfer.', some_research: 'Select research data to transmit.',
	gift_received: 'Your gift has been received.', pact_accepted: 'The Pact is accepted.', pact_maps: 'Our factions will share maps.',
	pact_summary: 'Our factions have sworn a Pact.', pact_refused: 'Your proposal for a Pact is refused.',
	threat_reply: 'Your demand has been rejected.', farewell: 'This transmission is ending.',
	pact_retained: 'Our Pact remains in force.', pact_dissolved: 'The Pact has been dissolved.',
	withdrawal: 'Units will withdraw from former Pact territory.',
	territory_withdraw: 'We will withdraw our units from your territory.',
	territory_refused: 'Our units will remain where they are.',
	joint_attack: 'Select the faction you wish to attack.', joint_terms: 'Discuss terms for a joint attack.',
	joint_price: 'Transmit research data in exchange for a joint attack?', joint_accepted: 'Your joint attack has been agreed.',
	call_off_vendetta: 'Select the faction whose Vendetta should end.', call_off_pledge: 'A truce has been pledged.',
	call_off_refused: 'The other faction refuses to end the Vendetta.', loan_terms: 'How will you repay the loan?',
	confirm_vendetta: 'Declare Vendetta against this faction?', confirm_treaty_cancel: 'Cancel the Treaty of Friendship?',
	confirm_surrender: 'Surrender to this faction?', vendetta_declared: 'Vendetta has been declared.',
	treaty_cancelled: 'The Treaty of Friendship has ended.', surrendered: 'Your surrender has been accepted.',
};
const labels = {
	open_channel: 'Switch to main viewscreen', close_channel: 'Close the channel', decline: 'Decline', exchange: 'Agree to exchange technologies',
	share_maps: 'Exchange maps', transmit: 'Transmit the data', expenses: 'Request 25 credits for expenses',
	reciprocal: 'Request research data in exchange', accept: 'Accept', end_call: 'End call', proposal: 'I have a proposal',
	cancel_pact: 'Cancel Pact', battle_plans: 'Coordinate battle plans', call_off_vendetta: 'Call off Vendetta',
	protest_territory: 'Request withdrawal of units from our territory',
	cancel: 'Cancel', gift: 'Offer a gift', pact: 'Propose a Pact', loan: 'Request an energy loan', joint_attack: 'Propose a joint attack',
	gift_research: 'Give all research data', gift_energy: 'Give energy credits', goodwill: 'Offer a Pact in goodwill',
	threat: 'Demand a Pact', insist: 'Insist on a trade',
	buy_frequency: 'Purchase the comm frequency for 10 credits', some_research: 'Give some research data',
	gift_unit: 'Give a unit', gift_base: 'Give a base', retain: 'Retain the Pact', dissolve: 'Dissolve the Pact',
	loan_payments: 'Offer scheduled energy payments', name_price: 'Ask their price',
	confirm: 'Confirm', cancel_treaty: 'Cancel Treaty of Friendship', propose_treaty: 'Propose a Treaty of Friendship',
	declare_vendetta: 'Declare Vendetta', offer_truce: 'Offer Blood Truce', surrender: 'Offer surrender',
};
const words = (value) => {
	let result = '';
	for (part of #split(value, '_')) {
		if (result != '') { result += ' '; }
		result += part;
	}
	return result;
};
const relationship = (flags) => {
	if (flags % 2 == 1) { return 'PACT'; }
	if ((flags / 16) % 2 == 1) { return 'VENDETTA'; }
	if ((flags / 2) % 2 == 1) { return 'TREATY'; }
	if ((flags / 4) % 2 == 1) { return 'TRUCE'; }
	return '';
};
const tech = (game, id) => {
	const entries = game.get('technology_rules');
	if (#is_defined(entries) && #typeof(id) == 'Int' && id >= 0 && id < #sizeof(entries)) { return entries[id].name + ''; }
	return 'research data';
};
return {
	relationship: relationship,
	message: (game, view) => {
		const stage = view.stage;
		if (stage == 'barter') { return 'Exchange ' + tech(game, view.requested_tech) + ' for ' + tech(game, view.offered_tech) + '?'; }
		if (stage == 'acquisition') { return 'Your faction has acquired ' + tech(game, view.offered_tech) + '.'; }
		if (stage == 'appeal') { return 'Will you send us your ' + tech(game, view.requested_tech) + ' research?'; }
		if (stage == 'frequency') { return 'Purchase the comm frequency of ' + game.get_player(view.target).get_faction().identity[0] + '?'; }
		if (stage == 'loan_offer') { return 'Borrow ' + #to_string(view.loan) + ' energy credits? Repay ' + #to_string(view.installment) + ' credits per year for 100 years.'; }
		return #is_defined(messages[stage]) ? messages[stage] : words(stage);
	},
	choice: (game, view, id) => {
		if (id == 'transmit') { return 'Transmit ' + tech(game, view.requested_tech); }
		if (id == 'reciprocal') { return 'Request ' + tech(game, view.offered_tech) + ' in exchange'; }
		if (#is_defined(labels[id])) { return labels[id]; }
		const parts = #split(id, '_');
		if (#sizeof(parts) == 2 && parts[0] == 'target') { return game.get_player(#to_int(parts[1])).get_faction().identity[0] + ''; }
		if (#sizeof(parts) == 2 && parts[0] == 'energy') { return parts[1] + ' energy credits'; }
		if (#sizeof(parts) == 2 && parts[0] == 'tech') { return tech(game, #to_int(parts[1])); }
		if (#sizeof(parts) == 2 && parts[0] == 'unit') {
			const unit = game.get_um().get_unit(#to_int(parts[1])); return unit.get_def().name + ' (' + #to_string(unit.tile.x) + ', ' + #to_string(unit.tile.y) + ')';
		}
		if (#sizeof(parts) == 2 && parts[0] == 'base') {
			for (base of game.get_bm().get_bases()) { if (base.id == #to_int(parts[1])) { return base.name + ''; } }
		}
		return words(id);
	},
};
