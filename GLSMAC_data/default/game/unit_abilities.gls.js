// The definition follows the unit through upgrades, transfers and Save/Load.
const has = (unit, bit) => {
	if (#typeof(unit.get_def) != 'Callable') { return false; }
	const flags = unit.get_def().abilities;
	return #typeof(flags) == 'Int' && (flags / bit) % 2 == 1;
};
const work_rate = (unit, action) => {
	let rate = has(unit, 1) ? 4 : 2;
	if (action == 'remove_fungus' && has(unit, 8192)) { rate *= 2; }
	return rate;
};
const fuel_label = (unit) => {
	const range = #round(unit.get_def().movement_per_turn);
	const fuel = #round(unit.movement) + (unit.away_turn ? 0 : range);
	return #to_string(fuel) + '/' + #to_string(2 * range);
};
return {has: has, work_rate: work_rate, fuel_label:fuel_label};
