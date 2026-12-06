# Directed friction, mood and patience

`diplomacy.friction_mood_patience.v1` follows a conversation between an owner
and a partner. For each requested change, the runner calls `cause_friction`,
reads the directed relationship's friction and the current conversation's
cached friction, then passes that observed cache value to `get_mood`. It calls
`get_patience` in both directions with the same cache and the declared status
words. Every return is a signed integer in the helper's native units.

| Input | Meaning |
| --- | --- |
| `owner`, `partner` | Distinct faction slots from 1 through 7. Changes always apply from owner to partner. |
| `cache_owner`, `cache_partner` | The two native conversation cache slot IDs, each from −1 through 7. The fixtures include matching, reversed, partially matching and inactive pairs. |
| `friction`, `cached` | Initial directed friction, 0–20 points, and independently initialized conversation friction, −128 to 128 points. |
| `status`, `reverse_status` | Unsigned 32-bit relationship flags from owner to partner and partner to owner, respectively. Pact is 0x1, treaty 0x2, truce 0x4, commlink 0x8, vendetta 0x10 and surrendered 0x02000000. Mixed masks are intentional. |
| `deltas` | One to four signed friction changes, each −128 through 128 points, applied in order. |

Each entry in `checkpoints` corresponds to one delta. `friction` and `cached`
are post-call memory reads. `mood` is the mood index returned for the cached
value. `patience` and `reverse_patience` are integer thresholds for the two
directed status words. Only the two friction words can be written. The adapter
passes their observed bytes into the next call.

The 1,081 cases comprise 864 combinations of four status bits with cached values
−21 through 32, 175 ordered boundary sequences with five cache configurations,
and 42 sequences covering every ordered faction pair. Starting from 19 in both
friction words, changes of +21, −21 and +1 produced stored values of 20, 0 and
1. The matching cache read 40, 19 and 20 across the same three steps. With a
reversed cache pair it read 19 at every step. In the zero-cache fixtures the
patience threshold was 6 for a pact, 500 for a surrendered pact, and 1 when
vendetta was also set.

The contract ends at the helper returns. Treaty negotiation, surrender
decisions, actual remaining conversation turns, display strings and trade
energy allocation are outside its scope.

[Generator](../generate_diplomacy_probe_friction.py) · [Inputs](../cases/diplomacy-probe-friction.json) · [Original observations](../observations/smacx-gog-2.0-diplomacy-probe-friction.json)
