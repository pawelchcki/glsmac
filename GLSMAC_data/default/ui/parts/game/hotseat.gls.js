return (p) => {
	const game = p.game;
	if (#typeof(game.hotseat_status) != 'Callable' || !game.hotseat_status().enabled) { return; }
	let cover = null; let field = null; let pending = null; let saving = false;
	const handoff = () => {
		const status = game.hotseat_status();
		if (!status.covered) { return; }
		if (cover != null) { cover.remove(); }
		const slot = status.seat; const player = game.get_player(slot);
		const identity = player.get_faction().identity; const leader = identity[0] + '';
		const full_name = #trim(identity[4] + ' ' + leader) + ' of the ' + identity[2];
		pending = null; saving = false;
		// Opaque full-viewport surface hides the old and new recipient HUD,
		// including menu captions above and below the central password prompt.
		cover = p.ui.root.window({left:0,right:0,top:0,bottom:0,header_height:0,background:'black',blocker:'black',zindex:0.95});
		if (#is_defined(cover.presentation_role)) { cover.presentation_role('dialog','game.hotseat.handoff'); }
		const panel = cover.panel({class:'default-panel',align:'center',width:670,height:240});
		panel.text({class:'popup-header-text',align:'top center',top:3,text:'HOTSEAT/EMAIL MULTIPLAYER'});
		const title = panel.text({class:'game-popup-text',align:'top center',top:38,text:'NEXT PLAYER TURN'});
		panel.text({class:'game-popup-text',align:'top center',top:69,text:full_name});
		panel.text({class:'game-popup-text',align:'top center',top:102,text:'Mission Year ' + #to_string(game.get_year())});
		const prompt = panel.text({class:'game-popup-text',left:14,top:136,text:status.first ? 'Enter a new password (optional)' : 'Enter password'});
		field = panel.input({class:'popup-input',left:235,top:132,width:421,height:24,max_length:128,masked:true});
		const submit = () => {
			if (cover == null || saving) { return; }
			const value = field.read_secret();
			if (status.first && pending == null && value != '') {
				pending = value; title.text = 'Please Verify New Password'; prompt.text = 'Enter your new password again';
				field.value = ''; return;
			}
			let accepted = false;
			try { accepted = game.open_hotseat(slot,game.get_turn(),pending == null ? value : pending,value); }
			catch { : (err) => { prompt.text = err.reason; return; } }
			if (accepted) { pending = null; field.value = ''; cover.remove(); cover = null; return; }
			if (status.first) { pending = null; title.text = 'NEXT PLAYER TURN'; }
			prompt.text = status.first ? 'Passwords did not match. Enter a new password.' : 'Incorrect password';
			field.select_all();
		};
		field.on('input',() => { submit(); return true; });
		panel.button({class:'game-popup-button',left:337,top:190,width:323,height:20,text:'OK'}).on('click',() => { submit(); return true; });
		panel.button({class:'game-popup-button',left:9,top:190,width:322,height:20,text:'Save and Exit'}).on('click',() => {
			if (saving || cover == null) { return true; }
			saving = true;
			#include('save_game')(p,leader + ' of the ' + identity[2] + ', ' + #to_string(game.get_year()) + '.SAV',(name) => {
				saving = false;
				if (name != null) { p.glsmac.exit(); }
			});
			return true;
		});
		cover.on('keydown',(e) => { if (!saving && e.code == 'ENTER' && e.modifiers == {}) { submit(); } return true; });
	};
	p.modules.menu.menus.left_menu.el.listen(game,'hotseat_handoff',handoff);
	handoff();
};
