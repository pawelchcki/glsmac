return (i) => {
	const source = #include('../../../../game/research_dialog').load_rules(i.glsmac);
	const custom = #include('../../../../game/custom_rules'); const standard = custom.standard;
	const rules = i.settings.global.rules;
	const state = {values:custom.values(rules), classic:false, generation:0, confirm:null};
	if (#is_defined(i.custom_rule_values)) { state.values = #clone(i.custom_rule_values); }
	state.values[9] = rules.get_blind_research();
	if (#typeof(rules.get_do_or_die) == 'Callable') { state.values[5] = rules.get_do_or_die(); }
	if (#typeof(rules.get_classic_governors) == 'Callable') { state.classic = rules.get_classic_governors(); }
	i.popup.show({
		title:source.caption, position:{align:'bottom right',right:9,bottom:9}, width:671, height:476,
		generator:(body) => {
			state.generation = state.generation + 1; const generation = state.generation;
			const checks = [];
			for (let n = 0; n < #sizeof(source.rows); n++) {
				const index = n + 0; const y = 8 + n * 22;
				const check = body.button({class:'popup-button',text:state.values[index] ? 'X' : '',left:7,top:y,width:18,height:18});
				const label = body.button({class:'popup-button',text:source.rows[index],left:28,right:5,top:y,height:19,textalign:'left center'});
				const toggle = () => {
					if (state.generation == generation) { state.values[index] = !state.values[index]; check.text = state.values[index] ? 'X' : ''; }
					return true;
				};
				check.on('click',toggle); label.on('click',toggle); checks :+ check;
			}
			let classic = null;
			if (#typeof(rules.get_classic_governors) == 'Callable') {
				classic = body.button({class:'popup-button',text:'Classic city Governor priorities',left:7,right:5,top:405,height:19});
				classic.active = state.classic;
				classic.on('click',() => { if (state.generation == generation) { state.classic = !state.classic; classic.active = state.classic; } return true; });
			}
			const reset = body.button({class:'popup-button',text:source.reset,align:'bottom left',bottom:3,left:4,width:214,height:20});
			reset.on('click',() => {
				if (state.generation == generation) {
					state.values = #clone(standard); state.classic = false; if (classic != null) { classic.active = false; }
					for (let n = 0; n < #sizeof(checks); n++) { checks[n].text = state.values[n] ? 'X' : ''; }
				}
				return true;
			});
			const ok = body.button({class: 'popup-button', text: source.labels.ok, align: 'bottom left', left: 225, bottom: 3, width: 214, height: 20, is_ok: true});
			const cancel = body.button({class: 'popup-button', text: source.labels.cancel, align: 'bottom right', right: 4, bottom: 3, width: 214, height: 20, is_cancel: true});
			const confirm = () => {
				if (state.generation != generation) { return true; }
				i.custom_rule_values = #clone(state.values); i.pending_custom_mask = custom.mask(state.values); i.pending_research_blind = state.values[9]; i.pending_do_or_die = state.values[5]; i.pending_classic_governors = state.classic; state.generation = state.generation + 1;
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
