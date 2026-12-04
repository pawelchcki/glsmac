// The base chassis and weapon columns belong to the installed UNITS table.
// Read only the naval opening and aircraft templates used by these orders.
const ids = {};
ids['UNITY GUNSHIP'] = 'UnityGunship'; ids['SEA ESCAPE POD'] = 'SeaEscapePod';
ids['UNITY SCOUT CHOPPER'] = 'UnityScoutChopper';
const parse = (document) => {
	const result = [];
	for (row of document.rows('UNITS')) {
		const label = #uppercase(#trim(row[0])); const id = ids[label];
		if (#is_defined(id)) {
			const name = #trim(row[0]); let hull = null; let module = null;
			for (c of document.rows('CHASSIS')) { if (#trim(c[0]) == #trim(row[1])) { hull = c; } }
			for (w of document.rows('WEAPONS')) { if (#trim(w[1]) == #trim(row[2])) { module = w; } }
			if (hull == null || module == null) { throw Error('Missing component for ' + name); }
			const offense = #to_int(#trim(module[2]));
			result :+ {id:id + '',name:name,weapon_mode:#to_int(#trim(module[3])),movement:#to_int(#trim(hull[8])),
				movement_type:#trim(hull[9]) == '1' ? 'water' : 'air',
				combat:{kind:offense == 0 ? 'civilian' : 'conventional',offense:offense,defense:1,reactor:1}};
		}
	}
	return result;
};
return {parse:parse};
