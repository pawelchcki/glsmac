# Alien Crossfire automatic design proposal accepted

Two fresh pinned original games reproduce every checkpoint of the
[Auto Design enabled research route](design-workshop-research-auto-design.md)
through the Operations Director's Yes focus. The shared fixture uses the
seeded Gaian arid map and private `RESEARCH, 12` source addition. Both runs
complete Applied Physics at MY2105 and Doctrine: Mobility at MY2106. The game
has already generated prototyped Recon Rover and Scout Rover in slots 64 and
65 and marked Unity Mining Laser obsolete for the Gaians before the prompt.

The real Yes selection followed by OK opens the Design Workshop immediately.
It selects Recon Rover slot 64 as an existing design at 16 minerals and centers
its selected roster card at `[387, 706, 457, 756]`. Scout Rover appears in the
adjacent card. In the recorded No branch, a later manual Workshop opening
starts at the empty slot 66 instead.

The first Cancel dismisses the Recon Rover presentation and immediately
opens Scout Rover slot 65 at 16 minerals. The original shifts the roster so
Scout Rover takes the same centered highlight and Recon Rover moves one card
left. The recorder moves the pointer off Cancel to measure the Scout panel
with its controls unobscured. A second Cancel closes the proposed designs and opens the pending research
chooser. Selecting Doctrine: Flexibility brings the game back to the same map and city
state as the No branch. In Gaia's Landing, Recon Rover and Scout Rover remain
available at two turns each. Formers stays selected with an empty waiting
queue. There is no change to the active prototype table, units, city fields,
or opponents during the acceptance and return.

The trace measures the proposal controls, automatically selected Workshop
roster and draft, research chooser, and city production. Rectangles are
half-open in the original 1024 × 768 viewport, with the origin at the top
left. Raw captures and the private faction source remain local.

Run the asset-free checks with
`python -m unittest discover -s tools/behavior-tests -p test_workshop_auto_design_proposal_yes.py`.

[Declared case](cases/design-workshop-auto-design-proposal-yes.json) ·
[Original observation](observations/smacx-gog-2.0-design-workshop-auto-design-proposal-yes.json)
