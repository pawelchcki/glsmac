const orders = #include('../unit_orders');
return {
	validate: (e) => { return orders.validate(e, false); },
	apply: (e) => { const unit = orders.apply_unit(e,false);
		const unsupported = unit.get_def().chassis == 5 && unit.get_tile().is_water && !unit.can_refuel;
		return orders.ordinary_apply(e, unsupported ? unit.get_order() : 'SENTRY', false); },
	rollback: orders.ordinary_rollback,
};
