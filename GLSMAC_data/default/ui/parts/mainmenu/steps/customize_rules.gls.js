return (i) => {
	const source = #include('../../../../game/research_dialog').load_rules(i.glsmac);
	const state = {blind: i.settings.global.rules.get_blind_research(), do_or_die:false, classic:false, generation: 0, confirm: null};
	if (#typeof(i.settings.global.rules.get_do_or_die) == 'Callable') { state.do_or_die = i.settings.global.rules.get_do_or_die(); }
	if (#typeof(i.settings.global.rules.get_classic_governors) == 'Callable') { state.classic = i.settings.global.rules.get_classic_governors(); }
	i.popup.show({
		title: source.caption, width: 520, height: 220,
		generator: (body) => {
			state.generation = state.generation + 1; const generation = state.generation;
			const check = body.button({class: 'popup-button', text: state.blind ? 'X' : '', left: 15, top: 18, width: 26, height: 26});
			const label = body.button({class: 'popup-button', text: source.blind, left: 50, right: 15, top: 18, height: 26, textalign: 'left center'});
			const toggle = (e) => { if (state.generation == generation) { state.blind = !state.blind; check.text = state.blind ? 'X' : ''; } return true; };
			check.on('click', toggle); label.on('click', toggle);
			let do_check = null;
			if (#typeof(i.settings.global.rules.get_do_or_die) == 'Callable') {
				do_check = body.button({class:'popup-button',text:state.do_or_die ? 'X' : '',left:15,top:50,width:26,height:26});
				const do_label = body.button({class:'popup-button',text:source.do_or_die,left:50,right:15,top:50,height:26,textalign:'left center'});
				const select = (e) => { if (state.generation == generation) { state.do_or_die = !state.do_or_die; do_check.text = state.do_or_die ? 'X' : ''; } return true; };
				do_check.on('click',select); do_label.on('click',select);
			}
			let classic = null;
			if (#typeof(i.settings.global.rules.get_classic_governors) == 'Callable') {
				classic = body.button({class:'popup-button',text:state.classic ? 'X' : '',left:15,top:82,width:26,height:26});
				const label = body.button({class:'popup-button',text:'Classic city Governor priorities',left:50,right:15,top:82,height:26,textalign:'left center'});
				const toggle = () => { if (state.generation == generation) { state.classic = !state.classic; classic.text = state.classic ? 'X' : ''; } return true; };
				classic.on('click',toggle); label.on('click',toggle);
			}
			const reset = body.button({class: 'popup-button', text: source.reset, align: 'bottom center', bottom: 55, left: 120, right: 120, height: 26});
			reset.on('click', (e) => { if (state.generation == generation) { state.blind = true; check.text = 'X'; state.classic = false; if (classic != null) { classic.text = ''; } state.do_or_die = false; if (do_check != null) { do_check.text = ''; } } return true; });
			const ok = body.button({class: 'popup-button', text: source.labels.ok, align: 'bottom left', left: 25, bottom: 15, width: 200, height: 26, is_ok: true});
			const cancel = body.button({class: 'popup-button', text: source.labels.cancel, align: 'bottom right', right: 25, bottom: 15, width: 200, height: 26, is_cancel: true});
			const confirm = () => {
				if (state.generation != generation) { return true; }
				i.pending_research_blind = state.blind; i.pending_do_or_die = state.do_or_die; i.pending_classic_governors = state.classic; state.generation = state.generation + 1;
				i.steps.select_faction(i); return true;
			};
			state.confirm = confirm;
			ok.on('click', (e) => { return confirm(); });
			cancel.on('click', (e) => { if (state.generation == generation) { state.generation = state.generation + 1; i.popup.back(); } return true; });
			body.on('remove', () => { if (state.generation == generation) { state.generation = state.generation + 1; } });
		},
		on_keydown: (e) => { if (e.modifiers == {} && e.code == 'ENTER' && state.confirm != null) { return state.confirm(); } return false; },
	});
};
