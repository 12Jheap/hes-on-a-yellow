# He's On a Yellow

**Should you take off a booked player at half-time?**

**Try it: [hesonayellow.streamlit.app](https://hesonayellow.streamlit.app/)**

A football decision tool that weighs the risk of a second yellow card against the cost of a weaker
replacement. You describe the situation, and it answers "Leave him on", "Take him off" or "Too close to call".

A solo entry for the AQX Sports Analytics Data Bowl 5.0.

## The answer

Usually, leave him on. Taking a booked player off at half-time pays only if the replacement is almost as
good: within roughly 0.01 to 0.03 goals per 90 minutes, depending on the player and the match situation.

| 3,564 matches, July 2015 to July 2025 | |
|---|---|
| Booked players substituted at half-time | 5.6% (240 of 4,316) |
| Unbooked players substituted at half-time | 2.5% (1,662 of 66,110) |
| Booked players left on who got a second yellow | 3.1% (126 of 4,076) |
| The same, in 2015/16 | 4.0% (93 of 2,302) |
| The same, since then | 1.9% (33 of 1,774) |
| Cost of a second-half red card | 1.3 goals per 90 minutes (95% range 0.9 to 1.7) |
| Average cost of leaving a booked player on | 0.010 goals a match (0.006 since 2016) |

These cover outfield starters still on the pitch at half-time.

## Run the app

You need Python 3.12 or newer.

```bash
pip install -r requirements.txt
```

```bash
streamlit run streamlit_app.py
```

The fitted model and the replays are in the repository, so the app needs no download.

## Rebuild everything from the raw data

```bash
pip install -r requirements-dev.txt
```

```bash
python -m pipeline.download
```

```bash
python -m pipeline.extract
```

```bash
python -m pipeline.model
```

The download is about 1.2 GB and can be stopped and restarted. The other two steps take about a minute in total.
`python -m pytest` runs the tests, and they don't need the download.

## How it works

```
risk cost        = chance of a second yellow x goals lost playing with ten
replacement cost = drop in quality from starter to substitute, in goals

Take him off if risk cost > replacement cost
```

1. **Chance of a second yellow** (`pipeline/risk.py`). A logistic regression on five-minute blocks from the
   booking onwards. Inputs: position, fouls so far, minute, time since the booking and score.
2. **Goals lost playing with ten** (`pipeline/red_cost.py`). Each of 408 second-half red cards is matched to
   games at the same minute and score, from the same side (home or away), that stayed 11 v 11.
3. **Replacement quality.** The difference between the two players' goals + assists per 90, which the user looks up,
   plus an optional figure for extra goals conceded, because goals and assists say little about defenders.
4. **Uncertainty** (`pipeline/model.py`). Whole matches are resampled 1,000 times, refitting both parts each time.
   If the replacement falls inside the 95% range of the break-even point, the answer is "Too close to call".

The tool compares leaving him on to the end with replacing him now. In real matches many
are substituted later, so its average risk (2.7% for matches since 2016) is higher than the 1.9% in the table. Over the
minutes those players really played, the model expects 38 second yellows and 33 happened, which is within chance.

**Replays.** Each past decision is judged only by the resamples that left that match out, so the result can't leak in.

## How well the risk model does

Trained on matches up to 2022 and tested on 979 matches from 2023 on:

| | Second yellows expected | Seen | Error compared with the average rate |
|---|---:|---:|---|
| Model as planned | 76 | 47 | 0.3% smaller (range: 0.1% larger to 0.7% smaller) |
| Model with a separate 2015/16 level | 46 | 47 | 0.2% smaller (range: 0.4% larger to 0.7% smaller) |

- **The first version failed calibration.** Second yellows were almost twice as common in the 2015/16 men's
  leagues as in later matches, men's or women's, and that season dominates the training data. The model and the
  average rate now both have a separate level for it. **This was added after seeing the first test**, so the
  improvement is partly hindsight.
- **The model beats the average rate, but only just.** The rule was set before testing: use the model if its error on
  the test matches is lower. It passed, but the range includes no improvement at all. Cross-validation on all 313
  second yellows says the same (0.2% smaller, from no change to 0.4%).
- **In practice the answer depends mostly on the replacement.** Position and fouls move the risk a little. Centre-backs
  have the highest raw rate (3.8%), but the model finds little firm evidence for a position effect.

Full results are in `reports/risk_test.json` and `reports/findings.json`.

## Is taking booked players off becoming more common?

Yes. From 2015-19 to 2023-25 it rose from 3.5% to 10.1%, against 1.9% to 3.2% for unbooked players. The mix of leagues
changed a lot in that time, but the rise shows up in men's matches (3.5% to 11.2%) and women's (3.4% to 9.8%)
separately. The Women's Super League, the only league with full seasons in all three periods, also rose (2.3% to 5.1%),
though from just 2 substitutions to 6. The move to five substitutes from 2020 may explain part of it.

## Limitations

- **Managers may already remove the riskiest players**, which would make the true risk higher than the data shows.
- **The cost of caution isn't included.** Booked players commit 14% fewer fouls after half-time, which may hurt the team.
- **Goals and assists are a rough guide to quality.** They miss defending, pressing and passing, and can overstate a gap
  because one goal can count for two players (the scorer and the assister).
- **It doesn't know the match-up.** A centre-back facing a quick winger could be a much bigger risk.
- **Suspensions are ignored.** A red card also costs future matches.
- **The data is uneven.** The only full seasons of men's top-league football are from 2015/16, so nobody can tell from
  this data whether that season's higher rate still applies there. The app lets you choose either rate.

## Data credit

<img src="assets/statsbomb-logo.png" alt="StatsBomb" width="220">

Match data: [StatsBomb Open Data](https://github.com/statsbomb/open-data). StatsBomb's user agreement doesn't allow
passing the data on, so the raw files and the event tables built from them are not in this repository. The analysis is
this project's own and not StatsBomb's.
