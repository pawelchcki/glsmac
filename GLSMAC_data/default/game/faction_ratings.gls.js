const profile = (document, block) => {
	const rows = document.rows(block);
	if (#sizeof(rows) < 2) { throw Error('Missing SMAC faction bonus record'); }
	const fields = rows[1]; let size = #sizeof(fields);
	// A trailing comma is an empty delimiter field, not another bonus key.
	const last = size - 1;
	if (last >= 0 && fields[last] == '') { size--; }
	if (size % 2 != 0) { throw Error('SMAC faction bonuses require key/value pairs'); }
	const factors = {ECONOMY: 0, EFFIC: 1, SUPPORT: 2, TALENT: 3, MORALE: 4, POLICE: 5, GROWTH: 6, PLANET: 7, PROBE: 8, INDUSTRY: 9, RESEARCH: 10};
	const flags = [false,false,false,false,false,false,false,false,false,false,false];
	const result = {base: [0,0,0,0,0,0,0,0,0,0,0], immunity: #clone(flags), robust: #clone(flags),
		impunity: [], penalty: [], agenda: '', opposition: ''};
	for (let index = 0; index < size; index = index + 2) {
		const kind = #uppercase(#trim(fields[index]));
		if (kind == 'SOCIAL') {
			let descriptor = #uppercase(#trim(fields[index + 1])); let count = 0; let sign = '';
			let scanning = true;
			while (scanning) {
				const first = (descriptor + '')[0::1];
				if (first == '+' || first == '-') {
					if (sign != '' && first != sign) { throw Error('Mixed SMAC social rating signs'); }
					sign = first; count++; descriptor = (descriptor + '')[1::];
				} else { scanning = false; }
			}
			if (#is_defined(factors[descriptor])) {
				if (count == 0) { throw Error('SMAC social rating requires a signed magnitude'); }
				const key = factors[descriptor]; const value = sign == '-' ? 0 - count : count;
				result.base[key] = result.base[key] + value;
			}
		} else if (kind == 'IMMUNITY' || kind == 'ROBUST') {
			const name = #uppercase(#trim(fields[index + 1]));
			if (#is_defined(factors[name])) {
				const key = factors[name];
				if (kind == 'IMMUNITY') { result.immunity[key] = true; } else { result.robust[key] = true; }
			}
		} else if (kind == 'IMPUNITY') {
			result.impunity :+ #trim(fields[index + 1]);
		} else if (kind == 'PENALTY') {
			result.penalty :+ #trim(fields[index + 1]);
		}
	}
	for (value of result.base) {
		if (value < -8 || value > 10) { throw Error('SMAC faction rating is outside the verified range'); }
	}
	if (#sizeof(rows) > 3) {
		const agenda = rows[2]; const opposition = rows[3];
		if (#sizeof(agenda) >= 2) { result.agenda = #trim(agenda[1]); }
		if (#sizeof(opposition) >= 2) { result.opposition = #trim(opposition[1]); }
	}
	return result;
};
const parse = (document, block) => {
	const values = profile(document, block).base;
	return {growth: values[6] + 0, industry: values[9] + 0};
};
return {
	profile: profile,
	parse: parse,
	load: (glsmac, catalog) => {
		const result = {};
		for (entry of catalog) { result[entry.id] = parse(glsmac.load_smac_text(entry.file + '.txt', 'dialogs'), entry.block); }
		return result;
	},
};
