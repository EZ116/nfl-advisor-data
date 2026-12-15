# Battle Royale early projection review

Page: https://ez116.github.io/nfl-advisor-data/br/review/ (add `?wk=15` for an older week)

## Sit calls: `calls.csv`
One row per call. Edit on github.com (pencil icon), then Commit changes; the build reruns in about 2 minutes.

```
week,player,team,sit_pct,share,note
16,Trevor Lawrence,JAX,75,,
16,Jahmyr Gibbs,DET,0,,back
16,Jeremiyah Love,ARI,0,60,60% of ARI backfield
```
- `sit_pct`: 100 = out (his work goes to teammates), 1-99 = shown in the Sit % column, 0 = playing.
- A player who is not on his team's last ETR sheet comes back only if he has a row here (`0` or a sit %).
- `share`: optional, his % of his position group's projected points.
- Only rows for the week being built are used.

Players on last week's sheet who took no snaps last week are left out unless they have a row here. The page lists them under "Missed WkN".

## Lines: `lines.csv` (optional)
`week,away,home,home_spread,total`, e.g. `15,JAX,HOU,-3.5,44.5` (negative = home favored).
Games without a row use nflverse lines, which can lag FanDuel; the page marks those "nflverse line, check it".

## When it runs
`.github/workflows/br-early.yml`: Tuesday 9 AM and 9 PM ET, whenever `br/input/sheet.tsv` is pasted, and whenever `calls.csv` or `lines.csv` changes.
It builds the week after the last finished week, once nflverse has that week's stats. It writes only `br/review/` and `br/early/sheets/`, never `br/input/`, so it does not rebuild Battle Royale.

ETR history: `br/early/etr/` (Weeks 7-14) plus each pasted `sheet.tsv`, archived to `br/early/sheets/`.

## Push to BR
The review page's **Push to BR** button opens GitHub with a push file filled in (br/review/push/wkNN-<time>.json, holding only your edits and sit %s). Press **Commit changes** there.
The "Push to BR" Action (br/early/push.py) then writes every team's projections to br/input/sheet.tsv and the sit calls to build.json, and starts the Battle Royale rebuild.
It waits until BR's loaded Sunday draft pool is that week's (it checks every 2 hours), and a sheet pasted after the push wins. Its state shows on the review page and in br/review/push/status.json.
