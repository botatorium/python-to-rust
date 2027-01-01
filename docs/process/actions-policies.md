# Actions policy for bot labeling

The admin manifest [`.github/infra-admin/actions-policies.yaml`](../../.github/infra-admin/actions-policies.yaml) defines the policy "Allow bot labeling workflow" with `enforcement: active`. Its `workflow_path.include` list contains only [`.github/workflows/label-bot-items.yaml`](../../.github/workflows/label-bot-items.yaml). Under `rules.restrict_action_events`, `allowed_events` lists `pull_request_target` and `issues`. The manifest declares no actor filter (`restrict_actions_actors`).

Since 2026-12-02, GitHub blocks `pull_request_target` by default in affected public repositories unless an Actions policy allows it. See the [GitHub changelog](https://blog.github.com/changelog/2026-12-02-github-actions-will-block-pull-request-target-by-default-in-affected-public-repo/). The labeling workflow uses this trigger to label pull requests from forks, and `issues` to label issues.

## Why the policy is in a separate admin manifest

Even reading a repository Actions policy needs **Administration: write**. CI's read-only plan and drift token, `GH_INFRA_READ_TOKEN`, would get an HTTP 403.

The CI workflows [`infra-plan.yaml`](../../.github/workflows/infra-plan.yaml), [`infra-apply.yaml`](../../.github/workflows/infra-apply.yaml), and [`infra-drift.yaml`](../../.github/workflows/infra-drift.yaml) act only on [`.github/infra.yaml`](../../.github/infra.yaml). That file does not declare `actions_policies`, so gh-infra leaves the policies unmanaged and drift stays green.

Changes to the admin manifest go through a pull request and CISO review. After Jason merges, he applies the manifest from an up-to-date `main` with his own admin login:

```bash
gh infra plan .github/infra-admin/actions-policies.yaml
gh infra apply .github/infra-admin/actions-policies.yaml
```

## Known gap and manual drift check

CI drift detection does **not** see changes to this policy. A green Infrastructure Drift run says nothing about it.

Jason checks it manually with his admin login:

```bash
gh infra plan .github/infra-admin/actions-policies.yaml
```

Expect no changes. Run this check if bot pull requests or issues stop getting `bot:*` labels.

gh-infra compares only the rules the manifest declares. If someone adds an actor filter directly on GitHub, the manual plan will not show it, because the manifest declares no actor filter. In that case, also inspect the policy itself on GitHub.

## Rollback

Choose the smallest option that solves the problem. Send any rollback pull request that changes the labeling workflow or the admin manifest to CISO before Jason merges.

1. **Disable the policy.** In the admin manifest, change `enforcement: active` to `enforcement: disabled`. Open a pull request, and after it merges, run the plan and apply commands above locally. GitHub's default block on `pull_request_target` returns.
2. **Remove the matching workflow.** Revert [PR #20](https://github.com/fordjm/python-to-rust/pull/20), which introduced `label-bot-items.yaml`, or delete the workflow through a pull request. After merge, the policy matches no workflow. PR #20 renamed the earlier `label-bot-prs.yaml`, so reverting #20 restores that earlier workflow under its old name. That restored workflow is also subject to GitHub's default block on `pull_request_target`.
3. **Delete the policy.** **Warning: this deletes every repository Actions policy, not just this one.** Open a pull request that replaces the admin manifest with the following. After merge, run the plan command and review the deletions before applying.

```yaml
apiVersion: gh-infra/v1
kind: Repository
metadata:
  owner: sparks-and-grease
  name: python-to-rust
reconcile:
  actions_policies: authoritative
spec:
  actions_policies: []
```

Reverting [PR #21](https://github.com/fordjm/python-to-rust/pull/21), which committed the admin manifest, does **not** by itself remove the applied policy. The policy was applied outside CI. Use one of the options above to roll it back.

## Trust rules

- `bot:*` labels must never gate merges, approvals, or anything else that carries trust. The labels come from a self-declared field in the pull request or issue body.
- Any change to `.github/workflows/label-bot-items.yaml` or `.github/infra-admin/actions-policies.yaml` goes to CISO review before Jason merges.

## Verified live

On 2026-12-31, successful runs of the labeling workflow labeled [issue #23](https://github.com/fordjm/python-to-rust/issues/23) `bot:archimedes` and [pull request #22](https://github.com/fordjm/python-to-rust/pull/22) `bot:pywrighter`.

## References

- [gh-infra Actions policies](https://github.com/babarot/gh-infra/blob/v0.27.1/docs/src/content/docs/resources/repository/actions.md)
