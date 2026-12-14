# Drunken Goddess Reflux

## Where is the options page?

The [player options page for this game](../player-options) contains all the options you need to configure and export a config file.

## What does randomization do to this game?

Your trick cards, the demon drinks, the three key items (Silver Key, Golden Key, Goddess Fragment) and a handful of tolerance / trick-slot boosts are shuffled into the multiworld. Trick cards and drinks you have not received yet read as locked in the game, so your early duels against Femme Soule are played with whatever the multiworld hands you.

## What is the goal?

Reach the number of different endings set by **Required Endings** (default: any one ending).

## What items and locations get shuffled?

Items: the 10 trick cards, 11 demon drinks (Water is always available), Silver Key, Golden Key, Goddess Fragment, Tolerance Up (alcohol max +1), Extra Trick Slot, coins as filler and optional traps.

Locations: the first win on each of the five levels, cumulative battle-win milestones, the ten endings, the vanilla moments a drink would unlock, the first use of each trick, picking up each key item, acquiring souls (common by default, unique optional), finding the rabbit memo and holding 50 / 99 coins.

## Which items can be in another player's world?

Any of the shuffled items above.

## What does another world's item look like in Drunken Goddess Reflux?

Nothing changes visually: the game still shows its own reward. The bridge client prints what was sent and to whom.

## When the player receives an item, what happens?

Tricks and drinks become usable immediately (the lock is lifted). Key items are granted when you are inside a run; tolerance, trick slots and coins are applied the next time the mod sees you in a run.

## Is this world tested?

Version 0.1.0 was built from the game's reflected class and asset names, not from a playthrough. Some ids (which trick card is which, which drink is which, which ending needs which key) are educated guesses; the mod has an F7 discovery dump to correct them. Expect to adjust `tools/build_world_data.py` and `config.lua` after a first test run.
