---
name: git-commit
description: Create Git commits, splitting the requested changes into minimal complete logical units. Use when the user asks to commit changes, create a Git commit, or mentions "/commit".
license: MIT
metadata:
  upstream-url: https://github.com/github/awesome-copilot/blob/main/skills/git-commit/SKILL.md
allowed-tools: Bash
---

# Git Commit with Conventional Commits

Create commits for the user's requested scope. Split it into the smallest
complete logical units by default, and commit each unit in dependency order.
Follow explicit instructions about the scope or number of commits and the
repository's commit conventions.

## Workflow

1. Inspect `git status --short`, both `git diff --cached` and `git diff`, and
   relevant untracked files. Determine the requested scope from the user's
   instructions and task context. Do not assume that an existing index contains
   all and only the requested changes. Preserve changes outside that scope,
   including their staged or unstaged state.

2. Partition every change in scope into minimal complete units before staging.
   Split changes with different purposes when each can be understood, reviewed,
   and reverted separately. Keep an implementation with the tests, config,
   generated artifacts, and documentation required for that change. A commit
   may depend on earlier commits, but must not require later commits to leave
   the project in a working state. A single complete change needs one commit.

3. Stage and commit each unit in order. Stage whole files when they belong to
   one unit; for mixed files, stage only the relevant changes, using a
   non-interactive patch such as `git apply --cached` when appropriate. Inspect
   `git diff --cached` before each commit to ensure the index contains exactly
   that unit. Preserve the contents and staged state of out-of-scope changes;
   if the index must be rearranged, restore their staged state before finishing,
   including when a commit fails. If this cannot be done safely, stop and
   explain the blocker. Do not commit secrets such as credentials or private
   keys.

4. Validate each unit with checks appropriate to the change and repository.
   When a check must establish that an intermediate commit works independently,
   run it against that commit's state rather than a working tree containing
   later changes. Verify the committed diff and continue until all units in
   scope are committed. Report each commit and any requested changes left
   uncommitted.

If a merge, rebase, cherry-pick, revert, or unresolved conflict is in progress,
preserve the index and operation state; do not apply the normal splitting
workflow. Follow the user's instructions for that operation, or stop and
explain what needs attention.

## Commit messages

Use the repository's conventions. Where it uses Conventional Commits, write:

```text
<type>[optional scope]: <description>

[optional body]

[optional footer(s)]
```

Choose the type and scope from the staged diff. Common types are `feat`, `fix`,
`docs`, `style`, `refactor`, `perf`, `test`, `build`, `ci`, `chore`, and
`revert`. Write a concise imperative description under 72 characters. Explain
what and why in the body when useful. Indicate a breaking change with `!` or a
`BREAKING CHANGE:` footer.

## Git safety

- Do not change Git configuration or push unless the user requests it.
- Do not use destructive commands such as `git reset --hard` or force push
  without an explicit request; never force push to main/master.
- Do not skip hooks unless the user asks. If a hook fails, fix the problem and
  retry the commit; do not amend the previous commit.
