const behavior = #include('./_behavior');
const scenarios = #include('./_unit_disband_regression_cases');

// Release the first set of mounted worlds before opening the replacement games.
const stage = (begin,end) => {
	test.stage(scenarios[begin].name, () => {
		for (let index = begin; index < end; index++) {
			const entry = scenarios[index]; behavior.scenario(entry.name,entry.run);
		}
	});
};
stage(7,10);
stage(10,13);
