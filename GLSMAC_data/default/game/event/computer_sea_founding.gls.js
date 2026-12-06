const validate = #include('../domain_upkeep').validate_founding;
return {
	validate:validate,
	apply:(e) => {
		const error = validate(e); if (#is_defined(error)) { throw Error(error); }
		return e.game.found_base(e.data.unit_id,e.data.owner,(base) => { return #include('../colony').choose_citizen(e.game,base); });
	},
	rollback:(e) => { e.game.rollback_found_base(e.applied); },
};
