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

Only once the phase's pull request is in `main`:

1. Take the notes for the version from `CHANGELOG.md`.
2. `gh release create vX.Y.0 --target main --title "vX.Y.0: <public name>" --notes-file <notes>`
3. In `docs/plan/ESTADO.md`, on the next phase's branch, mark the phase "hecha" and run `python3 scripts/repo_status.py`.

## Repository settings that are done by hand

Claude Code's cloud sessions cannot change repository settings, so Roberto applies them once from his Mac:

```bash
gh auth login        # only if gh is not logged in yet
./scripts/configure_github.sh
```

It sets the description, the topics and Discussions; turns on private vulnerability reporting, Dependabot alerts and fixes, and secret scanning with push protection; limits GitHub Actions to a read-only token and to the actions we use, pinned by SHA; and adds the ruleset on `main` (pull request, green CI and CodeQL required, zero approvals, no force-push, no deletion). It is safe to run again whenever those settings change.

- **Social preview image**: Settings > General > Social preview, upload `docs/assets/social-preview.png`.
