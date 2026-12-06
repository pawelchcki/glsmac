const resources = ['NUTRIENTS', 'MINERALS', 'ENERGY'];
const resource_for = (order) => {
	for (resource of resources) { if (order == 'CONVOY_' + resource) { return resource; } }
	return null;
};
const intake = (base, total) => {
	for (unit of base.get_unit_support().units) {
		const resource = resource_for(unit.get_order());
		if (resource != null) {
			const yields = unit.get_tile().get_resources(base.get_owner());
			total[resource] = total[resource] + yields[resource];
		}
	}
};
const recipe = (rule) => { return {type:'unit',id:'SupplyCrawler',cost:rule.rows * 10,cost_rows:rule.rows + 0,population_cost:0}; };
return {resources: resources, resource_for: resource_for, intake: intake, recipe:recipe};
