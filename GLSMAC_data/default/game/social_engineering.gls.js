// The allocation arrows retain their position across Reset. Reopening the
// window synchronizes the arrows with the submitted allocation again.
const copy_rates = (rates) => { return [rates[0] + 0, rates[1] + 0, rates[2] + 0]; };
const copy_models = (models) => { return [models[0] + 0, models[1] + 0, models[2] + 0, models[3] + 0]; };
return {
	categories: ['Politics', 'Economics', 'Values', 'Future Society'],
	models: [
		['Frontier', 'Police State', 'Democratic', 'Fundamentalist'],
		['Simple', 'Free Market', 'Planned', 'Green'],
		['Survival', 'Power', 'Knowledge', 'Wealth'],
		['None', 'Cybernetic', 'Eudaimonic', 'Thought Control'],
	],
	ratings: ['Economy', 'Effic', 'Support', 'Talent', 'Morale', 'Police', 'Growth', 'Planet', 'Probe', 'Industry', 'Research'],
	open: (state) => {
		const draft = {};
		draft.models = copy_models(state.pending_models);
		draft.allocation = copy_rates(state.allocation);
		draft.arrow_rates = copy_rates(state.allocation);
		return draft;
	},
	reset: (draft, state) => {
		draft.models = copy_models(state.pending_models);
		draft.allocation = copy_rates(state.allocation);
	},
	adjust: (draft, locks, index, increase) => {
		const rates = draft.arrow_rates;
		const next = #js_call('game/social-engineering', 'adjust', {schema: 1,
			rates: {economy: rates[0], psych: rates[1], labs: rates[2]},
			economy_locked: locks[0], psych_locked: locks[1], labs_locked: locks[2], index: index, increase: increase});
		const updated = [next.economy, next.psych, next.labs];
		if (rates != updated) { draft.arrow_rates = updated; draft.allocation = copy_rates(updated); }
	},
	evaluate_stock: (opts) => { return TracedRules.economy.social_engineering(opts); },
	hurry_quote: (opts) => { return TracedRules.economy.hurry_quote(opts); },
	energy_allocation: (opts) => { return TracedRules.economy.energy_allocation(opts); },
	eco_damage: (opts) => { return TracedRules.economy.eco_damage(opts); },
	garrison_psych: (opts) => { return TracedRules.economy.garrison_psych(opts); },
	ranked_commerce: (opts) => { return TracedRules.economy.ranked_commerce(opts); },
};
