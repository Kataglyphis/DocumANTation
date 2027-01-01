# CI and releases

What each workflow runs, and how a theme release is made. Nothing in CI compiles LaTeX, so
build the documents locally before a release
([Build pipeline § Strict warning checks](build-pipeline.md#strict-warning-checks)).

## Workflows

Every pull request into `main` or `develop`, and every push to them, runs the checks below. `linux-x64.yml` and
`docs.yml` skip the push to `main`: it takes a commit that `develop` has already checked. A
feature branch is graded by its pull request. A newer run cancels an older one on any ref but
`develop`. The repository has no nightly lane: `linux-x64.yml` is its only build, and it is short.

| Workflow | Runs |
| --- | --- |
| `linux-x64.yml` | `scripts/ci-checks.sh` in the family image, on its Python X.Y and X.Yt: brand drift, Ruff, ty, ShellCheck and the tests. X.Yt leaves out the speaker's cut-out, as OpenCV has no wheel for it |
| `docs.yml` | This site with `sphinx-build -W` on pushes to `develop`, which GitHub Pages then shows |
| `release.yml` | By hand on `develop`: a release candidate. Every push to `main`: the theme's wheel and sdist, published as `v<version>` |
| `lint-gates.yml` | The hub's lint gates, with the flags in `quality-report.toml`. [The same job](https://github.com/Kataglyphis/ANTfrastructure/blob/develop/docs/one-lint-job.md) runs Ruff and ty, the lockfile audit, the Renovate check and the pin suite over `awesome-beamer` and `smile` |
| `python-refactor.yml` | The hub's refactor preview |
| `code-quality-report.yml` | The hub's code quality measurements |
| `security-audit.yml` | The hub's lockfile audit with every finding, weekly |
| `codeql.yml` | The hub's CodeQL scan, weekly and on every push to `main` |

No workflow builds the `Dockerfile` or a document. The `texlive-full` image is about 8.5 GB, and
building it on every push cost more than it caught.

## Releasing the theme

Every push to `main` is a release. It publishes `v<version>` with the wheel and the sdist that a candidate run of the
same commit built on `develop`
([how](https://github.com/Kataglyphis/ANTfrastructure/blob/develop/docs/release-build-once.md)). Without a candidate,
`release.yml` runs the Linux lane and `scripts/build-theme-dist.sh` in the family image first.

1. Raise `sphinx-kataglyphis-theme/VERSION.txt`.
2. Join the entries of `changelog.d/` into a `## <version>` section of `CHANGELOG.md`
   ([how](https://github.com/Kataglyphis/ANTfrastructure/blob/develop/docs/changelog-entries.md#join-them)).
3. Build the candidate: `gh workflow run release.yml --ref develop -f candidate=true`.
4. The owner moves `main` to that commit.

Prove a change to the release with a dry run: `gh workflow run release.yml --ref develop -f dry-run=true`.
