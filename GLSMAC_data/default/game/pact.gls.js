// Access to partner bases and installations requires both sides of the Pact.
return {
	friendly: (game, a, b) => {
		if (a == b) { return true; }
		if (!#is_defined(game.diplomacy) || a < 0 || a >= 7 || b < 0 || b >= 7) { return false; }
		const ours = game.diplomacy.flags(a,b); const theirs = game.diplomacy.flags(b,a);
		return ours % 2 == 1 && theirs % 2 == 1 && (ours / 16) % 2 == 0 && (theirs / 16) % 2 == 0;
	},
};
