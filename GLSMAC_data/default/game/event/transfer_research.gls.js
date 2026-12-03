// Confirmed research gift, extraction, or bilateral technology exchange.
// The encounter that requests this event owns its price, mission or treaty.
const check = (game, from, to, technology) => {
	if (!game.technologies.has_tech(technology, from + 1)) { return 'Source does not possess the technology'; }
	return game.validate_technology_grant(to, technology, 0 - 1);
};
const validate = (e) => {
	if (e.caller != 0) { return 'Only the host can settle a research transfer'; }
	const d = e.data;
	for (field of ['from_player','to_player','technology','reciprocal']) {
		if (#typeof(d[field]) != 'Int') { return 'Invalid research exchange'; }
	}
	if (d.from_player < 0 || d.from_player > 6 || d.to_player < 0 || d.to_player > 6 || d.from_player == d.to_player ||
		d.technology < 0 || d.technology >= 88 || d.reciprocal < (0 - 1) || d.reciprocal >= 88) { return 'Invalid exchange participants or technology'; }
	const error = check(e.game, d.from_player, d.to_player, d.technology);
	if (#is_defined(error)) { return error; }
	if (d.reciprocal >= 0) { return check(e.game, d.to_player, d.from_player, d.reciprocal); }
};
return {
	validate: validate,
	apply: (e) => {
		const error = validate(e); if (#is_defined(error)) { throw Error(error); }
		const d = e.data; const result = {};
		result.forward = e.game.grant_technology(d.to_player, d.technology, 0 - 1);
		if (d.reciprocal >= 0) {
			try { result.reverse = e.game.grant_technology(d.from_player, d.reciprocal, 0 - 1); }
			catch { : (err) => { e.game.rollback_research(result.forward); throw err; } }
		}
		return result;
	},
	rollback: (e) => {
		const r = e.applied;
		if (!e.game.is_research_receipt_current(r.forward) ||
			(#is_defined(r.reverse) && !e.game.is_research_receipt_current(r.reverse))) { throw Error('Research transfer receipt is stale'); }
		if (#is_defined(r.reverse)) { e.game.rollback_research(r.reverse); }
		e.game.rollback_research(r.forward);
	},
};
