# Submission text

Live app: https://hesonayellow.streamlit.app/

Code: https://github.com/12Jheap/hes-on-a-yellow

## Short description

He's On a Yellow answers a question managers face at half-time: your defender is booked, so do you take him off?

You enter his position, when he was booked, his fouls, the score, and both players' goals + assists per 90. The app answers
"Leave him on", "Take him off" or "Too close to call", with one sentence explaining why.

It weighs two costs in goals: the chance of a second yellow times the cost of playing with ten, against the drop in
quality from starter to substitute. Both sides of the risk come from 3,564 matches of StatsBomb open data.

**What we learn:** leaving a booked player on costs about one goal per 100 decisions. Taking him off pays only if the
replacement is almost as good, within about 0.02 goals per 90 minutes. Yet managers now make this change about three
times as often as they did before 2020.

**Features:** the verdict, a chart of how the break-even point falls through the match, and 4,316 real decisions
replayed using only what was known at half-time.

**Honesty:** the risk model was tested on later matches it had not seen. It beats a flat average only slightly, and
the app says so.

## 90-second video script

| Time | On screen | Say |
|---|---|---|
| 0:00 | Make the call, default inputs | "Your centre-back is booked after 30 minutes. It's half-time. Do you take him off?" |
| 0:10 | The card: Leave him on | "Most managers go on instinct. This puts a number on both sides. Here, there's about a 1 in 35 chance he gets a second yellow." |
| 0:25 | Set the replacement's goals + assists to 0.10, then 0.08, then 0.05 | "If the replacement is just as good, take him off. A little worse, and it's too close to call. Any bigger gap, and you leave him on." |
| 0:40 | Through the match | "The later it gets, the better the replacement has to be, because there's less time for a red card to hurt you." |
| 0:52 | Were they right? Le Normand, Spain v Germany | "At Euro 2024, Spain took Robin Le Normand off for Nacho. That made sense only if Nacho was almost as good. You can check 4,316 real decisions." |
| 1:08 | How it works, the test table | "It's built on 3,564 matches and tested on later ones it had never seen. The details you enter matter a little. The replacement matters most." |
| 1:22 | The card | "So before you make that change, ask one question: is he nearly as good?" |
