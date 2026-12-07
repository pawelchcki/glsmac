return (i) => {
	const files = i.glsmac.game.hotseat_saves();
	if (#sizeof(files) == 0) { i.popup.error('No saved Hotseat games.'); return; }
	const items = []; for (name of files) { items :+ [name + '', name + '']; }
	let list = null;
	i.popup.show({title: 'LOAD', width: 450, height: 280,
		generator: (body) => {
			list = body.choicelist({left: 10, top: 10, right: 10, keyboard: true, itemclass: 'popup-list-button', itemheight: 21, itempadding: 1, items: items, value: files[0]});
		}, buttons: [
			{style: {text: 'OK', is_ok: true, align: 'left'}, onclick: () => {
				const name = list.value; const saved = i.glsmac.game.inspect_save(name,false,true);
				if (saved.scenario_handoff == true) { i.glsmac.load_hotseat(name); return true; }
				i.popup.show({title: 'DIFFICULTY LEVEL: ' + #uppercase(saved.difficulty), width: 470, height: 162, generator: (body) => {
					body.text({class: 'popup-text', top: 14, left: 16, text: #uppercase(saved.leader)});

					body.text({class: 'popup-text', top: 72, left: 16, text: 'MISSION YEAR ' + #to_string(saved.year)});
				}, buttons: [
					{style: {text: 'OK', is_ok: true, align: 'left'}, onclick: () => { i.glsmac.load_hotseat(name); return true; }},
					{style: {text: 'Cancel', is_cancel: true, align: 'right'}, onclick: () => { i.popup.back(); return true; }},
				]}); return true;
			}},
			{style: {text: 'Cancel', is_cancel: true, align: 'right'}, onclick: () => { i.popup.back(); return true; }},
		]});
};
