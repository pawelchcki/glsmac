// The map receives keyboard input after child dialogs. Register one dispatcher
// per game UI lifetime so reopening the UI cannot duplicate map commands.
return (p) => {
	p.root.on('keydown', (e) => {
		if (e.code == 'B' && e.modifiers == {ctrl: true}) { return #include('base_locator')(p); }
		if (e.code == 'O' && e.modifiers == {ctrl: true} && !p.modules.popup.is_shown()) {
			p.modules.popup.show('advanced_preferences'); return true;
		}
		if (e.code == 'F' && e.modifiers == {} && #is_defined(p.modules.combat_target) && !p.modules.popup.is_shown() &&
			p.modules.combat_target.fire()) { return true; }
		if (p.modules.workshop.handle_key(e)) { return true; }
		if (e.code == 'TAB' && (e.modifiers == {} || e.modifiers == {shift: true}) &&
			#is_defined(p.modules.terraforming_target) && p.modules.terraforming_target.is_active()) {
			p.modules.terraforming_target.cancel();
			// Preserve ordinary native next/previous-unit navigation.
			return false;
		}
		if (e.modifiers == {} && e.code == 'ESCAPE') {
			if (#is_defined(p.modules.combat_target) && p.modules.combat_target.is_active()) { p.modules.combat_target.cancel(); return true; }
			if (#is_defined(p.modules.terraforming_target) && p.modules.terraforming_target.is_active()) {
				p.modules.terraforming_target.cancel(); return true;
			}
			p.maybe_quit(true);
			return true;
		}
		if (e.modifiers == {ctrl: true, shift: true} && e.code == 'Q') {
			p.maybe_quit(false);
			return true;
		}
		return false;
	});
};
