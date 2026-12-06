// The public Explore trace specifies the opening stock and surplus, but does
// not identify the worked tiles. Supply equivalent plots to the normal city
// economy so the Pod removes its worker and upkeep recomputes the surplus.
const plots = [[21,25],[23,25]];
return {
	prepare: (game) => {
		const changes = [];
		for (xy of plots) {
			const tile = game.tm.get_tile(xy[0],xy[1]);
			const flags = #clone(tile.terraforming); for (name in flags) { flags[name] = false; }
			const features = #clone(tile.features); for (name in features) { features[name] = false; }
			changes :+ {x:xy[0],y:xy[1],canonical:{elevation:100,is_water:false},moisture:3,rockiness:2,features:features,terraforming:flags};
		}
		game.tm.apply_terrain(changes,[]);
	},
	populate: (game,city) => {
		for (xy of plots) {
			const tile = game.tm.get_tile(xy[0],xy[1]); const worker = city.create_pop({type:'WORKER'});
			game.get('f_base_pop_work_tile')(city,worker,tile);
		}
		const settings = city.get_governor();
		city.set_governor(city.get_owner().id,game.get_turn(),193,settings.options);
	},
};
