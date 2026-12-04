// The same selector is mounted over the title and over a running map.
return (glsmac, previous, on_close, hotseat_only, from_title) => {
	const ui = glsmac.ui; const game = glsmac.game;
	const compact = #typeof(ui.get_width) == 'Callable' && ui.get_width() == 800 && ui.get_height() == 600;
	let window = null; let field = null; let listing = null;
	let automatic = false; let closed = false; let selected = previous;
	const remove = () => { if (window != null) { window.remove(); window = null; } };
	const close = () => { if (!closed) { closed = true; remove(); on_close(selected); } };
	const frame = (width, height, role) => {
		remove();
		window = ui.root.window({class:'default-panel', align:'center', width:width, height:height,
			header_height:0, zindex:0.98, blocker:'rgba(0,0,0,100)'});
		if (#is_defined(window.presentation_role)) { window.presentation_role('dialog',role); }
		return window;
	};
	const button = (w, text, left, width, act) => {
		w.button({class:'popup-button', text:text, align:'bottom left', left:left, bottom:10, width:width, height:20}).on('click',() => {
			if (!closed && window == w) { act(); } return true;
		});
	};
	const keys = (w, ok, cancel) => {
		w.on('keydown',(e) => {
			if (!closed && window == w && e.modifiers == {}) {
				if (e.code == 'ESCAPE') { cancel(); } else if (e.code == 'ENTER') { ok(); }
			}
			return true;
		});
	};
	const failure = (reason) => {
		const w = frame(682,181,'game.load.error');
		w.text({class:'popup-header-text',align:'top center',top:10,text:'LOAD ERROR'});
		w.text({class:'popup-panel-text',align:'top center',top:55,text:'ERROR READING FILE'});
		w.text({class:'popup-text',align:'top center',top:80,text:reason});
		button(w,'OK',10,662,close); keys(w,close,close);
	};
	const summary = () => {
		if (selected == '') { return; }
		let record = null;
		try { record = game.inspect_save(selected,automatic,true); } catch { : (err) => { failure(err.reason); } }
		if (record == null) { return; }
		if (hotseat_only == true && record.hotseat != true) { failure('Select a multiplayer saved game.'); return; }
		const ok = () => {
			remove();
			try { glsmac.load_game(selected,automatic); } catch { : (err) => { failure(err.reason); } }
			if (window == null) { closed = true; on_close(selected); }
		};
		if (compact && from_title == true && record.hotseat != true && record.edition != 'classic') {
			const w = frame(473,237,'game.load.summary');
			const guarded = () => { if (!closed && window == w) { ok(); } };
			#include('compact_load_summary')(w,record,guarded,close); keys(w,guarded,close); return;
		}
		if (from_title == true || hotseat_only == true) { ok(); return; }
		const w = frame(680,300,'game.load.summary');
		w.text({class:'popup-header-text',align:'top center',top:10,text:'LOAD GAME'});
		w.text({class:'popup-panel-text',align:'top center',top:56,text:record.difficulty});
		w.text({class:'popup-panel-text',align:'top center',top:88,text:#uppercase(record.leader)});
		w.text({class:'popup-panel-text',align:'top center',top:119,text:'Mission Year ' + #to_string(record.year)});

		button(w,'OK',12,325,ok); button(w,'Cancel',343,325,close); keys(w,ok,close);
	};
	let show = null;
	show = () => {
		const w = frame(320,381,'game.load');
		if (compact && from_title == true) { w.align = 'top left'; w.left = 249; w.top = 199; }
		w.text({class:'popup-header-text',align:'top center',top:6,text:'LOAD GAME'});
		const files = game.list_saves(automatic);
		const rows = [['..','..']];
		if (!automatic) { rows :+ ['auto','auto']; }
		let found = false;
		for (name of files) { rows :+ [name + '',name + '']; if (name == selected) { found = true; } }
		if (!found) { selected = #sizeof(files) > 0 ? files[0] + '' : ''; }
		const body = w.panel({left:6,right:5,top:34,bottom:63});
		const area = body.scrollview({left:0,right:0,top:0,bottom:0,has_hscroll:false,vscroll_class:'default-scroll-v'});
		listing = area.choicelist({left:0,right:16,top:0,height:#sizeof(rows) * 22,keyboard:true,
			itemclass:'popup-list-button',itemheight:21,itempadding:1,items:rows});
		listing.value = selected == '' ? '..' : selected;
		field = w.input({class:'popup-input',left:8,right:8,bottom:35,height:22,value:selected,max_length:255});
		if (#is_defined(field.select_all)) { field.select_all(); }
		const pick = () => {
			if (field.value != '') { selected = field.value; summary(); }
			else if (listing.value == 'auto') { automatic = true; selected = ''; show(); }
			else if (listing.value == '..' && automatic) { automatic = false; selected = ''; show(); }
		};
		listing.on('select',(e) => {
			selected = (e.value == '..' || e.value == 'auto') ? '' : e.value;
			field.value = selected; return true;
		});
		field.on('input',() => { if (field.value != '') { selected = field.value; summary(); } return true; });
		button(w,'OK',10,145,pick); button(w,'Cancel',164,145,close); keys(w,pick,close);
	};
	show();
	return {close:close};
};
