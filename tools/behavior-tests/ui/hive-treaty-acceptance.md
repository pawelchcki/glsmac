# Original Hive treaty acceptance and locations

The original starts with the same seeded, known-contact fixture as the
[Hive refusal route](../state_trace/hive-commlink-negotiation.md). The
recorder replays the first six checkpoints through the treaty offer. It
requires the live all-player state and geometry to match the independently
recorded refusal prefix at every checkpoint. The offer highlights acceptance
in the original list at `[211, 305, 808, 325]`. Enter sends that selection.

| Stage | Observed original result |
| --- | --- |
| Treaty acknowledgment | The Social Experiments message appears with Yang's portrait and one OK button. The lower HUD already displays Treaty. |
| Commerce notice | Confirming the acknowledgment opens an additional overlay with a visible explanation of Treaty and Commerce and its own OK. The underlying portrait popup stays registered while its dialog and choices are hidden. |
| Further business | The Commerce acknowledgment returns to a three-row list. End call is selected by default. The lower HUD still displays Treaty. |
| Return to map | Enter confirms End call. The modal and session close, and native focus returns to Commlink. |

The three post-offer diplomatic prompts and the map each retain a full
native all-player snapshot, including the seven faction relationship records
with all eight directed slots. Both Gaian–Hive status words change from
`0x1000C` at the offer to `0x100020E` when the treaty acknowledgment appears.
Both read `0x8900020E` on return to the map. The Treaty bit `0x2` is set
in both directions. Gaian-to-Hive `last_spoke` changes from `-1` to `1`.
Other observed directed fields, the seven factions' energy, research,
units, bases, and the map stay fixed. The paired refusal retains Truce and
has a clear Treaty bit.

The native registry covers the portrait popup, its active and retained
children, and the verified focused widget. The painted portrait, message and
header frames, OK buttons, Treaty status glyphs and every further-business
choice use unscaled viewport pixels and half-open rectangles. The Commerce
notice's body frame and OK are measured from paint. The observed lower HUD
focus switches from Profile to World Map control during that overlay, then
back to Profile at further business. The original narrative and pixels stay
in private captures.

The route stops at the first return to the map in Mission Year 2101. Later
trade income, treaty maintenance, other faction leaders, and branches from
further business remain outside this evidence.

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture)
and `compare.py record` with `ui/cases/hive-treaty-acceptance.json`. The
reference command uses `-m ui.hive_treaty_acceptance_original` and a new
private `--artifacts` directory. Two independent runs must agree.
