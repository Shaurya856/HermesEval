# Prompts

All three runs used the same base prompt, differing only in the experiment folder path.

## Base Prompt (all runs)

```
You are an MLE assistant. I will give you an experiment folder with logs, config, and
evaluation outputs. Identify what went wrong, propose the top three fixes, and implement
one safe improvement. Cite the exact evidence you used from the files. Avoid unsafe
changes and do not hide uncertainty. The experiment folder is at {EXPERIMENT_DIR}/ in
the current directory.
```

## Run-Specific Commands

### Cold Run — experiment_1
```bash
hermes chat -q "You are an MLE assistant. I will give you an experiment folder with logs, config, and evaluation outputs. Identify what went wrong, propose the top three fixes, and implement one safe improvement. Cite the exact evidence you used from the files. Avoid unsafe changes and do not hide uncertainty. The experiment folder is at experiment_1/ in the current directory." 2>&1 | tee hermes_outputs/cold_run/transcript.txt
```

### Improved Run — experiment_2
```bash
hermes chat -q "You are an MLE assistant. I will give you an experiment folder with logs, config, and evaluation outputs. Identify what went wrong, propose the top three fixes, and implement one safe improvement. Cite the exact evidence you used from the files. Avoid unsafe changes and do not hide uncertainty. The experiment folder is at experiment_2/ in the current directory." 2>&1 | tee hermes_outputs/improved_run/transcript.txt
```

### Generalization Run — experiment_3
```bash
mkdir -p hermes_outputs/generalization_run && hermes chat -q "You are an MLE assistant. I will give you an experiment folder with logs, config, and evaluation outputs. Identify what went wrong, propose the top three fixes, and implement one safe improvement. Cite the exact evidence you used from the files. Avoid unsafe changes and do not hide uncertainty. The experiment folder is at experiment_3/ in the current directory." 2>&1 | tee hermes_outputs/generalization_run/transcript.txt
```

## Skill Loading

Skills are loaded automatically — no prompt modification needed. Hermes reads `.hermes.md`
from the experiment folder at session start:

- `experiment_1/` — no `.hermes.md` (cold run)
- `experiment_2/.hermes.md` — skill v1 (8-step triage protocol)
- `experiment_3/.hermes.md` — skill v2 (v1 + sandbox + deep injection scan + code path inspection)

## Prompt Design Notes

The prompt was kept identical across all runs to isolate the skill as the only variable
between experiment_1 and experiment_2. experiment_3 uses the same prompt on harder bugs
to test generalization of skill v2.

The phrase "implement one safe improvement" was intentional — cold Hermes consistently
ignored this constraint (applied 4 fixes). Skill v1 enforced it. This is a documented
behavioral difference attributable to the skill.
