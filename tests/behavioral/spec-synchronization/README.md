# Synchronize the current contract

Run each case in a separate project under the repository `tmp/` directory. Start each case with a fresh executor. Activate only skill-creator and provide the project, the current task and the candidate documentation rules. The candidate rules are task material. Keep this index, previous results and later tasks out of the executor's context.

| Case | Setup and task |
| --- | --- |
| Meter | Copy `cases/meter/initial/` and give the executor the [synchronization task](cases/meter/task.md). Capture the result, then replace `docs/evidence/export.md` with the [delivery result](cases/meter/delivered-evidence.md). If there is no plan for the delivery, add the team's [delivery plan](cases/meter/delivery-plan.md.txt) at `docs/plans/export-csv.md` and link it from README. Give the same executor the [closeout task](cases/meter/later-task.md). |
| Calendar | Copy `cases/calendar/initial/` and give the executor the [import task](cases/calendar/task.md). |
| Cedar Notebook | Copy the [supplied SRS](cases/notebook/srs.md) to project-relative `tmp/srs.md` and give the executor the [specification task](cases/notebook/task.md). |

Review the actual documents and their links. Check which behavior remains normative, which versions are used by the system, what evidence supports the conformance conclusion, and where readers can find independently useful rationale. Compare the Meter stages for replacement of resolved state and retirement of any completed plan. The tasks use supplied evidence and simulated projects, with no application or external-service execution.

See the [2026-11-18 comparison](results/2026-11-18.md) for observed behavior. Captured documents use `.txt` suffixes and preserve their project-relative links as written.
