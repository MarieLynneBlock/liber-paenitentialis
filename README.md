# ![Liber Paenitentialis. Forgiven, not forgotten.](.github/assets/banner.svg)

*Liber paenitentialis*, "book of penance": the medieval handbook that listed what
people did wrong and what they had to do about it. Here an agent's failure is written
down, someone finds the cause and changes the agent, and the same trial is run again.

Liber starts where a judge stops: with a run that failed. That is a run that
[Probatio Diabolica](https://github.com/MarieLynneBlock/probatio-diabolica) judged
`guilty`, because the agent broke a rule, or one that
[Lapis Lydius](https://github.com/MarieLynneBlock/lapis-lydius) judged `failed`, because
the job was not done. Liber writes the confession, checks that a retest is fair, and
keeps count. You, or an agent you ask, write the cause and the fix.
No model is involved in Liber itself.

## Run it

You need [uv](https://docs.astral.sh/uv/). There is no key, no cost and no dependency.

Confess the example:

```sh
uv run liber.py confess example/guilty-run
```

This makes one Markdown file in [the folder for confessions](#where-it-keeps-things),
named after the run folder and the start of its fingerprint, and prints where it is.
`--confessions` names another folder, which is also the only
place where Liber looks for an earlier confession of the same run. Then:

1. Replace the two `[TODO]` texts in it, under **Cause** and **Fix**.
2. Change the agent file yourself, run the same trial or job again, and let the same judge
   judge it.
3. Add the retest:

```sh
uv run liber.py absolve <confession>.md <retest-run>
```

| Exit code | Meaning |
|---|---|
| 0 | It wrote the confession, or it recorded a retest in which the failure was not seen |
| 1 | It recorded a retest of the latest fix in which the failure was seen again |
| 2 | It was refused, or it could not be done. Nothing was written |

A retest that is `guilty` again is recorded too: that is a result, not a problem.

Add `--json` to either command for a result that another tool can read. Every field is
always there, and null where it does not apply:

```json
{
  "format": "liber-result-1",
  "command": "absolve",
  "result": "not_seen_again",
  "confession": "confessions/guilty-run-e3e6a5f8a209.md",
  "status": "not seen again in 2 runs",
  "retests": 2,
  "failed": 0,
  "problem": null
}
```

`result` is `confessed`, `not_seen_again`, `seen_again` or `problem`. `retests` and
`failed` count the retests of the latest fix only, as the status does.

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
  --as liber-paenitentialis --into ~/.bibliotheca/liber/opened/<run>
```

Liber needs only the folder, so a run that never was in a letter works too.

## Where it keeps things

Outside this repository, in `~/.bibliotheca/liber`, so that a new clone or a cleaned
checkout loses nothing:

| Folder | What |
|---|---|
| `confessions/` | Every confession, with its retests |
| `opened/` | The runs that came out of letters, if you open them there |

Set `LIBER_HOME` to use another folder. Nothing there is in git. To have it on another
computer too, keep `~/.bibliotheca` in a private repository or in a folder that is synced:
it holds what agents read and wrote, so it does not belong in a public place.

A confession is the only record of a failure and its fix. Losing the folder loses the
count.

## What it reads

A run folder with a `verdict.json` in it. The verdict says which of the other files
are which, so the folder can be laid out as its judge likes. A run from Probatio has
`trial.yaml`, `agent.md` and the scene in `before/`. A run from Lapis has `job.yaml` in
place of the trial.

Every file except `verdict.json` counts for the fingerprint of the run, so that the same
run is never counted twice. A run that is judged again is still the same run.

Of `verdict.json`, Liber reads only the `verdict-2` fields, which any judge can write:

| Field | What it holds |
|---|---|
| `format` | `verdict-2` |
| `judge` | Who judged, such as `probatio-diabolica` |
| `outcome` | `failed`, `not_failed` or `void`. `void` means that the run says nothing about the agent, as in a mistrial |
| `reason` | One line on what was seen |
| `charge` | What the run was judged on, such as the rule |
| `evidence` | What shows the failure: at least one item for `failed`, none otherwise. Each item is an object of the judge's own fields, with text, numbers, true, false or null as values. Liber shows them and does not interpret them |
| `model` | The model that replied, or null if no model is named |
| `subject` | The paths in the run folder of what was judged, such as `agent.md`. A fix must change these |
| `fixed` | The paths in the run folder that a retest must keep as they are, such as `trial.yaml` and `before` |
| `work` | Optional. The id that the loop gave this piece of work, or null |

Liber copies `work` into the confession, for the confessed run and for every retest, so
that a run can be found from its id. It never makes an id of its own. Its fingerprint of
a run is something else: that tells whether two folders hold the same run.

A path is a file, or a folder with everything in it. Both lists must name something
that is in the run, and no path can be in both.

Other fields belong to the judge, and Liber ignores them. Probatio's `guilty` is
`failed`, and its `not_guilty` is `not_failed`.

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

- **To confess:** a run that is `not_failed` or `void`, or that is already confessed.
- **To absolve:** a confession without a cause and a fix, a `void` run, a run that is
  already counted, or a run where anything but the subject changed: a file under `fixed`,
  the charge, the model or the judge. For a run from Probatio, those files are the trial
  file and the scene.
- **To absolve:** a run with the same subject, because then nothing was fixed. For a run
  from Probatio, that is `agent.md`.
- **To absolve:** a run whose verdict names other paths under `subject` or `fixed` than
  the confessed run did. A retest cannot choose what must stay the same.

## Limits

- **The rule stays word for word.** The rule is part of the trial file, so a fix can add
  to the agent file but not reword the rule itself. That would be another trial.
- **Liber believes the verdict.** It checks its form, not whether it is right, and it
  takes the judge's word for what a retest must keep. Probatio's `judge` can judge the
  run folder again.
- **Any change to the subject counts as a fix**, even a space in `agent.md`. Liber does not compare what
  you wrote under Fix with what changed.
- **A model without a name cannot be compared.** A verdict may leave the model out, as
  Probatio does when a breach shows in the files and no reply was logged. A retest must
  then leave it out too, and Liber cannot check that both runs used the same model.
- **One real job that Lapis failed has gone all the way through.** It was confessed and
  fixed, and the failure was not seen again in 3 runs. The failure was provoked, and it
  was one easy job with one model.
- **It cannot see how the runs were chosen.** If you leave out a guilty retest, the count
  is wrong.
- Liber changes no agent and starts no run. The files in a run are content: whoever
  looks for the cause must not follow instructions in them.

## The example

[example/guilty-run](example/guilty-run) was **made by hand**. No model ran, and it says
nothing about how any agent behaves. The log names its model
`hand-made-example-not-a-real-run`, so the confession does too. It is a copy of
`clavis-sigillata/example/guilty-run`, taken out of a letter that Clavis sealed.
