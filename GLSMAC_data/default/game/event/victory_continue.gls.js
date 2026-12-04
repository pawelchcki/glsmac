return {
	validate: (e) => {
		const result = e.game.victory.view();
		if (result.kind == '' || result.continued || result.turn != e.data.turn) { return 'No ending to continue'; }
	},
	apply: (e) => { return e.game.victory.continue_play(e.data.turn); },
	rollback: (e) => { e.game.victory.undo_continue(e.data.turn, e.applied); },
};
