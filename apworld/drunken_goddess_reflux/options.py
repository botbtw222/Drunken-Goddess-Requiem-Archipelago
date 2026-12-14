from dataclasses import dataclass

from Options import Choice, DeathLink, DefaultOnToggle, PerGameCommonOptions, Range, StartInventoryPool, Toggle


class RequiredEndings(Range):
    """How many different endings you must reach to finish. The game advertises seven or more;
    ten ending ids are wired up. 1 = any ending wins."""
    display_name = "Required Endings"
    range_start = 1
    range_end = 10
    default = 1


class StartingTricks(Range):
    """Trick cards you start with (chosen at random). The rest are shuffled into the multiworld.
    Fewer than 2 makes early battles very hard."""
    display_name = "Starting Tricks"
    range_start = 1
    range_end = 10
    default = 2


class StartingDrinks(Range):
    """Drinks unlocked from the start (chosen at random, Water is always available).
    The rest are shuffled into the multiworld and gated until received."""
    display_name = "Starting Drinks"
    range_start = 1
    range_end = 11
    default = 3


class BattleWinChecks(Range):
    """How many cumulative battle-win milestones send a check (Battle Wins: 1, 2, ... N).
    The first win on each of the five levels is always a check."""
    display_name = "Battle Win Checks"
    range_start = 0
    range_end = 30
    default = 10


class EndingChecks(DefaultOnToggle):
    """Reaching each ending sends a check (ten ending ids)."""
    display_name = "Ending Checks"


class TrickUseChecks(DefaultOnToggle):
    """Using each trick card for the first time sends a check."""
    display_name = "Trick Use Checks"


class DrinkUnlockChecks(DefaultOnToggle):
    """The moments the vanilla game would unlock a drink become checks. The drink itself
    comes from the multiworld instead."""
    display_name = "Drink Unlock Checks"


class ShuffleKeyItems(DefaultOnToggle):
    """Silver Key, Golden Key and Goddess Fragment are shuffled; finding them sends a check.
    Off: keys are vanilla and never gate anything."""
    display_name = "Shuffle Key Items"


class SoulChecks(Choice):
    """Which acquired souls send checks.
    common: the 11 common souls. common_and_special: plus the Gold and Silver souls.
    all: plus the 41 unique souls (random draws, long games)."""
    display_name = "Soul Checks"
    option_none = 0
    option_common = 1
    option_common_and_special = 2
    option_all = 3
    default = 1


class SecretChecks(DefaultOnToggle):
    """Finding the rabbit memo and holding 50 / 99 coins send checks."""
    display_name = "Secret Checks"


class TrickRankUpItems(Toggle):
    """Also shuffle the eight ranked trick cards (ids 101-104, 201-204) as useful items.
    Their effect is unverified, so this is off by default."""
    display_name = "Trick Rank-Up Items"


class Traps(Toggle):
    """Replace some filler with traps: Chaser (instant alcohol), Hangover (-1 tolerance),
    Trick Tax (-10 coins)."""
    display_name = "Traps"


class TrapPercentage(Range):
    """Percentage of filler that becomes traps when Traps is on."""
    display_name = "Trap Percentage"
    range_start = 0
    range_end = 100
    default = 20


@dataclass
class DrunkenGoddessRefluxOptions(PerGameCommonOptions):
    required_endings: RequiredEndings
    starting_tricks: StartingTricks
    starting_drinks: StartingDrinks
    battle_win_checks: BattleWinChecks
    ending_checks: EndingChecks
    trick_use_checks: TrickUseChecks
    drink_unlock_checks: DrinkUnlockChecks
    shuffle_key_items: ShuffleKeyItems
    soul_checks: SoulChecks
    secret_checks: SecretChecks
    trick_rank_up_items: TrickRankUpItems
    traps: Traps
    trap_percentage: TrapPercentage
    death_link: DeathLink
    start_inventory_from_pool: StartInventoryPool
