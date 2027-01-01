# Project board setup

Jason creates a GitHub Projects (v2) board under the **sparks-and-grease** organization and links it to `sparks-and-grease/python-to-rust`. To reuse this checklist for another repository, create a board the same way and point it at that repository.

gh-infra does not manage Projects, so this checklist is the source of truth for the board.

## Setup

- [ ] Create a board view and set the **Status** field, in order, to: **Backlog**, **Ready**, **In progress**, **In review**, **Done**.
- [ ] Leave **Sync with issue status** off, so the built-in workflows below control **Status**.
- [ ] Open the project's menu and go to **Workflows**. Enable each workflow below with **Save and turn on workflow**.

| Built-in workflow | Setting |
| --- | --- |
| **Auto-add to project** | Repository: `sparks-and-grease/python-to-rust`. Filter: `is:open`, which adds both issues and pull requests. |
| **Item added to project** | Set **Status** to **Backlog**. |
| **Pull request linked to issue** (if available) | Set **Status** to **In review**. Link each pull request to its issue with `Closes #N`. |
| **Item closed** | Set **Status** to **Done**. |
| The default workflow for merged pull requests | Set **Status** to **Done**. GitHub enables this, and the workflow for closed items, by default. |

- [ ] Manually add any existing open issues and pull requests. **Auto-add to project** does not add items that already exist.
- [ ] In the project's settings, under **Manage access**, add **botatorium** as a project collaborator with **Write**. Give access to this project only. Do not add botatorium as a repository collaborator. Command-line use also needs credentials with GitHub Projects permission, which is granted separately.
- [ ] With the next issue and its linked pull request, confirm that the statuses change as expected.

## Who moves what

| Move | Who |
| --- | --- |
| **Backlog** → **Ready** | Archimedes |
| **Ready** → **In progress** | PyWrighter |
| → **In review** and → **Done** | Built-in project workflows |

If a workflow is unavailable or does not move an item, move it by hand to the matching status. A pull request with no linked issue does not trigger **Pull request linked to issue**.

Jason remains the required final reviewer and merges pull requests. Moving an item on the board does not approve or merge anything.

## Permissions

The repository is in the **sparks-and-grease** organization, whose repositories have a [triage role](https://docs.github.com/en/organizations/managing-user-access-to-your-organizations-repositories/managing-repository-roles/repository-roles-for-an-organization). Project collaboration is separate from repository access: **Write** on the project lets botatorium view and edit the board only.

## References

- [Using the built-in automations](https://docs.github.com/en/issues/planning-and-tracking-with-projects/automating-your-project/using-the-built-in-automations)
- [Adding items automatically](https://docs.github.com/en/issues/planning-and-tracking-with-projects/automating-your-project/adding-items-automatically)
- [About issue statuses](https://docs.github.com/en/issues/tracking-your-work-with-issues/learning-about-issues/about-issue-statuses) (names the status workflows)
- [Managing access to your projects](https://docs.github.com/en/issues/planning-and-tracking-with-projects/managing-your-project/managing-access-to-your-projects)

## Related process docs

- [Actions policy for bot labeling](actions-policies.md)
- [Organization migration](org-migration.md)
