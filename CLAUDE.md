# CLAUDE.md

Read `CONTRIBUTING.md` before changing anything. It is this repo's
development process: change flow (`bash scripts/ci` before every push), CI
jobs, commit/semver rules (release-please), and the platform support policy
(which Home Assistant versions we support, and that raising the minimum is
a major release).

Pushes, PRs and releases are public and need the user's approval.

Lessons learned (release PR checks, HA deprecations, Marketplace listing,
hassfest/HACS gotchas) live in the `ha-integration-dev` skill,
`.claude/skills/ha-integration-dev/SKILL.md`. It is identical in
homeassistant-nefit-easy, homeassistant-justnimbus and
homeassistant-color-orchestrator: when you learn something, update it in all
three.
