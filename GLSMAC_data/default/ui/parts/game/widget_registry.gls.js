// Retain native-style registration order in each game UI. Materialize the
// logical tree only when a consumer asks for it. The measured profile is wide.
return (ui) => {
	let state = #js_call('ui/widget-tree','initial',null);
	return {
		update: (event) => {
			state = #js_call('ui/widget-tree','update',event + {state:state});
		},
		status: () => { return #js_call('ui/widget-tree','status',state); },
		snapshot: (root) => {
			if (ui.get_width() != 1024 || ui.get_height() != 768) { return null; }
			return #js_call('ui/widget-tree','inspect',{state:state,root:root});
		},
	};
};
