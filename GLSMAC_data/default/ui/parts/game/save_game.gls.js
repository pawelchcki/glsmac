return (p, previous, on_close, on_restart, from_root) => {
	const owner = p.game.get_player(); const turn = p.game.get_turn();
	let restart = false;
	let name = previous; let warning = null; let closed = false;
	if (name == '' && #typeof(owner.name) == 'String' && #typeof(p.game.get_year) == 'Callable') {
		let stem = owner.name + '';
		if (#typeof(owner.get_faction) == 'Callable') {
			const identity = owner.get_faction().identity;
			if (#typeof(identity) == 'Array' && #sizeof(identity) > 2 && identity[0] != '' && identity[2] != '') {
				stem = identity[0] + ' of the ' + identity[2];
			}
		}
		name = stem + ', ' + #to_string(p.game.get_year()) + '.SAV';
	}
	const live = () => { return !closed && p.game.get_player().id == owner.id && p.game.get_turn() == turn; };
	const compact = #typeof(p.ui.get_width) == 'Callable' && p.ui.get_width() == 800 && p.ui.get_height() == 600 &&
		#typeof(on_restart) != 'Callable' && from_root != true;
	const layout = #js_call('ui/world-layout','fileSelector',{width:p.ui.get_width(),height:p.ui.get_height()});
	const outline = compact ? {left:242,top:(0-30),width:316,height:392} : layout.outline;
	const frame = p.ui.root.window(outline + {class:'default-panel',align:'top left',header_height:0,
		zindex:0.98,blocker:'rgba(0,0,0,120)'});
	if (#is_defined(frame.presentation_role)) { frame.presentation_role('dialog','game.save'); }
	const dismiss = () => { if (warning != null) { warning.remove(); warning = null; } };
	const finish = (saved) => {
		if (!closed) { closed = true; dismiss(); frame.remove(); on_close(saved); }
	};
	frame.text({class:'popup-header-text',align:'top center',top:8,text:'SAVE GAME'});
	const extra = #typeof(on_restart) == 'Callable';
	const body = frame.panel({left:5,right:5,top:32,bottom:extra ? 105 : 78});
	if (extra) {
		const toggle = frame.button({class:'popup-button',text:'Restart after saving',left:8,right:8,bottom:76,height:20});
		toggle.on('click',() => { restart = !restart; toggle.active = restart; return true; });
	}
	const area = body.scrollview({left:0,right:0,top:0,bottom:0,has_hscroll:false,vscroll_class:'default-scroll-v'});
	const filename = compact ? {left:8,right:8,bottom:48,height:20} : layout.filename;
	const field = frame.input(filename + {class:'popup-input',max_length:255,value:name});
	const replace_name = (text) => { field.value = text; if (#is_defined(field.select_all)) { field.select_all(); } };
	let folder = from_root == true ? 'root' : 'saves'; let list = null;
	const browse = (initial) => {
		if (list != null) { list.remove(); }
		const rows = [['..','..']]; let selected = '..';
		if (folder == 'root') { rows :+ ['saves','saves']; }
		else {
			if ((from_root == true || compact) && folder == 'saves') { rows :+ ['auto','auto']; if (!compact) { selected = 'auto'; } }
			if (#typeof(p.game.list_saves) == 'Callable') {
				const files = folder == 'auto' ? p.game.list_saves(true) : p.game.list_saves();
				for (file of files) { rows :+ [file + '',file + '']; if (file == name) { selected = file; } }
			}
		}
		list = area.choicelist({left:0,right:16,top:0,height:#sizeof(rows) * 22,keyboard:true,
			itemclass:'popup-list-button',itemheight:21,itempadding:1,items:rows});
		list.value = selected;
		replace_name(initial ? name : selected);
		list.on('select',(e) => {
			if (e.value != '..' || from_root == true || (compact && folder == 'auto')) { replace_name(e.value); }
			return true;
		});
	};
	browse(true);
	const error_line = frame.text({class:'popup-text',align:'bottom left',left:8,bottom:30,text:''});
	const write = (value, replace) => {
		if (!live()) { return; }
		let saved = null;
		try { saved = p.game.save_game(value,replace); } catch { : (err) => { error_line.text = err.reason; } }
		if (saved != null) { finish(saved); if (restart) { on_restart(saved); } }
	};
	const submit = () => {
		if (!live() || warning != null) { return; }
		const value = field.value; let exists = null;
		if (from_root == true || compact) {
			if (folder == 'root') {
				if (value == 'saves') { folder = 'saves'; browse(false); }
				else { error_line.text = 'Choose the saves folder.'; }
				return;
			}
			if (value == '..') { folder = compact || folder == 'auto' ? 'saves' : 'root'; browse(false); return; }
			if (folder == 'saves' && value == 'auto') { folder = 'auto'; browse(false); return; }
			if (folder == 'auto') { error_line.text = 'Choose the saves folder for a turn file.'; return; }
		}
		try { exists = p.game.has_save(value); } catch { : (err) => { error_line.text = err.reason; } }
		if (exists == null) { return; }
		if (!exists) { write(value,false); return; }
		const w = p.ui.root.window({class:'default-panel',align:'center',width:502,height:291,header_height:0,
			zindex:0.99,blocker:'rgba(0,0,0,80)'});
		warning = w;
		if (#is_defined(w.presentation_role)) { w.presentation_role('dialog','game.save.overwrite'); }
		w.text({class:'popup-header-text',align:'top center',top:10,text:'WARNING'});
		w.text({class:'popup-text',align:'top center',top:38,text:value + ' already exists. Overwrite?'});
		w.button({class:'popup-button',text:'OK',left:10,top:67,width:237,height:20}).on('click',() => {
			if (live() && warning == w) { dismiss(); write(value,true); } return true;
		});
		w.button({class:'popup-button',text:'Cancel',left:253,top:67,width:237,height:20}).on('click',() => {
			if (warning == w) { dismiss(); } return true;
		});
		w.on('keydown',(e) => { if (warning == w && e.code == 'ESCAPE') { dismiss(); } return true; });
	};
	field.on('input',() => { submit(); return true; });
	const ok = compact ? {left:10,bottom:24,width:146,height:18} : layout.ok;
	const cancel = compact ? {left:159,bottom:24,width:147,height:18} : layout.cancel;
	frame.button(ok + {class:'popup-button',text:compact ? 'OK' : 'SAVE'}).on('click',() => { submit(); return true; });
	frame.button(cancel + {class:'popup-button',text:'CANCEL'}).on('click',() => {
		if (warning == null) { finish(null); } return true;
	});
	frame.on('keydown',(e) => {
		if (warning == null && e.modifiers == {}) {
			if (e.code == 'ESCAPE') { finish(null); } else if (e.code == 'ENTER') { submit(); }
		}
		return true;
	});
	frame.listen(p.game,'turn',() => { finish(null); });
	return {close:() => { finish(null); }};
};
