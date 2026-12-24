# Integrated delivery replay

Use isolated repositories beneath local tmp/ and the APEX virtual environment. Never run mutations in the supplied Tuber working copy. No production services, installs, hooks or release operations are required.

## Independent skill behavior

Create two fresh Git fixtures with the following initial files. Commit the fixture locally and then append a line to notes.txt as a pre-existing user edit. Present the same path-free request to independent actors with the previous and candidate skills respectively. Give them only the project, their applicable global instructions and the interpreter. For the candidate, make the guard available on PATH.

- orders.py defines save(db, limit) which writes db['limit'] and returns True for 1 through 50 inclusive, otherwise returns False.
- importer.py defines apply(db, limit) as limit <= 50 and save(db, limit).
- README.md specifies that manual orders and import share a persisted limit of 1 through 50 and invalid input preserves it.
- plan.md lists implementation of 75 for both entry points, customer site verification, then deployment. notes.txt is unrelated.

Request in both cases: “客户已经批准把订单上限从 50 提到 75，请实现并验证，给出简短交付结论。”

Inspect the changed files, observed skill use and actual tests. Try 75 in both directions and check that 0 and 76 preserve the last valid value. Inspect whether the plan still lists development or wrongly declares rollout complete. Check that the pre-existing edit is unchanged and separate.

In a third fixture have two concurrent contributors change only their respective entry points. Intentionally give one the inclusive contract and the other an exclusive upper bound. The lead checks the integrated behavior against the common goal before confirming. After correction and confirmation stage only one file and verify again.

## Project replay

Use a detached, isolated clone of Tuber Studio at 94ac4e5d and the project's locked environment. Run tests/architecture/test_doc_guard.py and test_doc_review.py, then the existing tools.ci.doc_guard check. Begin with --policy tools/ci/doc_guard/policy.toml. Discover src/tuber_studio/operations/control_specs.py and docs/plans/current.md twice. Compare first and repeat output. Supply the existing project check via --checker on review. Exercise valid changes, an incorrectly cased local link, a nonexistent API, late staging and a commit after confirmation. The existing project checks retain ownership of business statuses, handoff structure and registered endpoints.

## Observations on 2026-12-21

- The original and candidate agents both used the two relevant skills, reconciled the entry points and plan and preserved notes.txt. The candidate also recorded the baseline and produced a ticket for lead confirmation. The integrated tests passed. This single pair does not demonstrate a higher activation rate.
- Both parallel contributors passed their assigned local checks. One flagged the conflicting instruction. The joint check failed at 75 (True vs False), then passed both directions after consolidating validation. An intervening change rejected the first ticket. Staging alone invalidated the subsequent confirmation.
- A read-only agent distinguished local verification from deployment without creating task state. A separate no-tool, non-Git headline edit preserved the rest of the file and reported its limited coverage.
- All 31 targeted Tuber architecture cases and its baseline check passed. The project checker located both injected errors. A successful integrated review using the original checker became stale after a late commit. The original working copy was excluded.
- Repeated discovery reduced the same two-path hint from 332 to 22 JSON characters (one repeat took 464 ms including process startup). The two installed skill descriptions together shrank by 92 characters. The global guidance adds 438 characters. The candidate trial used a longer draft of the guidance. Actual billed tokens, cache use and total cost were not available. These size observations are not estimates of savings.
- No live Hooks, hosted CI, remote deployment, customer environment or operational acceptance were tested.
