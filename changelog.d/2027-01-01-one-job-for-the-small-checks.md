# Changed (2027-01-01, one job for the small checks)

- Python, the lockfile audit, the Renovate entry point and the submodule pins run in the lint job. Each had
  a runner of its own for a check of seconds. `security-audit.yml` keeps its weekly report.
- Each change writes its changelog entry as a file in `changelog.d/`, so pull requests no longer conflict in this file.
