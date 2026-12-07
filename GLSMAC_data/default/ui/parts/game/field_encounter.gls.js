return (frame,p) => {
	frame.listen(p.game,'field_encounter',(e) => {
		const game = p.game; const um = game.get_um();
		if (p.modules.popup.is_shown() || !um.has_unit(e.unit_id) || !um.has_unit(e.target)) { return; }
		const actor = um.get_unit(e.unit_id); const target = um.get_unit(e.target); const turn = game.get_turn();
		const live = () => { return turn == game.get_turn() && um.has_unit(e.unit_id) && um.has_unit(e.target) &&
			um.get_unit(e.unit_id) == actor && um.get_unit(e.target) == target && actor.get_tile().is_adjactent_to(target.get_tile()); };
		const has = #include('../../../game/unit_abilities').has;
		const ask = (caption,lines,choices,cb) => {
			p.modules.popup.set('terraforming_replacement',{definition:{caption:caption,lines:lines,choices:choices}});
			p.modules.popup.show('terraforming_replacement',cb);
		};
		if (actor.def == 'ProbeTeam') {
			const cost = target.field_subversion_cost + 0;
			ask('Operations Director',[target.get_def().name],['Abort mission','Expend ' + #to_string(cost) + ' credits. (100%, 50%)'],(selected) => {
				if (selected == true && live()) {
					game.event('probe_subvert',{unit_id:actor.id + 0,target:target.id + 0,owner:target.owner + 0,cost:cost,turn:turn});
				}
			});
			return;
		}
		const data = {nerve_gas:false}; data.attacker = actor; data.defender = target;
		const encounter = {caller:actor.owner + 0}; encounter.game = game; encounter.data = data;
		const error = #include('../../../game/event/attack_unit').validate(encounter);
		if (#is_defined(error)) { ask('Operations Director',[error],['Close'],(ignored) => {}); return; }
		const forecast = (armed) => {
			if (!live() || #typeof(armed) != 'Bool') { return; }
			data.nerve_gas = armed;
			const strength = #include('../../../game/unit_combat_abilities')(encounter,false);
			const lines = [actor.get_def().name + '    ' + strength.attackLabel,
				target.get_def().name + '    ' + strength.defenseLabel];
			lines :+ ('Odds are ' + strength.odds);
			for (modifier of strength.modifiers) { lines :+ (modifier + ''); }
			ask('Security Chief',lines,['Call off the attack','Proceed'],(proceed) => {
				if (proceed == true && live()) { game.event('attack_unit',data); }
			});
		};
		if (has(actor,1048576)) {
			ask('Operations Director',[target.get_def().name],['Conventional attack only','Arm Nerve Gas Pods'],forecast);
		} else { forecast(false); }
	});
};
