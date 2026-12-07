const behavior = #include('./_behavior');
const emit = (route,point,data) => { #print('EDITOR_COMPACT ' + #json_text_exact([route,point,data])); };
behavior.scenario('Compact Rename cancels one draft and commits the next in the same city',() => {
	const f = #include('./_base_rename_fixture')(#include('./_base_rename_inputs')());
	f.view.ui.get_width = () => { return 800; }; f.view.ui.get_height = () => { return 600; };
	const read = (point) => {
		const data = {name:f.base.name + ''}; const dialog = f.management.rename_dialog;
		if (dialog != null) {
			data.draft = dialog.input.value + '';
			const left = (800-dialog.frame.width)/2; const top = (600-dialog.frame.height+1)/2;
			data.frame = [left,top,left+dialog.frame.width,top+dialog.frame.height];
			for (key of ['ok','cancel']) { const b = dialog[key]; data[key] = [left+b.left,top+b.top,left+b.left+b.width,top+b.top+b.height]; }
		} else if (f.context().screen == 'base') { test.assert(f.actual_title() == f.base.name); }
		emit('rename',point,data);
	};
	read('map'); f.action('open'); read('city');
	for (step of [['rename-open','rename-typed','rename-canceled',false],['rename-reopened','rename-retyped','rename-confirmed',true]]) {
		f.management.sections.buttons.buttons[0].emit('click',{}); read(step[0]); const dialog = f.management.rename_dialog;
		for (ch of ['T','r','a','c','e',' ','P','o','r','t']) { dialog.input.raw_key('NONE',ch,0,''); }
		read(step[1]); const button = step[3] ? dialog.ok : dialog.cancel; button.emit('click',{}); f.flush(); read(step[2]);
	}
	f.action('close'); read('renamed-map'); f.action('open'); read('city-reopened'); f.action('close'); read('closed-city');
	f.view.root.remove();
});
