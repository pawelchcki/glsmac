#pragma once

#include "Panel.h"
#include "Focusable.h"
#include "InputState.h"

#include "util/Timer.h"

namespace ui {
namespace dom {

class Text;
class Surface;

class Input : public Panel, public Focusable {
public:
	Input( DOM_ARGS );

	void TraceSnapshot( std::unordered_set< dom_id_t >& visited ) const override;
	void OnFocus() override;
	void OnDefocus() override;

	void Show() override;
	void Hide() override;

protected:
	virtual const bool ProcessEventImpl( GSE_CALLABLE, const input::Event& event ) override;

	virtual void WrapEvent( GSE_CALLABLE, const input::Event& e, gse::value::object_properties_t& obj ) const override;

private:

	bool m_is_focused = false;
	bool m_password = false;
	bool m_masked = false;
	std::string DisplayValue() const;

	InputState m_state;

	Text* m_text;
	Surface* m_selection;

	bool m_is_blink_cursor_visible = false;
	util::Timer m_blinker;

	void TraceNativeState() const;
	void SetValue( GSE_CALLABLE, const std::string& value );
	void ValueChanged( GSE_CALLABLE );
	void FixAlign();

	void UpdateText();

};

}
}
