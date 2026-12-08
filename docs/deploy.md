# Deploy and release

How changes reach `main` and how a version is published.

## Authorship of commits

**Every commit and every push is signed as Roberto. Always, with no exceptions.**

- Author and committer: `Roberto <64033763+rxberto@users.noreply.github.com>` (GitHub's private address for the account `rxberto`, so the personal email is never published).
- Commit messages carry **no trace of AI**: no `Co-Authored-By`, no `Claude-Session`, no "Generated with", no robot emoji. This also covers tags and release titles.
- Pull request descriptions follow the same rule.

Before the first commit in a new clone or session:

```bash
git config user.name "Roberto"
git config user.email "64033763+rxberto@users.noreply.github.com"
```

Check before pushing (it must print nothing):

```bash
git log --format='%an <%ae>%n%cn <%ce>%n%B' origin/main..HEAD | grep -iE 'claude|anthropic|co-authored-by'
```

## From change to `main`

1. Each phase is built on its branch `fase-N-nombre` and ends in a single pull request.
2. CI must be green on Ubuntu and macOS (`make setup && make test-python`), the interface job (`make web-test`), plus the README status check and CodeQL.
3. An independent reviewer (a separate Claude Code agent that did not write the code) checks the branch against the phase's acceptance criteria.
4. Roberto merges the pull request once CI is green and the reviewer finds nothing blocking. Claude Code does not wait for the merge: the next phase starts from the previous phase's branch and its pull request also targets `main`, so after one merge the next one shows only its own phase. Merge them in order. A ruleset on `main` requires a pull request and green CI, with zero approvals (GitHub does not let you approve your own pull request).

## Publishing a version

Only once the phase's pull request is in `main`. Creating the release is the only manual step; `.github/workflows/release.yml` does the rest and cannot start on its own.

1. Take the notes for the version from `CHANGELOG.md`.
2. `gh release create vX.Y.Z --target main --title "vX.Y.Z: <public name>" --notes-file <notes>`
3. The release workflow then checks that the tag matches `pyproject.toml`, builds the interface, the wheel and the source archive, installs the wheel alone and runs it, writes Twinlock's own SBOM (dependencies) and CBOM (its cryptography), signs every file with Sigstore and attaches the files, signatures and provenance to the release, publishes to PyPI and pushes the image to `ghcr.io/rxberto/twinlock`.
4. In `docs/plan/ESTADO.md`, on the next phase's branch, mark the phase "hecha" and run `python3 scripts/repo_status.py`.

To build and check all of it without publishing anything: Actions > Release > Run workflow.

### Before the first PyPI release (once)

PyPI is reached with **Trusted Publishing**: no password or token is stored in GitHub. PyPI trusts this one workflow of this one repository instead.

1. On [pypi.org](https://pypi.org), signed in, go to *Your account > Publishing > Add a new pending publisher* and fill in: PyPI project name `twinlock`, owner `rxberto`, repository `twinlock`, workflow `release.yml`, environment `pypi`. (The name `twinlock` was free on 8 December 2026.)
2. On GitHub, *Settings > Environments > New environment* `pypi`. Under *Deployment protection rules*, tick *Required reviewers* and add yourself: every upload to PyPI then waits for your click.
3. Run `./scripts/configure_github.sh` again, so the release's actions are allowed.
4. After the first release: on GitHub, *Packages > twinlock > Package settings > Change visibility > Public*. A package first pushed to ghcr.io from a personal account is private, and `docker run ghcr.io/rxberto/twinlock` would fail for everyone else.

A version published on PyPI cannot be published again with other content, even if it is deleted, so check the dry run first.

### Checking a release

```bash
pip download twinlock==X.Y.Z --no-deps -d check/ && cd check
gh attestation verify twinlock-X.Y.Z-py3-none-any.whl --repo rxberto/twinlock
gh attestation verify oci://ghcr.io/rxberto/twinlock:X.Y.Z --repo rxberto/twinlock
```

## Repository settings that are done by hand

Claude Code's cloud sessions cannot change repository settings, so Roberto applies them once from his Mac:

```bash
gh auth login        # only if gh is not logged in yet
./scripts/configure_github.sh
```

It sets the description, the topics and Discussions; turns on private vulnerability reporting, Dependabot alerts and fixes, and secret scanning with push protection; limits GitHub Actions to a read-only token and to the actions we use, pinned by SHA; and adds the ruleset on `main` (pull request, green CI and CodeQL required, zero approvals, no force-push, no deletion). It is safe to run again whenever those settings change.

- **Social preview image**: Settings > General > Social preview, upload `docs/assets/social-preview.png`.
