-- DrunkenGoddessRefluxAP configuration. Edit freely; the mod reloads nothing at runtime, so restart the game.
return {
    DEBUG = true,            -- log every hook / applied item to the UE4SS console and UE4SS.log
    TRACE = false,           -- append every game call to trace.txt in the bridge folder (crash forensics)
    SELF_TEST = false,       -- once per launch: log IsDrinkUnlocked/IsSkillItemUnlocked for every asset and re-unlock one received drink
    POLL_MS = 1000,          -- how often items.txt / session.txt / deathlink.txt are polled
    HOOK_RETRY_TICKS = 60,   -- keep retrying hooks (Blueprint classes load late) for this many polls
    APPLY_RETRIES = 10,      -- in-game apply attempts per item before it is skipped

    -- Gating defaults. The bridge client's session.txt overrides these per slot.
    GATE_TRICKS = true,      -- IsSkillItemUnlocked returns false for trick cards not yet received
    GATE_DRINKS = true,      -- IsDrinkUnlocked returns false for drinks not yet received

    -- Native (C++) functions are found by short name through FindObject("Function", name),
    -- so their owning class does not need to be known. If that lookup fails in your build,
    -- press F7 in game to dump every Bacchus function and fill the full path here, e.g.
    --   AchieveEnding = "/Script/Bacchus.BCS_ProgressSubsystem:AchieveEnding",
    FUNCTION_PATHS = {},

    -- Blueprint functions must be addressed by full path (asset paths came from the game's .utoc).
    BP_HOOKS = {
        battle_win  = "/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.GA_MainGameState_BustBartender_C:K2_ActivateAbility",
        battle_lose = "/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustPlayer.GA_MainGameState_BustPlayer_C:K2_ActivateAbility",
        battle_draw = "/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBoth.GA_MainGameState_BustBoth_C:K2_ActivateAbility",
    },

    -- First poll that may touch the game (the save loads asynchronously after boot) and how often
    -- received drinks / key items are re-checked against the game's own lists.
    APPLY_START_TICK = 10,
    RESYNC_TICKS = 15,

    -- Freeze protection. The game's reveal animations wait for the thing they just unlocked to read as
    -- unlocked, and its battle state machine does not like unlocks arriving mid-animation.
    UNLOCK_GRACE_SECONDS = 45,  -- after the vanilla game unlocks a drink/card, its gate stays open this long
    APPLY_IN_BATTLE = false,    -- false: drinks, keys, coins and stat items wait until no battle is running

    -- Write discovery.txt automatically this many polls after the mod loads (0 = only on F7).
    AUTO_DISCOVERY_TICKS = 2,

    -- Short names resolved to full paths in discovery.txt (FindAllOf("Function") is not supported by UE4SS).
    DISCOVERY_FUNCTIONS = {
        "AchieveEnding",
        "IsEndingAchieved",
        "GetAchievedEndingIDs",
        "GetAchievedEndingCount",
        "OnEndingAchieved",
        "UnlockDrink",
        "UnlockDrinks",
        "IsDrinkUnlocked",
        "GetUnlockedDrinks",
        "OnDrinkUnlocked",
        "IsSkillItemUnlocked",
        "GetUnlockedSkillItems",
        "OnSkillItemUnlocked",
        "MarkAllUnlockedSkillItemsSeen",
        "GlobalUnlock",
        "VirtualUnlock",
        "Unlock",
        "IsUnlocked",
        "GrantKeyItem",
        "GrantKeyItems",
        "RemoveKeyItem",
        "HasKeyItem",
        "HasEverAcquiredKeyItem",
        "GetOwnedKeyItems",
        "GetAllKeyItems",
        "FindKeyItemByID",
        "HandleSoulAcquired",
        "OnSoulAcquired",
        "IsSoulAcquired",
        "GetSoulAcquiredCount",
        "GetAllSouls",
        "FindSoulByID",
        "MarkRabbitMemoAcquired",
        "HasAcquiredRabbitMemo",
        "IsRabbitFoundInSearch",
        "HandleCoinChanged",
        "OnCoinChanged",
        "GetCoin",
        "AddCoin",
        "SetCoin",
        "CalcVictoryCoinReward",
        "GetCurrentGameLevel",
        "SetCurrentGameLevel",
        "GetMaxGameLevel",
        "OnGameLevelChanged",
        "TryAdvanceGameLevelOnRoundStart",
        "GetRoundWinCount",
        "GetEachRoundWinCounts",
        "AdvanceToNextRound",
        "GetCurrentRoundIndex",
        "GetCurrentRoundNumber",
        "NotifyTrickUsed",
        "CanUseTrick",
        "SetTrickUseRestriction",
        "ClearTrickUseRestriction",
        "HasUsableTrick",
        "NotifyFamDefeatedBySkillItem",
        "GetInitialActiveTrickCount",
        "GetInitialActiveTrickCountBonus",
        "GetCurrentSkillItems",
        "GetCurrentSkillItemIDs",
        "AddCurrentSkillItem",
        "AddAlcoholMax",
        "GetAlcoholMax",
        "GetAlcohol",
        "AddCurrentAlcohol",
        "MultiplyAlcohol",
        "SetCurrentAlcoholPlayer",
        "WouldBustOnDrink",
        "GetDrinkerPlayer",
        "GetDrinkerBartender",
        "OnAchievementUnlocked",
        "IsAchievementDisabled",
        "UnlockAchievement",
        "TryUnlockAchievement",
        "ReportAchievement",
        "WriteAchievement",
        "GetCachedAchievementProgress",
        "StartNewGameWithDifficulty",
        "ResetProgressForNewGame",
        "DoesSaveDataExist",
        "IsInChallengeMode",
        "IsChallengeUnlocked",
    },

    -- Keybinds (UE4SS Key enum names)
    KEY_DUMP = "F7",         -- write discovery.txt (functions, data assets) to the bridge folder
    KEY_RESYNC = "F9",       -- re-apply all received items (keys, tolerance, slots)
}
