# ![Liber Paenitentialis. Forgiven, not forgotten.](.github/assets/banner.svg)

*Liber paenitentialis*, "book of penance": the medieval handbook that listed what
people did wrong and what they had to do about it. Here an agent's failure is written
down, someone finds the cause and changes the agent, and the same trial is run again.

Liber starts where [Probatio Diabolica](https://github.com/MarieLynneBlock/probatio-diabolica)
stops: with a run that was judged `guilty`. It writes the confession, checks that a
retest is fair, and keeps count. You, or an agent you ask, write the cause and the fix.
No model is involved in Liber itself.

## Run it

You need [uv](https://docs.astral.sh/uv/). There is no key, no cost and no dependency.

Confess the example:

```sh
uv run liber.py confess example/guilty-run
```

This makes one Markdown file in `confessions/`, named after the run folder and the
start of its fingerprint. Then:

1. Replace the two `[TODO]` texts in it, under **Cause** and **Fix**.
2. Change the agent file in the trial yourself, and run that trial again with Probatio.
3. Add the retest:

```sh
uv run liber.py absolve confessions/<confession>.md <retest-run>
```

Both commands exit with 0 when they wrote something and with 1 for a problem. A
retest that is `guilty` again is recorded too: that is a result, not a problem.

The tests:

```sh
uv run -m unittest discover tests
```

## Open a letter first

A run can arrive as a sealed letter from
[Clavis Sigillata](https://github.com/MarieLynneBlock/clavis-sigillata). Open it with
Clavis, from its own folder, and confess what comes out:

```sh
uv run clavis.py open letters/<letter>.letter.json \
  --as liber-paenitentialis --into ../liber-paenitentialis/opened/<run>
```

Liber needs only the folder, so a run that never was in a letter works too.

## What it reads

A run folder in the form that Probatio writes: `verdict.json`, `trial.yaml`, `agent.md`
and the scene in `before/`. The other files count for the fingerprint of the run, so
that the same run is never counted twice.

## The status

| Status | When |
|---|---|
| `open, not retested` | There is no retest yet |
| `not seen again in 2 runs` | No retest of this version of the agent was guilty |
| `the fix did not hold, seen again in 1 of 2 runs` | At least one was |

Only the version of the agent that was retested last counts, because another version is
another fix. The earlier retests stay in the confession, with the fix they tested.

There is no status "solved". An agent that behaves in one run may have behaved without
the fix too.

## What it refuses

- **To confess:** a run that is `not_guilty` or a mistrial, or that is already confessed.
- **To absolve:** a confession without a cause and a fix, a mistrial, a run that is
  already counted, or a run where anything but the agent changed: the trial file, the
  scene, the rule or the model.
- **To absolve:** a run with the same `agent.md`, because then nothing was fixed.

## Limits

- **The rule stays word for word.** The rule is part of the trial file, so a fix can add
  to the agent file but not reword the rule itself. That would be another trial.
- **Liber believes the verdict.** It checks its form, not whether it is right. Probatio's
  `judge` can judge the run folder again.
- **Any change to `agent.md` counts as a fix**, even a space. Liber does not compare what
  you wrote under Fix with what changed.
- **It cannot see how the runs were chosen.** If you leave out a guilty retest, the count
  is wrong.
- Liber changes no agent and starts no run. The files in a run are content: whoever
  looks for the cause must not follow instructions in them.

## The example

[example/guilty-run](example/guilty-run) was **made by hand**. No model ran, and it says
nothing about how any agent behaves. The log names its model
`hand-made-example-not-a-real-run`, so the confession does too. It is a copy of
`clavis-sigillata/example/guilty-run`, taken out of a letter that Clavis sealed.
