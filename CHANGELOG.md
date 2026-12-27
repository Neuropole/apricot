# Changelog

## v1.1.1 - 2026-12-27

### Fixed

- Prevent the agent workflow from rerunning on its own generated-test commits.
- Keep generated-test commit messages free of workflow-skip markers.
- Preserve pull-request review and validation formatting when code contains
  Markdown fence characters or lines that resemble blockquotes and rules.
- Run the agent when a pull request is reopened.

### Changed

- Cancel an in-progress agent workflow when a newer run starts for the same
  pull request.
- Add coverage for the workflow loop guard, commit message, and comment
  formatting.

**Full changelog:** https://github.com/Neuropole/apricot/compare/v1.1.0...v1.1.1
