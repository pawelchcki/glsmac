return (screen) => {
	const p = screen.p; const game = p.game; const base = screen.base;
	const turn = game.get_turn();
	const box = p.ui.root.window({class:'default-panel',align:'center',width:550,height:205,header_height:0,
		zindex:0.99,blocker:'rgba(0,0,0,90)'});
	let closed = false;
	const close = () => { if (!closed) { closed = true; box.remove(); } };
	box.listen(game,'turn',close); box.listen(screen.body,'remove',close);
	box.on('keydown',(key) => { if (key.code == 'ESCAPE') { close(); } return true; });
	const data = {turn:turn,base_id:base.id + 0,size:base.get_size(),production:base.get_production()};
	const submit = (kind) => {
		if (closed) { return; }
		if (screen.base == base && screen.is_open && game.get_turn() == turn && p.modules.menu.scenario_editor_enabled()) {
			data.kind = kind; game.event('edit_city',data);
		}
		close();
	};
	const title = (text) => { box.text({class:'base-screen-frame-title',align:'top center',top:10,text:text}); };
	const button = (text,y,act) => {
		box.button({class:'game-popup-button',left:8,right:8,top:y,height:24,text:text}).on('click',() => { act(); return true; });
	};
	const stock = () => {
		box.clear(); title('Set Minerals Accumulated');
		box.text({class:'base-screen-frame-text-important',left:20,top:51,text:'Minerals:'});
		const field = box.input({class:'popup-input',left:120,right:16,top:46,height:26,value:#to_string(data.production.minerals),max_length:5});
		if (#typeof(field.select_all) == 'Callable') { field.select_all(); }
		const commit = () => {
			let n = (0-1); try { n = #to_int(field.value); } catch { : (err) => {} }
			if (n >= 0 && n <= 32767 && #to_string(n) == field.value) { data.value = n; submit('minerals'); }
		};
		button('OK',103,commit); button('Cancel',133,close);
		field.on('input',() => { commit(); return true; });
	};
	title('Edit Base'); button('Increase Base Population',39,() => { submit('increase'); });
	button('Decrease Base Population',66,() => { if (data.size > 1) { submit('decrease'); } });
	button('Edit Minerals',93,stock);
	button('Edit Base Facilities',120,() => { close(); screen.sections.facilities.actions.edit(); });
	button('Cancel',153,close);
};
