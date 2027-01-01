# Organization migration checklist

`python-to-rust` moved from `fordjm/python-to-rust` to `sparks-and-grease/python-to-rust`. This checklist covers the rest of the session after the transfer (#40) and the infra pull request for #41. Jason runs every step with his own login, in bash. The infra pull request must be applied before botatorium is invited to the org (#43).

Related issues: [#40](https://github.com/sparks-and-grease/python-to-rust/issues/40), [#41](https://github.com/sparks-and-grease/python-to-rust/issues/41), [#42](https://github.com/sparks-and-grease/python-to-rust/issues/42), [#43](https://github.com/sparks-and-grease/python-to-rust/issues/43).

Keep Infrastructure Apply and Infrastructure Drift disabled until step (c).

## (a) Secrets and tokens

- [ ] Check that the `infra` environment survived the transfer: Jason (`fordjm`) is a required reviewer, and the deployment branch policy allows `main` only.

```bash
gh api repos/sparks-and-grease/python-to-rust/environments/infra \
  --jq '{reviewers: [.protection_rules[] | select(.type=="required_reviewers") | .reviewers[].reviewer.login], policy: .deployment_branch_policy}'
gh api repos/sparks-and-grease/python-to-rust/environments/infra/deployment-branch-policies --jq '.branch_policies[].name'
```

- [ ] Create two new fine-grained tokens with resource owner **sparks-and-grease**, repository access **python-to-rust** only, and a 30-day expiry. The org requires owner approval for fine-grained tokens and caps their lifetime at 30 days.
  - **Write token**, stored as the `infra` environment secret `GH_INFRA_TOKEN`: **Administration: read and write**, plus **Issues: write** (the manifest manages labels) and **Metadata: read** (added automatically). gh-infra needs Administration: write to apply rulesets, and to read the bypass actors of a ruleset whose manifest sets `bypass_actors`.
  - **Read token**, stored as `GH_INFRA_READ_TOKEN`: **Administration: read** and **Metadata: read**, plus **Issues: read** for labels. Treat this token as readable by bots.
- [ ] Keep the same secret names, so no workflow changes. Store both as `infra` environment secrets if the environment accepts the read token; otherwise keep `GH_INFRA_READ_TOKEN` where it is today and record where. Never paste a token into an issue, pull request, or chat.
- [ ] Revoke the old tokens that belonged to the personal repository once the new ones work.

Permissions follow the gh-infra v0.27.1 [CI/CD authentication table](https://github.com/babarot/gh-infra/blob/v0.27.1/docs/src/content/docs/patterns/ci-cd.md#authentication) and [labels](https://github.com/babarot/gh-infra/blob/v0.27.1/docs/src/content/docs/resources/repository/labels.md).

One open point: that table says reading a ruleset whose manifest sets `bypass_actors` needs Administration: write, and `.github/infra.yaml` sets bypass actors on all three rulesets. If so, a read token with Administration: read cannot plan them, and Infrastructure Plan and Infrastructure Drift would fail. Watch for this in step (b). If it happens, Jason and CISO decide whether the read token gets Administration: write.

## (b) Plan and compare

From an up-to-date `main` that includes the merged infra pull request, or from the pull request branch before merge:

```bash
gh infra plan .github/infra.yaml
gh infra plan .github/infra-admin/actions-policies.yaml
```

- [ ] Compare the result with the pre-transfer snapshot from #40.
- [ ] Watch the `pull_request_target` event policy: "Allow bot labeling workflow" should still allow `pull_request_target` and `issues` for `.github/workflows/label-bot-items.yaml` only.
- [ ] Watch the `infra` environment reviewer.
- [ ] For `.github/infra.yaml`, expect only the owner change (none on GitHub) and the two new rulesets, "Bot branches only" and "No tags", as creates. The "Protect main: python-to-rust" ruleset should show no change.

## (c) Merge, apply, and re-enable

- [ ] CISO reviews the infra pull request (#42). Jason reviews and merges it.
- [ ] Apply both manifests locally from the merged `main`:

```bash
git checkout main && git pull
gh infra apply .github/infra.yaml
gh infra apply .github/infra-admin/actions-policies.yaml
```

- [ ] Re-enable the two workflows and run drift once:

```bash
gh workflow enable infra-apply.yaml --repo sparks-and-grease/python-to-rust
gh workflow enable infra-drift.yaml --repo sparks-and-grease/python-to-rust
gh workflow run infra-drift.yaml --repo sparks-and-grease/python-to-rust --ref main
gh run list --repo sparks-and-grease/python-to-rust --workflow infra-drift.yaml --limit 1
```

- [ ] Confirm the drift run is green and the three rulesets are active.

## (d) Then continue

- [ ] Only after (a) through (c) pass, continue with #43: invite botatorium to the org with access to python-to-rust only, and set up its tokens.

## Branch naming

Bots push working branches named `bot/<role>/<short-description>`, for example `bot/pywrighter/fix-parser`. Roles: `pywrighter`, `merge-cop`, `archimedes`, `devops-doctor`.

The "Bot branches only" ruleset blocks creating, updating, and deleting every branch except `bot/**` and `main`. `main` is excluded because it has its own ruleset, "Protect main: python-to-rust", and receives merges; an update restriction on `main` would block normal pull request merges. The "No tags" ruleset blocks creating, updating, and deleting every tag. Jason, as repository admin, is the only bypass on both, in `always` mode. "Protect main" is unchanged: 1 approval, stale reviews dismissed, last-push approval, code-owner review, required checks `pytest` and `Analyze (python)` (strict), squash-only merges.

## Accepted limits

- All bots share one botatorium identity and token. Least privilege and attribution between bots are conventions, enforced only by Jason's review.
- `bot:*` labels and the `Author bot:` and `Filed by:` lines are self-reported and never gate trust.
- With bots pushing branches in this repository, the `infra` environment gate (main only, Jason as required reviewer) is the boundary that must hold every write-capable secret.
