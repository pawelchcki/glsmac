const defaults = {rules:0,victory:0,parameters:[9999,9999,0,0,2100,2600,(0-1)]};
const settings = (game) => {
	if (#typeof(game.get) != 'Callable') { return #clone(defaults); }
	const data = game.get('scenario_settings');
	if (#typeof(data) != 'Object') { return #clone(defaults); }
	const result = #clone(data);
	for (key of ['rules','victory','parameters']) { if (!#is_defined(result[key])) { result[key] = key == 'parameters' ? #clone(defaults.parameters) : 0; } }
	return result;
};
const restricted = (game,bit) => {
	if (#typeof(game.get) != 'Callable') { return false; }
	const data = game.get('scenario_settings');
	return #typeof(data) == 'Object' && #typeof(data.rules) == 'Int' && (data.rules / bit) % 2 == 1;
};
const allowed = (game,id) => { return id != 'COLONY_POD' || !restricted(game,2); };
return {settings:settings,restricted:restricted,allowed:allowed};
