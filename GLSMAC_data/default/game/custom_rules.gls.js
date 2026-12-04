// The ordinal is the RULES itemlist position. Older synthetic settings
// providers expose only the separate research and restart controls.
const standard = [true,true,true,true,true,false,false,false,false,true,false,true,false,false,false,false,false,false];
const mask = (values) => {
	let bit = 1; let result = 0;
	for (enabled of values) { if (enabled) { result += bit; } bit = bit * 2; }
	return result;
};
const values = (rules) => {
	if (#typeof(rules.get_custom_mask) != 'Callable') { return #clone(standard); }
	const out = []; let bits = rules.get_custom_mask();
	for (row of standard) { out :+ (bits % 2 == 1); bits = bits / 2; }
	return out;
};
const indices = {look_first:6, tech_stagnation:7, no_random_events:13, time_warp:14, iron_man:15};
const enabled = (game,name) => {
	const index = indices[name];
	if (#typeof(game.get_settings) != 'Callable') { return standard[index]; }
	const settings = game.get_settings();
	if (!#is_defined(settings.global) || !#is_defined(settings.global.rules)) { return standard[index]; }
	const rules = settings.global.rules;
	if (#typeof(rules.get_custom_mask) != 'Callable') { return standard[index]; }
	let bits = rules.get_custom_mask(); for (let i=0;i<index;i++) { bits = bits / 2; }
	return bits % 2 == 1;
};
return {standard:standard,mask:mask,values:values,enabled:enabled};
