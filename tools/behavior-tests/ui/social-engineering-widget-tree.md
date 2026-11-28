# Original Social Engineering native widgets and rendered locations

This case uses the funded Doctrine: Loyalty [Politics fixture](social-engineering-politics.md)
with the seeded first-city Gaian world. It opens Social Engineering with `e`,
clicks the painted Police State button, clicks Cancel, then reopens. Each
checkpoint guards the observed all-player world and every faction's current
and pending policies, ratings and energy. The temporary draft changes to
Police State until Cancel. Reopen restores Frontier.

The Social Engineering root is registered under the upper map window. Its
own logical viewport rectangle is `[111, 201, 944, 555]`. The collector
verifies its parent and registry slot and walks every child registered to it.
The three open checkpoints contain 18 native children, all visible in the
subtree. Those children are five available policy choices, ten Society rating
buttons, and OK, Reset and Cancel. Choosing Police State moves its native
registration to slot zero and changes its selected state and painted
highlight. Its rectangle stays fixed. Cancel removes all 18 direct
registrations and clears the dialog's visible bit. The next opening records
the original direct registry and selections again.

Social Engineering also owns three allocation locks and six arrows that the
original registers under the separate [lower HUD](lower-hud-widget-tree.md).
The collector verifies their identities and stored parent links while walking
that owner's whole registry. The evidence retains its total count and the
nine Social Engineering controls with their exact native slots. The three
locks remain registered but hidden when Social Engineering is closed. All
six arrow registrations appear only when the dialog is open. No removal here
establishes destruction of the underlying object.

The coordinate space is the unscaled 1024 × 768 game viewport with a top-left
origin. Each rectangle uses half-open `[left, top, right, bottom]` edges.
Native child coordinates use the parent's local origin and the viewport
rectangles add that origin. Separate screenshot measurements recognize the
18 button labels and faces, all nine arrow and lock rectangles, the Social
Engineering caption, and the allocation captions, tracks and fills. The
painted button faces, arrows and locks agree with their native rectangles.
The allocation bars display Economy 50%, Psych 0% and Labs 50% through the
open checkpoints. Their tracks and fills are measured paint.

The trace covers the controls present in this funded opening. Unavailable
policy placeholders, tooltip layout, decorative icons, focus, z-order, and
allocation changes or later application of a policy remain outside it. The
registry order describes the native child array.

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture)
and `compare.py record` with `ui/cases/social-engineering-widget-tree.json`.
The reference command uses `-m ui.social_widget_tree_original` and a private
`--artifacts` directory. Two independent runs must agree.
