return (ui, owner, save, live, finish, submit) => {
	let window = null;
	const close = () => { if (window != null) { window.remove(); window = null; } };
	const done = () => { close(); finish(); };
	const create = (title, height) => {
		close();
		const w = ui.root.window({class:'default-panel', align:'center', width:420, height:height,
			header_height:0, zindex:0.99, blocker:'rgba(0,0,0,90)'});
		window = w;
		w.text({class:'base-screen-frame-title',align:'top center',top:10,text:title});
		w.on('keydown', (e) => { if (e.code == 'ESCAPE') { done(); } return true; });
		return w;
	};
	const button = (w,label,left,top,width,cb) => {
		const b = w.button({class:'game-popup-button',align:'top left',text:label,left:left,top:top,width:width,height:21});
		b.on('click',() => { if (window == w && live()) { cb(); } return true; }); return b;
	};
	const pick = (slot, previous, label) => {
		if (!save) { done(); if (previous.name != '') { submit(slot,previous,previous.name); } return; }
		const w = create('Name queue template',125);
		const input = w.input({class:'popup-input',left:18,right:18,top:44,height:26,value:label,max_length:64});
		button(w,'Cancel',213,86,188,done);
		button(w,'OK',18,86,188,() => {
			const name = input.value + ''; if (name == '') { return; }
			const confirm = create('Overwrite template?',138); let yes = false;
			const decline = button(confirm,'No',18,37,384,() => { yes = false; decline.active = true; accept.active = false; });
			const accept = button(confirm,'Yes',18,60,384,() => { yes = true; decline.active = false; accept.active = true; });
			decline.active = true;
			button(confirm,'OK',18,96,384,() => { done(); if (yes) { submit(slot,previous,name); } });
		});
	};
	const w = create(save ? 'Save current list to template' : 'Load template into list',267);
	for (let i = 0; i < 8; i++) {
		const slot = i + 0; const previous = owner.get_queue_template(slot);
		const label = previous.name == '' ? 'Template ' + #to_string(slot + 1) : previous.name;
		button(w,label,18,37 + slot * 23,384,() => { pick(slot,previous,label); });
	}
	button(w,'Cancel',18,228,384,done);
	return done;
};
