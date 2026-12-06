#pragma once

#include "gse/Bindings.h"
#include "gse/Value.h"

namespace game::backend::rules {

gse::Value* WrapTracedRules( GSE_CALLABLE );

void AddTracedRulesToContext(
	gc::Space* const gc_space,
	gse::context::Context* ctx,
	gse::ExecutionPointer& ep );

class TracedRulesBindings : public gse::Bindings {
public:
	void AddToContext(
		gc::Space* const gc_space,
		gse::context::Context* ctx,
		gse::ExecutionPointer& ep ) override;
};

}// namespace game::backend::rules
