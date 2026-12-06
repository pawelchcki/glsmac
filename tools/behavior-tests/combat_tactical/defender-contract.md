# Stack defender selection

`combat_tactical.best_defender.v1` runs the entire original `best_defender` call at
`0x005044D0` on GOG Alien Crossfire 2.0. Each case creates a new x86 CPU. The
first argument can point to any member of a doubly linked stack. The second
identifies the attacker. The third is the artillery-preference flag.
The recorder compared two complete independent executions of 1,345 distinct
fixtures, yielding 2,856 ordered candidate visits.

## Fixture

Vehicle 0 belongs to faction 1 at (2,4). Vehicles 1 through 3, as supplied,
belong to faction 2 at (4,4). The staggered map is 8 by 8 and flat. Both factions
are marked human. Each side occupies one tile. All other tiles are open lowland.
The attacker starts on water for a foil chassis, otherwise on land. The target
site can be open land, an airbase, a bunker, a land base, open ocean or a sea
base. Bases have four citizens and no installed facilities. The synthetic
positions let the selector inspect a stack directly across triads. They do
not establish which movement orders could produce or attack that stack.

Each unit specifies a profile, a morale level from 0 to 6, damage in raw
vehicle hit points, and the designated-defender flag. A fission unit accepts
0–9 damage, a fusion unit 0–19. The following table specifies the public
synthetic profiles. Unlisted abilities are absent. The standard plan is combat.

| Profile | Chassis | Offense | Armor | Ability or other distinction |
| --- | --- | ---: | ---: | --- |
| scout | infantry | 1 | 1 | |
| garrison | infantry | 1 | 4 | |
| line | infantry | 4 | 2 | |
| rover | rover | 6 | 2 | |
| artillery | infantry | 6 | 1 | Heavy Artillery |
| trance | infantry | 1 | 2 | Hypnotic Trance |
| empath | infantry | 4 | 1 | Empath Song |
| jammer | infantry | 1 | 3 | Comm Jammer |
| aaa | infantry | 1 | 3 | AAA Tracking |
| psi | infantry | −1 | 1 | psi weapon |
| psi_armor | infantry | 2 | −1 | psi armor |
| foil | foil | 4 | 3 | |
| carrier | foil | 4 | 3 | Carrier Deck, fusion |
| jet | needlejet | 6 | 1 | |
| fighter | needlejet | 6 | 1 | Air Superiority |
| fusion | infantry | 1 | 4 | fusion |
| probe | rover | 0 | 1 | probe plan and weapon mode |

The rules fixture sets three road moves, land psi ratio 3/2 and sea and air psi
ratios 1/1. Intrinsic base defense, mobile open-ground combat and infantry
base assault have 25 percent settings. Trance, Empath, the Air Superiority
ground penalty, noncombat penalty, jammer and port modifiers use 50 percent.
Air Superiority versus air and AAA use 100 percent. Other combat percentages,
faction and social modifiers are zero. Secret projects are unbuilt. No probe
training technology flags are set.

## Observations

The return value identifies the selected vehicle slot. Each visited linked
vehicle contributes one row in execution order. The `strengths` pair holds the
raw attack and defense words produced by the nested `battle_compute` call,
before damage adjustment by the selector. The signed integer `score` is the
original comparison operand. The `leader` is the original selected vehicle
after that comparison. A null value means its checkpoint was never reached
for that visit. The adapter only reads these values and never ranks vehicles.

With two identical garrisons, the original compared strengths of [1024, 1024]
for each and switched the lead from vehicle 1 to 2. Giving the second garrison
one point of damage preserved both strength pairs and left vehicle 1 in the
lead. In `mixed-0949`, the selector visited the garrison on an open ocean tile,
skipped its strength calculation, and chose the foil.

The matrices include link order, starting at an interior node, one through
three identical defenders, designated defenders, fission and fusion health
boundaries, independent morale levels, psi, probe, artillery, carrier and air
matchups. Combat resolution after selection, faction-zero native vehicles,
stacks of more than three defenders, cross-faction stacks, installed facilities
and project effects fall outside this contract.
