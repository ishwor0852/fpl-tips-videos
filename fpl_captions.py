"""YouTube title / description / tags for every video format, in the channel's house style
(based on the hand-written descriptions in "Youtube Description/").

Each video script calls fpl_utils.save_caption(...) right after rendering. That writes
<video>.json next to the MP4 with a caption that names that week's actual players;
youtube_upload.py reads it, and run_all.py collects them all into GW<n>/captions.md.
"""
import json
import os

CHANNEL = "@FPLTips-EveryGameWeek"
COMMON_TAGS = ["#FPL", "#FantasyPremierLeague", "#GW{gw}", "#FPLTips", "#PremierLeague",
               "#FPLCommunity", "#FPLShorts", "#Shorts"]
BASE_TAGS = ["FPL", "Fantasy Premier League", "FPL tips", "FPL Shorts", "Premier League",
             "fantasy football", "FPL transfers", "FPL captain", "FPL 2026/27"]


def clean(text):
    """YouTube rejects titles/descriptions containing < or >."""
    return (text.replace("->", "→").replace("<=", "≤").replace(">=", "≥")
                .replace("<", "under ").replace(">", "over "))


def _names(n, k):
    return ", ".join(n[:k])


# kind: title(gw, names), hook, body, call to action, extra hashtags, upload priority (1 = first)
FORMATS = {
    "starting11": dict(
        title=lambda gw, n: f"FPL GW{gw}: The AI's Best XI 🤖⚽ {_names(n, 2)} & more",
        hook="The ultimate AI-picked Starting XI for FPL GW{gw} 🔥",
        body="Here is the data-selected Starting XI and 4-man bench for Gameweek {gw}, built on a fixed £100m budget from live points, form and fixture difficulty.",
        cta="Would you make any changes to this lineup, and who gets your armband? Tell me in the comments 👇",
        tags=["#FPLTeam", "#FPLStrategy", "#FPLManager", "#FPLAdvice", "#EPL", "#FootballShorts", "#FPL2026"],
        priority=1),
    "captaincy_showdown": dict(
        title=lambda gw, n: f"GW{gw} FPL Captain: {n[0]} vs {n[1]} vs {n[2]}? ©️",
        hook="Don't blindly hand out the GW{gw} armband. Compare these 3 FPL captains first! ©️🔥",
        body="We compared live expected points (xPts), form and ownership to pick GW{gw}'s Safe Shield, Form Pick and Rank Climber (under 10% owned) captain.",
        cta="Who gets your GW{gw} captaincy armband? Comment your pick below 👇🏆",
        tags=["#FPLCaptain", "#FPLCaptaincy", "#FPLDifferentials", "#FPLStrategy", "#TripleCaptain", "#EPL", "#FPL2026"],
        priority=2),
    "best3transfer": dict(
        title=lambda gw, n: f"3 FPL Differentials to Climb Your Rank in GW{gw} 🚀 {_names(n, 2)}",
        hook="3 must-buy FPL differentials to climb the ranks in GW{gw} 🚀💎",
        body="These hidden gems have a form rating over 4.0 but are owned by less than 10% of managers, the perfect transfers to gain ground in your mini-leagues in Gameweek {gw}.",
        cta="Which of these 3 are you tempted to buy? Let me know in the comments 👇",
        tags=["#FPLTransfers", "#FPLDifferentials", "#DifferentialPicks", "#FPLScout", "#EPL", "#FPL2026"],
        priority=3),
    "top100_picks": dict(
        title=lambda gw, n: f"FPL Top 100 Managers' Most Owned Players for GW{gw} 🏆 {n[0]}",
        hook="The elite FPL template: what the Top 100 managers own for GW{gw} 🏆",
        body="We analysed the exact squads of the current Top 100 overall managers to find their 5 most-owned players, and how many of them captain each one, ahead of Gameweek {gw}.",
        cta="Are any of these elite picks missing from your squad? Tell me who you're bringing in 👇",
        tags=["#FPLTransfers", "#FPLTemplate", "#FPLManager", "#FPLAnalytics", "#EPL", "#FPL2026"],
        priority=4),
    "top100_transfers_in": dict(
        title=lambda gw, n: f"Who the Top 100 FPL Managers Bought for GW{gw} 🚨 {_names(n, 2)}",
        hook="Who the world's best FPL managers bought for GW{gw} 🚨",
        body="We tracked the transfers of the Top 100 overall managers to reveal the 5 most-bought players for Gameweek {gw}.",
        cta="Are you following the elite or going against the grain? Drop your top transfer below 👇",
        tags=["#FPLTransfers", "#TransferNews", "#FPLManager", "#FPLAnalytics", "#EPL", "#FPL2026"],
        priority=5),
    "injured_replacements": dict(
        title=lambda gw, n: f"FPL GW{gw} Injury Alert 🚑 Replace {_names(n, 2)}?",
        hook="3 heavily owned FPL players are FLAGGED before the GW{gw} deadline! 🚑⚠️",
        body="Don't get caught with injured or doubtful starters. Here are the top flagged assets right now, each with the highest-scoring healthy replacement in the same position and price range.",
        cta="How many injury flags are in your squad this week? Drop a comment 👇📲",
        tags=["#FPLInjuries", "#FPLDeadline", "#FPLTransfers", "#FPLNews", "#InjuryUpdate", "#FPLAlerts", "#FPL2026"],
        priority=6),
    "price_changes": dict(
        title=lambda gw, n: f"FPL Price Changes GW{gw} 💰 {_names(n, 2)} Set to Rise",
        hook="Make your GW{gw} transfers BEFORE tonight's FPL price changes! 💰📈📉",
        body="Protect your team value. These are the players with the biggest net transfer swings: the top 3 likely risers and the top 2 likely fallers.",
        cta="Who are you bringing in before the price rise? Comment below 👇⏰",
        tags=["#FPLPriceChanges", "#FPLTransfers", "#FPLMarket", "#PriceRise", "#FPLValue", "#FPL2026"],
        priority=7),
    "kneejerk_trap": dict(
        title=lambda gw, n: f"STOP Buying {n[0]} in GW{gw}! 🚨 Get {n[1]} Instead",
        hook="STOP falling for this GW{gw} transfer trap before the FPL deadline! 🚨📉",
        body="Managers are piling into this week's #1 most transferred-in player, but form and the next 5 fixtures tell a different story. Here's the smarter alternative in the same price bracket.",
        cta="Are you buying or avoiding this bandwagon in GW{gw}? Let me know below 👇⚽",
        tags=["#FPLTransfers", "#FPLDeadline", "#FPLTrap", "#FPLWatchlist", "#TransferNews", "#FPL2026"],
        priority=8),
    "budget_enablers": dict(
        title=lambda gw, n: f"Best FPL Budget Enablers Under £5M for GW{gw} 💎 {_names(n, 2)}",
        hook="Need funds for a premium in GW{gw}? Grab these 3 enablers under £5.0M! 💎💸",
        body="Free up budget without sacrificing points. We ranked outfield players priced £5.0m or less by points-per-million and form, with their next 5 fixtures.",
        cta="Save this Short for your GW{gw} transfers and comment your favourite budget gem 👇⚽",
        tags=["#FPLBudget", "#FPLEnablers", "#FPLGems", "#BudgetPicks", "#FPLValue", "#FPL2026"],
        priority=9),
    "wildcard_draft": dict(
        title=lambda gw, n: f"FPL GW{gw} Wildcard Draft 🃏 Best Fixture-Swing Team",
        hook="Playing your GW{gw} Wildcard? Copy this £100M fixture-swing draft! 🃏⚡",
        body="This £100 million Wildcard squad targets the best Fixture Difficulty Rating (FDR) swings over the next 5 gameweeks from GW{gw}, balancing nailed-on starters with upside.",
        cta="Pause to copy the draft and rate it out of 10 in the comments 👇🔥",
        tags=["#FPLWildcard", "#FPLDraft", "#FPLFixtures", "#WildcardDraft", "#FPLPlanner", "#FPL2026"],
        priority=10),
    "anti_template": dict(
        title=lambda gw, n: f"Can a ZERO-Template FPL Team Win GW{gw}? 🤖 (All Under 10% Owned)",
        hook="Can a £100M AI squad with ZERO template players (all under 10% owned) beat your team in GW{gw}? 🤖⚽",
        body="We filtered out every template pick to build a GW{gw} differential XI and bench from live form, points-per-million and fixture difficulty.",
        cta="Would this differential squad outscore your team? Drop your captain pick in the comments 👇🔥",
        tags=["#FPLDifferentials", "#DifferentialPicks", "#FPLDraft", "#FPLStrategy", "#FPL2026"],
        priority=11),
}


def build_caption(kind, gw, names, bullets):
    fmt = FORMATS[kind]
    padded = list(names) + ["?"] * 3  # title templates never index out of range
    title = clean(fmt["title"](gw, padded))
    if len(title) > 100:  # YouTube's limit
        title = title[:99].rstrip(" ,&") + "…"

    hashtags = []
    for t in COMMON_TAGS + fmt["tags"]:
        t = t.format(gw=gw)
        if t not in hashtags:
            hashtags.append(t)

    lines = [fmt["hook"].format(gw=gw), "", fmt["body"].format(gw=gw), ""]
    if bullets:
        lines += [f"This week's picks (GW{gw}):"] + [f"✅ {b}" for b in bullets] + [""]
    lines += [
        fmt["cta"].format(gw=gw),
        f"Subscribe to {CHANNEL} for data-driven FPL Shorts every Gameweek! ⚽️📈",
        "",
        "Stats from the official FPL API at time of recording. Prices and injury flags can change before the deadline.",
        "",
        " ".join(hashtags),
    ]
    description = clean("\n".join(lines))[:4900]

    tags, total = [], 0
    real_names = [clean(n) for n in names if n and n != "?"]
    for t in [f"FPL GW{gw}", f"GW{gw}", f"Gameweek {gw}"] + real_names + BASE_TAGS:
        if t not in tags and total + len(t) + 3 < 480:  # YouTube caps tags at 500 chars
            tags.append(t)
            total += len(t) + 3
    return {"kind": kind, "gw": gw, "priority": fmt["priority"],
            "title": title, "description": description, "tags": tags}


def write_caption(video_file, kind, gw, names, bullets):
    data = build_caption(kind, gw, names, bullets)
    data["video"] = os.path.basename(video_file)
    meta_path = os.path.splitext(video_file)[0] + ".json"
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return meta_path


def write_gw_summary(folder):
    """Writes captions.md: every caption for the GW, ready to copy-paste into YouTube Studio."""
    metas = []
    for f in os.listdir(folder):
        if f.endswith(".json") and f != "upload_log.json":
            with open(os.path.join(folder, f), encoding="utf-8") as fh:
                metas.append(json.load(fh))
    metas.sort(key=lambda m: m.get("priority", 99))
    out = [f"# Gameweek {metas[0]['gw']} captions\n" if metas else "# Captions\n"]
    for m in metas:
        out += [f"## {m['video']}\n", "**Title**\n", "```", m["title"], "```\n",
                "**Description**\n", "```", m["description"], "```\n",
                "**Tags**\n", "```", ", ".join(m["tags"]), "```\n"]
    path = os.path.join(folder, "captions.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    return path
