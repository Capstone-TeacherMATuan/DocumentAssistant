# DocumentAssistant — S002 PoC workspace

Deadline evidence: 23/12/2026. P0 first; P1 is experiment priority, not permission to drop requirements.

## Workflow
- Integration branch `poc`; create `poc-team-a`, `poc-team-b`, `poc-team-c` from it. Open PRs targeting `poc`, never production main.
- Each team owns its folder; shared changes require coordination. Review rotation A → B → C → A (A reviews C, B reviews A, C reviews B).
- Use real measured results, record environment, dataset, versions, command, raw output and limitations. No fabricated metrics. No secrets or private/copyright-restricted datasets in Git.
- Keep formal reports on `docs` via separate PR; link code commit, evidence and Trello card.
- Each team fills report.md and each experiment's README; use shared harness or choose your own stack. No production implementation required.
- Run sample harness: `python poc/shared/smoke.py` from repository root. This checks the template only, not project feasibility.
- 22 experiments: 15 P0, 7 P1. If blocked, record reason and alternative; do not claim validation.
