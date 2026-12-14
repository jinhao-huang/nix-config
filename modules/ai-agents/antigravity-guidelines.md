## Antigravity `run_command` Output Bounds

Antigravity's `LogProgress` rewrites the full `task-*.log` every second on output changes (`O_TRUNC`), causing quadratic SSD write amplification on large or continuous `run_command` streams.

- Bound recursive searches by line width and byte size: use `rg --max-columns 300 --max-columns-preview --max-filesize 2M` (or pipe through `head -c 65536`; `head -n` leaves minified single-line files unbounded).
- Redirect stdout/stderr of long-running commands, daemons, builds, sweeps, and verbose test runs to a log file (`> <log-file> 2>&1`) and inspect bounded slices (`tail -n 50`), keeping the `run_command` stream small.
- Stop background tasks as soon as their output is no longer needed instead of leaving noisy watchers or searches running unattended.
