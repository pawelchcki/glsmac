// Expose portable tile identities for UI and state observations. Byte offsets
// describe the clean 44-byte interchange layout, never an address in GLSMAC.
const offset = (width,x,y) => { return 44 * ((width / 2) * y + x / 2); };
return {
	entities:(game) => {
		const width = game.tm.get_map_width(); const bases = []; const units = [];
		for (city of game.bm.get_bases()) {
			const tile = city.get_tile();
			bases :+ [city.get_owner().id + 1,tile.x + 0,tile.y + 0,offset(width,tile.x,tile.y)];
		}
		for (unit of game.um.get_units()) {
			const tile = unit.get_tile();
			units :+ [unit.owner + 1,tile.x + 0,tile.y + 0,offset(width,tile.x,tile.y),unit.get_order() + ''];
		}
		return {bases:bases,units:units};
	},
	tiles:(tm) => {
		const result = []; const width = tm.get_map_width(); const height = tm.get_map_height();
		for (let y = 0; y < height; y++) {
			for (let x = y % 2; x < width; x += 2) {
				const tile = tm.get_tile(x,y);
				result :+ [offset(width,tile.x,tile.y),tile.x + 0,tile.y + 0];
			}
		}
		return result;
	},
};
