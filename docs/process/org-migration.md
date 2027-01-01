# Organization migration checklist

`python-to-rust` moved from `fordjm/python-to-rust` to `sparks-and-grease/python-to-rust`. This checklist covers the rest of the session after the transfer (#40) and the infra pull request for #41. Jason runs every step with his own login, in bash. The infra pull request must be applied before botatorium is invited to the org (#43).

Related issues: [#40](https://github.com/sparks-and-grease/python-to-rust/issues/40), [#41](https://github.com/sparks-and-grease/python-to-rust/issues/41), [#42](https://github.com/sparks-and-grease/python-to-rust/issues/42), [#43](https://github.com/sparks-and-grease/python-to-rust/issues/43).

Keep Infrastructure Apply, Infrastructure Drift, and Infrastructure Plan disabled until the follow-up workflow pull request that moves the plan/drift token into the `infra-read` environment has merged (see step (a)). If Infrastructure Plan is still enabled, disable it now:

```bash
gh workflow disable infra-plan.yaml --repo sparks-and-grease/python-to-rust
```

## (a) Secrets and tokens

- [ ] Check that the `infra` environment survived the transfer: Jason (`fordjm`) is a required reviewer, and the deployment branch policy allows `main` only.

```bash
gh api repos/sparks-and-grease/python-to-rust/environments/infra \
  --jq '{reviewers: [.protection_rules[] | select(.type=="required_reviewers") | .reviewers[].reviewer.login], policy: .deployment_branch_policy}'
gh api repos/sparks-and-grease/python-to-rust/environments/infra/deployment-branch-policies --jq '.branch_policies[].name'
```

- [ ] Create two new fine-grained tokens with resource owner **sparks-and-grease**, repository access **python-to-rust** only, and a 30-day expiry. The org requires owner approval for fine-grained tokens and caps their lifetime at 30 days. Permissions follow the gh-infra v0.27.1 [CI/CD authentication table](https://github.com/babarot/gh-infra/blob/v0.27.1/docs/src/content/docs/patterns/ci-cd.md#authentication): for rulesets, `plan` reads with "Metadata (Administration: write for a ruleset whose `bypass_actors` the manifest sets)", and for labels it reads with Issues: read.
  - **Write token**, stored as the `infra` environment secret `GH_INFRA_TOKEN`. The `infra` environment allows `main` only and has Jason as required reviewer. Permissions: **Administration: read and write**, **Issues: write** (the manifest manages labels), and **Metadata: read** (added automatically).
  - **Plan/drift token**, stored as `GH_INFRA_READ_TOKEN` in a new `infra-read` environment (next item). This token is **admin-write**: `.github/infra.yaml` sets `bypass_actors` on all three rulesets, so planning them needs Administration: write. Permissions: **Administration: read and write**, **Issues: read** (labels), and **Metadata: read** (added automatically). No bot branch may be able to reach it.
- [ ] Create the environment `infra-read`: Settings, Environments, New environment. Under **Deployment branches and tags**, choose **Selected branches and tags** and add `main`. Add no required reviewers: drift runs only from `main`, and its workflow changes only through a reviewed merge. Store the plan/drift token there as the environment secret `GH_INFRA_READ_TOKEN`, for example:

```bash
gh secret set GH_INFRA_READ_TOKEN --env infra-read -R sparks-and-grease/python-to-rust
```

  Check the environment:

```bash
gh api repos/sparks-and-grease/python-to-rust/environments/infra-read \
  --jq '{reviewers: [.protection_rules[] | select(.type=="required_reviewers") | .reviewers[].reviewer.login], policy: .deployment_branch_policy}'
gh api repos/sparks-and-grease/python-to-rust/environments/infra-read/deployment-branch-policies --jq '.branch_policies[].name'
```

  Expect `reviewers` to be empty, a custom branch policy, and `main` as the only allowed branch.
- [ ] Delete the repository-level copy of the plan/drift token, if one exists. A leftover repository-level copy is readable by any workflow run, including runs on bot branches, which undoes this design.

```bash
gh secret delete GH_INFRA_READ_TOKEN -R sparks-and-grease/python-to-rust
```

- [ ] Confirm where the secrets live (names only, never values):

```bash
gh secret list -R sparks-and-grease/python-to-rust
gh secret list -R sparks-and-grease/python-to-rust --env infra-read
gh secret list -R sparks-and-grease/python-to-rust --env infra
```

  Expect: no `GH_INFRA_READ_TOKEN` at the repository level; `GH_INFRA_READ_TOKEN` under `infra-read`; `GH_INFRA_TOKEN` under `infra`.
- [ ] Never paste a token into an issue, pull request, or chat.
- [ ] Revoke the old tokens that belonged to the personal repository once the new ones work.
- [ ] Infrastructure Plan and Infrastructure Drift stay disabled until the follow-up workflow pull request merges. That pull request gives drift `environment: infra-read` and deletes Infrastructure Plan. After it merges, re-enable Infrastructure Apply and Infrastructure Drift only (step (c)).
- [ ] Before merging any change to `.github/infra.yaml`, run `gh infra plan` locally and compare the result with the pull request. The follow-up pull request adds this as a checklist item in the pull request template.

## (b) Plan and compare

From an up-to-date `main` that includes the merged infra pull request, or from the pull request branch before merge:

```bash
gh infra plan .github/infra.yaml
```

- [ ] Compare the result with the pre-transfer snapshot from #40.
- [ ] Watch the `pull_request_target` event policy: "Allow bot labeling workflow" should still allow `pull_request_target` and `issues` for `.github/workflows/label-bot-items.yaml` only.
- [ ] Watch the `infra` environment reviewer.
- [ ] For `.github/infra.yaml`, expect only the owner change (none on GitHub) and the two new rulesets, "Bot branches only" and "No tags", as creates. The "Protect main: python-to-rust" ruleset and the existing Actions policy should show no change.

## (c) Merge, apply, and re-enable

- [ ] CISO reviews the infra pull request (#49; #42 is CISO's review issue). Jason reviews and merges it.
- [ ] Apply the manifest locally from the merged `main`. `.github/infra.yaml` includes the Actions policy:

```bash
git checkout main && git pull
gh infra apply .github/infra.yaml
```

- [ ] Check that the live "Bot branches only" ruleset excludes Dependabot branches:

```bash
gh api repos/sparks-and-grease/python-to-rust/rulesets --jq '.[] | {id, name, target}'
id=$(gh api repos/sparks-and-grease/python-to-rust/rulesets --jq '.[] | select(.name=="Bot branches only") | .id')
gh api "repos/sparks-and-grease/python-to-rust/rulesets/$id" --jq '.conditions.ref_name'
```

  Expect `exclude` to list `refs/heads/bot/**`, `refs/heads/bot/**/*`, `refs/heads/main`, `refs/heads/dependabot/**`, and `refs/heads/dependabot/**/*`. Without the Dependabot exclude, Dependabot security updates (`automated_security_fixes: true`) could not push their `dependabot/**` branches.

- [ ] Only after the follow-up workflow pull request (`infra-read` environment, Infrastructure Plan deleted) has merged, re-enable Infrastructure Apply and Infrastructure Drift, and run drift once. Do not re-enable Infrastructure Plan; that pull request deletes it.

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

The "Bot branches only" ruleset blocks creating, updating, and deleting every branch except `bot/**`, `bot/**/*`, `main`, `dependabot/**`, and `dependabot/**/*`. The `/**/*` patterns allow the nested names used by bots and by Dependabot. `dependabot/**` is excluded because Dependabot opens security-fix branches there and is not an admin. `main` is excluded because it has its own ruleset, "Protect main: python-to-rust", and receives merges; an update restriction on `main` would block normal pull request merges. The "No tags" ruleset blocks creating, updating, and deleting every tag. Jason, as repository admin, is the only bypass on both, in `always` mode. "Protect main" is unchanged: 1 approval, stale reviews dismissed, last-push approval, code-owner review, required checks `pytest` and `Analyze (python)` (strict), squash-only merges.

## Accepted limits

- All bots share one botatorium identity and token. Least privilege and attribution between bots are conventions, enforced only by Jason's review.
- `bot:*` labels and the `Author bot:` and `Filed by:` lines are self-reported and never gate trust.
- With bots pushing branches in this repository, the environment gates are the boundary that must hold every admin-capable secret: `infra` (main only, Jason as required reviewer) for the write token, and `infra-read` (main only) for the plan/drift token, which is admin-write.

## Cutover verification (2027-01-01)

These measured checks verify the bots' default login on the new organization-owned fine-grained token ([#44](https://github.com/sparks-and-grease/python-to-rust/issues/44), [#52](https://github.com/sparks-and-grease/python-to-rust/issues/52)), using [#54](https://github.com/sparks-and-grease/python-to-rust/pull/54) for the pull request checks.

| Test | Result | Evidence |
| --- | --- | --- |
| Reach | Pass | Default login is `botatorium` on a fine-grained token with no classic scopes, expiring 2027-01-31 18:12 UTC. It has push access to this repository and is not an admin. |
| Home-repo isolation | Pass | Reading `botatorium/ciso` fails with HTTP 404, as intended. |
| Issue and labeling | Pass | Filed [#52](https://github.com/sparks-and-grease/python-to-rust/issues/52) from the task template. The [labeler](https://github.com/sparks-and-grease/python-to-rust/actions/runs/53180405638) added `bot:devops-doctor`. |
| Board edit | Pass | Added #52 to the organization project with `gh project item-add` and set its Status to Ready with `gh project item-edit`. |
| Non-bot branch rule | Pass | Pushing `test-not-bot` was rejected with GH013 because creations are restricted. No branch was created. |
| Tag rule | Pass | Pushing `refs/tags/test-tag` was rejected with GH013 because creations are restricted. No tag was created. |
| Nested bot branch push | Pass | Before #53, the "Bot branches only" ruleset rejected `bot/devops-doctor/cutover-check`: `GH013` ... `Cannot create ref due to creations being restricted.` Its exclusion `refs/heads/bot/**` covered only one level below `bot/`. After [#53](https://github.com/sparks-and-grease/python-to-rust/pull/53) added `refs/heads/bot/**/*` and `refs/heads/dependabot/**/*`, and the [apply run](https://github.com/sparks-and-grease/python-to-rust/actions/runs/53181140603) succeeded, GitHub accepted the same branch at 7dc7563. |
| PR opened | Pass | `botatorium` opened [#54](https://github.com/sparks-and-grease/python-to-rust/pull/54) against `main`, linked to close #44 and #52. |
| CI: unit | Pass | On 7dc7563, Ruff passed and the [unit job](https://github.com/sparks-and-grease/python-to-rust/actions/runs/53181589263/job/164686321580) ran 165 tests, all passing. |
| CI: acceptance | Pass | On 7dc7563, the [acceptance job](https://github.com/sparks-and-grease/python-to-rust/actions/runs/53181589263/job/164686322005) ran 9 tests, all passing. |
| CI: pytest gate | Pass | The required [pytest gate](https://github.com/sparks-and-grease/python-to-rust/actions/runs/53181589263/job/164686921787) passed on 7dc7563. |
| CI: CodeQL | Pass | The required [Analyze (python)](https://github.com/sparks-and-grease/python-to-rust/actions/runs/53181589260/job/164686321973) check passed on 7dc7563. |
| PR auto-label | Pass | The [label-bot-items workflow](https://github.com/sparks-and-grease/python-to-rust/actions/runs/53181589333) added `bot:devops-doctor` to #54. |
| PR comment | Pass | Posted a [test comment](https://github.com/sparks-and-grease/python-to-rust/pull/54#issuecomment-8288113378) on #54; the API reports its author as `botatorium`. |
| PR added to board and set to In Review | Pass | Added #54 to the organization project with `gh project item-add` and set its Status to In Review with `gh project item-edit`. Reading the item back returned In Review. |
| Board auto-add | Fail | Neither #52 nor #54 was added automatically. #54 was still absent after its initial CI checks finished. The GraphQL API reports the project's **Auto-add to project** workflow as enabled, last updated 2027-01-01 15:37 UTC. That API does not expose the workflow's repository or filter, so the cause is unknown; check in the project's Workflows tab that it targets `sparks-and-grease/python-to-rust` with filter `is:open`. Until then, bots must add items manually. No project workflows were changed. |
