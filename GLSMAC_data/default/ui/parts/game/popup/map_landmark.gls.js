return {
	init:(p) => {
		const data = p.create('Name Landmark',664,116,(body,finish) => { this.body = body; this.finish = finish; });
		this.header = data.header_text; return data;
	},
	set:(data) => {
		this.body.clear(); const naming = data.mode == 'name';
		this.header.text = naming ? 'Enter name for landmark' : 'Erase Landmark?';
		if (naming) {
			const field = this.body.input({class:'popup-input',left:8,right:8,top:8,height:30,max_length:64,value:data.previous});
			const finish = () => { const value = field.value; if (#trim(value) != '') { this.finish(value); } return true; };
			field.on('input',finish);
			this.body.button({class:'game-popup-button',left:8,width:316,top:55,text:'OK',is_ok:true}).on('click',finish);
			this.body.button({class:'game-popup-button',left:330,width:316,top:55,text:'Cancel',is_cancel:true}).on('click',() => { this.finish(false); return true; });
		} else {
			let yes = false;
			const decline = this.body.button({class:'game-popup-button',top:3,left:8,right:8,text:'No',active:true});
			const erase = this.body.button({class:'game-popup-button',top:26,left:8,right:8,text:'Yes'});
			decline.on('click',() => { yes = false; decline.active = true; erase.active = false; return true; });
			erase.on('click',() => { yes = true; erase.active = true; decline.active = false; return true; });
			this.body.button({class:'game-popup-button',top:61,left:8,right:8,text:'OK',is_ok:true}).on('click',() => { this.finish(yes ? '' : false); return true; });
		}
	},
};
