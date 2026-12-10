# Repository guidelines

This flake manages personal macOS workstations with nix-darwin and Home Manager,
and Linux user environments with standalone Home Manager.

## Read by task

- Before changing flake composition, host inventory, profiles, or modules, read
  [development guidance](docs/development.md) for ownership, host fields, and module conventions.
- Before validating a change, follow the
  [validation rules](docs/development.md#validation). Evaluation alone does not
  build a Darwin system closure.
- For setup, activation, and input updates, start at [README.md](README.md).
  Option types, defaults, and descriptions live directly in the owning Nix module declarations.
- When adding, changing, or removing repeatable manual setup or module
  maintenance steps, read and update the owning runbook
  ([macOS](docs/darwin.md), [Linux](docs/linux.md), or the module's `README.md`).

## Implementation rules

Compose shared choices in `profiles`, host data and SSH inventory in `hosts`,
reusable features in `modules`, and package-source selection in `flake.nix`.
Use native `programs.*.package` or module `package` options rather than passing
packages through `specialArgs`/`extraSpecialArgs`. Reserve `specialArgs` and
`extraSpecialArgs` for inputs, `host`/`sshHosts` inventory, and import resolution.

Keep local overrides scoped to `pi` and `hermes` via `hosts/inventory.local.nix`
(`host-local` input). Keep Pi's schema and settings generation in `modules/pi`;
Hermes wraps the official `services.hermes-agent` module in `modules/hermes`
(including its cached package wrapper and shared constants).

Format touched Nix files with `nixfmt`, using two-space indentation and qualified
`lib.*` calls. Prefer attribute sets to ad hoc string concatenation, and comment
only non-obvious decisions. Use lowercase kebab-case directories. Declare
`_class = "homeManager"` or `"darwin"` in every module entry point. Avoid
one-line pass-through modules for tools that only configure a single native
option in one profile; inline those in the owning profile.

Check native Home Manager or nix-darwin options before generating raw files or
activation scripts, and comment why an exception is needed. Make activation
scripts idempotent, preserve usable state on failure, quote arguments with
`lib.escapeShellArg`, use Nix store paths for tools, and respect `DRY_RUN_CMD`.

## Documentation and delivery

Keep documentation in English, concise, and single-source: option details belong
in Nix option declarations, platform runbooks in `docs/darwin.md` and
`docs/linux.md`, architecture and validation in `docs/development.md`, and
feature-specific maintenance beside its module. Link rather than duplicate.
Keep `README.md` short for setup and routine commands. Treat bundled skills and
agent prompts as deployed project inputs, not general project docs. A change is
complete only after every repeatable non-declarative step needed on a new or
rebuilt machine (prerequisites, logins, secrets, GUI settings, or verification)
is recorded in its owning runbook—and removed when the feature is deleted—rather
than left only in the final reply.

Use Conventional Commits, scoped to the affected module or package when useful.
PR descriptions explain configuration impact, validation, and lockfile updates.
