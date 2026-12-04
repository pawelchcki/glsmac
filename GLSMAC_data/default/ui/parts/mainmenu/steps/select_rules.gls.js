return (i) => {
	i.sliding.show({
		title: 'Game rules',
		cancel_scope: 'rules',
		entries: [
			['Play with Standard Rules', () => {
				const custom = #include('../../../../game/custom_rules');
				i.pending_custom_mask = custom.mask(custom.standard); i.pending_research_blind = true; i.pending_do_or_die = false; i.pending_classic_governors = false;
				i.steps.select_faction(i);
			}],
			['Play with Current Rules', () => {
				if (#typeof(i.settings.global.rules.get_custom_mask) == 'Callable') { i.pending_custom_mask = i.settings.global.rules.get_custom_mask(); }
				i.pending_research_blind = i.settings.global.rules.get_blind_research();
				if (#typeof(i.settings.global.rules.get_classic_governors) == 'Callable') { i.pending_classic_governors = i.settings.global.rules.get_classic_governors(); }
				if (#typeof(i.settings.global.rules.get_do_or_die) == 'Callable') { i.pending_do_or_die = i.settings.global.rules.get_do_or_die(); }
				i.steps.select_faction(i);
			}],
			['Customize Rules', () => {
				i.steps.customize_rules(i);
			}],
		]
	});
};
