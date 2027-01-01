# Actions policy for bot labeling

`spec.actions_policies` in [`.github/infra.yaml`](../../.github/infra.yaml) defines the policy "Allow bot labeling workflow" with `enforcement: active`. Its `workflow_path.include` list contains only [`.github/workflows/label-bot-items.yaml`](../../.github/workflows/label-bot-items.yaml). Under `rules.restrict_action_events`, `allowed_events` lists `pull_request_target` and `issues`. The manifest declares no actor filter (`restrict_actions_actors`).

Since 2026-12-02, GitHub blocks `pull_request_target` by default in affected public repositories unless an Actions policy allows it. See the [GitHub changelog](https://blog.github.com/changelog/2026-12-02-github-actions-will-block-pull-request-target-by-default-in-affected-public-repo/). The labeling workflow uses this trigger to label pull requests from forks, and `issues` to label issues.

## How the policy is applied and checked

The policy was originally kept in a separate manifest because the old read-only CI token could not read Actions policies. Even reading one needs **Administration: write**. Both current tokens have that permission, because gh-infra needs it to plan rulesets that set `bypass_actors`: `GH_INFRA_READ_TOKEN` in the main-only `infra-read` environment, and `GH_INFRA_TOKEN` in the `infra` environment, which requires Jason's approval.

Changes go through a pull request and CISO review. As for any change to `.github/infra.yaml`, Jason runs `gh infra plan .github/infra.yaml` locally before merging. After merge, [`infra-apply.yaml`](../../.github/workflows/infra-apply.yaml) applies the file once Jason approves the `infra` environment.

[`infra-drift.yaml`](../../.github/workflows/infra-drift.yaml) checks this policy daily along with the rest of `.github/infra.yaml`, and opens or updates an incident if it differs. No separate manual plan is needed. If bot pull requests or issues stop getting `bot:*` labels, check the latest Infrastructure Drift run or run it from `main`.

gh-infra compares only the rules the manifest declares. If someone adds an actor filter directly on GitHub, neither drift nor a plan will show it, because the manifest declares no actor filter. In that case, also inspect the policy itself on GitHub.

## Rollback

Choose the smallest option that solves the problem. Send any rollback pull request that changes the labeling workflow or the policy to CISO before Jason merges.

1. **Disable the policy.** In `.github/infra.yaml`, under `spec.actions_policies`, change `enforcement: active` to `enforcement: disabled`. Open a pull request and merge it. Approving the gated Infrastructure Apply run disables the policy, and GitHub's default block on `pull_request_target` returns.
2. **Remove the matching workflow.** Revert [PR #20](https://github.com/fordjm/python-to-rust/pull/20), which introduced `label-bot-items.yaml`, or delete the workflow through a pull request. After merge, the policy matches no workflow. PR #20 renamed the earlier `label-bot-prs.yaml`, so reverting #20 restores that earlier workflow under its old name. That restored workflow is also subject to GitHub's default block on `pull_request_target`.
3. **Delete the policy.** **Warning: this deletes every repository Actions policy, not just this one.** Open a pull request that sets the following fields in the existing `.github/infra.yaml` and leaves the rest of that file unchanged. Before merging, run `gh infra plan .github/infra.yaml` and review every deletion. After merge, approve the gated Infrastructure Apply run only if it deletes what you expect. Then open another pull request to remove `reconcile.actions_policies: authoritative`, so future applies do not stay authoritative.

```yaml
reconcile:
  actions_policies: authoritative
spec:
  actions_policies: []
```

Removing the `actions_policies` entry, or reverting the pull request that moved it into `.github/infra.yaml`, does **not** remove the applied policy. gh-infra deletes policies only with an authoritative reconcile. Reverting [PR #21](https://github.com/fordjm/python-to-rust/pull/21), which first committed the policy, does not remove it either. Use one of the options above to roll it back.

## Trust rules

- `bot:*` labels must never gate merges, approvals, or anything else that carries trust. The labels come from a self-declared field in the pull request or issue body.
- Any change to `.github/workflows/label-bot-items.yaml` or `spec.actions_policies` in `.github/infra.yaml` goes to CISO review before Jason merges.

## Verified live

On 2026-12-31, successful runs of the labeling workflow labeled [issue #23](https://github.com/fordjm/python-to-rust/issues/23) `bot:archimedes` and [pull request #22](https://github.com/fordjm/python-to-rust/pull/22) `bot:pywrighter`.

## References

- [gh-infra Actions policies](https://github.com/babarot/gh-infra/blob/v0.27.1/docs/src/content/docs/resources/repository/actions.md)
