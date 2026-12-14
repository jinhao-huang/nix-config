# AI agent skills

Shared always-loaded instructions live in [global-guidelines.md](global-guidelines.md).
Antigravity-only instructions live in
[antigravity-guidelines.md](antigravity-guidelines.md) and are appended only to
`programs.antigravity-cli.context.GEMINI`. Codex-only instructions live in
[codex-guidelines.md](codex-guidelines.md) and are appended only to
`programs.codex.context`. HERO Anti-OverDefense rules are
distilled into Scope Limits and Task Completion & Output Hygiene in
[global-guidelines.md](global-guidelines.md), with GPT/Codex calibration
examples in [codex-guidelines.md](codex-guidelines.md) and academic result
presentation in [academic-writing-zh](skills/academic-writing-zh/SKILL.md).
Keep upstream revisions, licenses, and local adaptations in
[global-guidelines.sources.json](global-guidelines.sources.json).

Keep each bundled skill in `skills/<name>/` with matching directory and
`SKILL.md` frontmatter names, and register it in `skill-sources/<owner>-<repo>.json`
(or `local.json` for locally maintained skills) following
`checks/skill-sources.schema.json`. Keep shared upstream licenses beside their
source record.

Nix assembles `~/.agents/skills` from out-of-store links to these bundles: edits
to existing files are live, while adding or removing skills requires a rebuild
and switch. Select application-owned skill directories with
`modules.ai-agents.externalSkills` in the owning home profile (for example
Surge's bundled skill on macOS).

Run static validation (substituting the native system on Linux):

```sh
nix build --no-link .#checks.aarch64-darwin.ai-agent-skills
```
