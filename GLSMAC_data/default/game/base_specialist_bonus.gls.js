// Live specialist output lookup backed by the traced C++23 SpecialistRules
// table covering all 7 stock specialist roles (Technician, Doctor, Librarian,
// Engineer, Empath, Thinker, Transcend) plus orbital satellite output helpers.
const for_job = (job_id) => {
	if (job_id == 'WORKER' || job_id == '') {
		return { economy: 0, labs: 0, psych: 0 };
	}
	const out = TracedRules.economy.specialist_role_output(job_id);
	return { economy: out.economy + 0, labs: out.labs + 0, psych: out.psych + 0 };
};

return {
	for_job: for_job,
	evaluate: (opts) => { return TracedRules.economy.specialists(opts); },
	orbital_output: (opts) => { return TracedRules.economy.orbital_output(opts); },
	get: (base) => {
		const result = { economy: 0, labs: 0, psych: 0 };
		for (pop of base.get_pops()) {
			const output = for_job(pop.get_type());
			result.economy = result.economy + output.economy;
			result.labs = result.labs + output.labs;
			result.psych = result.psych + output.psych;
		}
		return result;
	},
};
