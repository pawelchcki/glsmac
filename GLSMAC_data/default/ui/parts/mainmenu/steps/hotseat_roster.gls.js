return (i) => {
	const setup = i.smac_data.faction_setup();
	const factions = {}; const choices = [];
	for (faction of setup.factions) { factions[faction.id] = faction; }
	for (id of setup.base) { choices :+ [id + '', factions[id].values[1] + '']; }
	let choose = null;
	const confirm = (previous, id, name) => {
		const identity = factions[id].values;
		const seat = {id: id, name: name, label: #uppercase(identity[4] + ' ' + name + ' of the ' + identity[2])};
		const participants = previous + [seat];
		let more = false;
		i.popup.show({title: 'Hotseat/Play-by-Email', width: 640, height: 194,
			generator: (body) => {
				let y = 8;
				for (player of participants) { body.text({class: 'popup-text', left: 12, top: y, text: player.label}); y += 22; }
				body.text({class: 'popup-text', left: 12, top: 70, text: 'Add another human player?'});
				const no = body.button({class: 'popup-list-button', left: 12, right: 12, top: 98, height: 21, text: 'No'});
				const yes = body.button({class: 'popup-list-button', left: 12, right: 12, top: 121, height: 21, text: 'Yes'});
				no.active = true; no.on('click', () => { more = false; no.active = true; yes.active = false; return true; });
				yes.on('click', () => { more = true; no.active = false; yes.active = true; return true; });
			}, buttons: [{style: {text: 'OK', is_ok: true}, onclick: () => {
				if (#sizeof(participants) == 1) {
					if (more) { choose(participants); } else { i.popup.error('Choose a second human player.'); }
				} else if (more) { i.popup.error('Choose No to start this two-player game.'); }
				else {
					if (#is_defined(i.pending_custom_mask) && #typeof(i.settings.global.rules.set_custom_mask) == 'Callable') { i.settings.global.rules.set_custom_mask(i.pending_custom_mask); }
					i.settings.global.rules.set_blind_research(i.pending_research_blind);
					i.settings.global.rules.set_do_or_die(i.pending_do_or_die);
					i.settings.global.rules.set_classic_governors(i.pending_classic_governors);
					i.glsmac.start_hotseat(participants[0].id, participants[0].name, participants[1].id, participants[1].name);
				}
				return true;
			}}]});
	};
	choose = (participants) => {
		let list = null;
		i.popup.show({title: 'Select faction', width: 575, height: 222,
			generator: (body) => { list = body.choicelist({left: 10, top: 10, right: 10, keyboard: true, itemclass: 'popup-list-button', itemheight: 21, itempadding: 1, items: choices, value: choices[0][0]}); },
			buttons: [{style: {text: 'OK', is_ok: true}, onclick: () => {
				const id = list.value;
				for (seat of participants) { if (seat.id == id) { i.popup.error('Sorry, that faction has already been taken.'); return true; } }
				let field = null;
				const submit = () => { if (field.value == '') { return true; } confirm(participants, id, field.value + ''); return true; };
				i.popup.show({title: 'Leader name', width: 550, height: 100, generator: (body) => {
					field = body.input({class: 'popup-input', left: 12, right: 12, top: 14, height: 24, max_length: 23, value: factions[id].values[0]});
					field.on('input', submit);
				}, buttons: [{style: {text: 'OK', is_ok: true}, onclick: submit}]});
				return true;
			}}]});
	};
	choose([]);
};
