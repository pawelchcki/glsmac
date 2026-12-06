// Pick from installed military recipes. Auto-design calls the starting
// Synthmetal Sentinels recipe "Synthmetal Garrison" in the candidate catalog.
return (player) => {
	const faction = player.get_faction().id;
	const armor = faction == 'MORGANITES' || faction == 'MORGAN';
	const rover = faction == 'SPARTANS' || faction == 'SPARTA';
	if (player.type != 'computer' || (!armor && !rover)) { return null; }
	for (choice of player.get_production_choices()) {
		if (choice.type == 'unit' && ((armor && (choice.name == 'Synthmetal Garrison' || choice.name == 'Synthmetal Sentinels')) ||
			(rover && choice.name == 'Scout Rover'))) {
			return {id:choice.id + '',cost:choice.cost + 0,budget:armor ? 7 : 1};
		}
	}
	return null;
};
