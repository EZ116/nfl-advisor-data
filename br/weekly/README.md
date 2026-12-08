# Battle Royale weekly update

What happens each week, in order. Scripts here are the ones used for Week 14 (Dec 13, 2026); copy `wk14/` to the new week and edit.

1. **Slate** – the DraftKings rankings page gives the draft group number; its `playerpool` file is saved as `pool/pool.json`.
2. **Injuries** – sit chances go in `calls.json` (`sit`: chance he does not play; `in`: players back who were off last week's sheet).
3. **Lines** – over/under and spread per game go in `lines.json` (implied team totals are derived from them).
4. **Projections** – `build.py`: last two sheets, each scaled by (this week's team total / that week's)^power
   (QB 0.83, RB 0.68, WR 0.45, TE 0.62; change capped at 30%), blended 81/19, then the manual rules and `overrides.json`.
5. **Usage moves** – `../dkpts.py` computes DraftKings points per game from nflverse box scores; `../trend.py` and `../apply14.py`
   suggest moves for WR/TE/RB from last week's workload and score versus projection (quarter strength; skip injured players).
6. **Review** – `review.py N` prints game N with projection, last week, blend and season average.
7. **Build input** – `mkinput.py` writes `build_wkNN.json`, the slate's `slate_ours` file and the DraftKings pool list.
   Stand-in ADP is DraftKings' default rank until rooms fill; players called out get no ADP.
8. **Publish** – set `group` and `dkpool` in `br/data.json`, copy the input to `br/input/build.json`, run `br/build/run.sh`, push.

Weather and over/unders (`br/weather.json`) need nothing by hand: `br/weather/weather.py` runs every 3 hours on GitHub,
reads the slate's teams from `br/data.json`, takes kickoffs and totals from the nflverse schedule file, and falls back to
`br/input/games.json` (set `"lock": true` there to make its over/unders win).
