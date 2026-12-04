// Confirmed editor orders carry the host's resolved changes to each peer.
const validate = (e) => {
	const tm = e.game.get_tm(); const data = e.data;
	if (#is_defined(data.seed) && (#typeof(data.seed) != 'Int' || data.seed < 0 || data.seed > 4294967295)) { return 'Invalid editor seed'; }
	if (e.caller != 0) { return 'Only the host can edit the scenario map'; }
	if (#typeof(data.x) != 'Int' || #typeof(data.y) != 'Int' || data.x < 0 || data.y < 0 ||
		data.x >= tm.get_map_width() || data.y >= tm.get_map_height() || data.x % 2 != data.y % 2) { return 'Invalid editor cursor'; }
	const tile = tm.get_tile(data.x,data.y);
	if (data.action == 'rockier' || data.action == 'smoother') {
		if (!tile.is_land || (data.action == 'rockier' ? tile.rockiness >= 3 : tile.rockiness <= 1)) { return 'Select suitable land'; }
		return;
	}
	if (data.action == 'raise' || data.action == 'lower') {
		if (tile.get_base() != null || #sizeof(tile.get_units()) > 0) { return 'Select an empty coastal tile'; }
		if ((data.action == 'raise' && !tile.is_water) || (data.action == 'lower' && !tile.is_land)) { return 'Select the opposite coastal band'; }
	} else {
		if (data.action != 'place_sargasso' && data.action != 'remove_sargasso') { return 'Unknown map edit'; }
		if (!tile.is_water || tile.features.new_sargasso != (data.action == 'remove_sargasso')) { return 'Select a suitable ocean tile'; }
	}
};

const elevation = (base, offset, x, y) => {
	return (base + offset - 60) * 50 + (offset == 0 ? 10 : (x * 113 + y * 217) % 50);
};

// Offsets are relative to the cursor in staggered native coordinates. The
// order matters because each shelf contour consumes a sample. Inner cells
// always bloom, while the two outer rings also draw for fungus.
const sargasso_cells = (visit) => {
	for (offset of [[0,0],[1,(0-1)],[2,0],[1,1],[0,2],[(0-1),1],[(0-2),0],[(0-1),(0-1)],[0,(0-2)],
		[2,(0-2)],[2,2],[(0-2),2],[(0-2),(0-2)],[1,(0-3)],[3,(0-1)],[3,1],[1,3],[(0-1),3],[(0-3),1],
		[(0-3),(0-1)],[(0-1),(0-3)],[4,0],[(0-4),0],[0,4],[0,(0-4)]]) {
		visit(offset[0],offset[1],0);
	}
	const ring = (radius,interval,axes) => {
		const reach = 2 * radius;
		for (let side = 0; side < 4; side++) {
			for (let step = axes ? 0 : 1; step < reach; step++) {
				let x = step; let y = step - reach;
				for (let rotate = 0; rotate < side; rotate++) { const previous = x + 0; x = 0 - y; y = previous; }
				visit(x,y,interval);
			}
		}
	};
	ring(3,6,false);
	for (offset of [[0,6],[6,0],[0,(0-6)],[(0-6),0]]) { visit(offset[0],offset[1],0); }
	ring(4,3,true);
};

return {
	validate:validate,
	resolve:(e) => {
		const tm = e.game.get_tm(); const data = e.data; const patches = [];
		const width = tm.get_map_width(); const height = tm.get_map_height();
		if (data.action == 'rockier' || data.action == 'smoother') {
			const tile = tm.get_tile(data.x,data.y);
			return [{x:data.x,y:data.y,rockiness:tile.rockiness + (data.action == 'rockier' ? 1 : (0-1))}];
		}
		// An explicitly seeded editor action starts a fresh Classic CRT stream.
		// Unseeded gameplay draws from the host and replicates the resolved patch.
		let state = #is_defined(data.seed) ? data.seed : e.game.random.get_int(0,2147483647);
		const draw = (count) => {
			state = (state * 214013 + 2531011) % 4294967296;
			return ((state / 65536) % 32768) % count;
		};
		if (data.action == 'raise' || data.action == 'lower') {
			const raise = data.action == 'raise'; const x = data.x; const y = data.y;
			const offset = draw(20);
			patches :+ {x:x,y:y,canonical:{elevation:elevation(raise ? 60 : 40,offset,x,y),is_water: !raise},moisture:raise ? 2 : 0,rockiness:raise ? 1 : 0};
			const east = tm.get_tile((x + 2) % width,y);
			if (east.x != x && east.is_land && ((raise && east.moisture > 1) || (!raise && east.moisture < 3))) {
				patches :+ {x:east.x + 0,y:y,moisture:east.moisture + (raise ? (0-1) : 1)};
			}
		} else {
			const place = data.action == 'place_sargasso'; const visited = {};
			sargasso_cells((dx,dy,interval) => {
				const y = data.y + dy; const x = (data.x + dx + width * 8) % width;
				const key = #to_string(y * width + x);
				if (y < 0 || y >= height || #is_defined(visited[key])) { return; }
				visited[key] = true;
				const tile = tm.get_tile(x,y);
				if (!tile.is_water || tile.features.new_sargasso == place) { return; }
				const features = tm.get_terrain_state(x,y).features;
				features.new_sargasso = place;
				const patch = {x:x + 0,y:y + 0};
				if (place) {
					const offset = draw(20);
					patch.canonical = {elevation:elevation(40,offset,x,y),is_water:true};
					const fungus = interval == 0 || draw(interval) != 0;
					features.xenofungus = features.xenofungus || fungus;
				} else { features.xenofungus = false; }
				patch.features = features; patches :+ patch;
			});
		}
		return patches;
	},
	apply:(e) => {
		const tm = e.game.get_tm(); const d = e.data; const previous = tm.get_landmark(d.x,d.y);
		const label = d.action == 'place_sargasso' && previous == '' ? 'New Sargasso' :
			(d.action == 'remove_sargasso' && previous == 'New Sargasso' ? '' : previous);
		const receipt = tm.apply_terrain(e.resolved,[]);
		if (label != previous) { tm.set_landmark(d.x,d.y,previous,label); }
		return {terrain:receipt,previous:previous,label:label};
	},
	rollback:(e) => {
		const r = e.applied; const tm = e.game.get_tm(); const d = e.data;
		if (r.label != r.previous && tm.get_landmark(d.x,d.y) != r.label) { throw Error('Edited landmark has changed'); }
		tm.rollback_terrain(r.terrain); if (r.label != r.previous) { tm.set_landmark(d.x,d.y,r.label,r.previous); }
	},
};
