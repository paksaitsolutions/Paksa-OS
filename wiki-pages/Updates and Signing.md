# Updates and Signing

Paksa OS has an optional signed APT repository for the persistent `paksa-desktop` package. It is deliberately scoped so the Paksa repository cannot replace arbitrary Ubuntu or Mozilla packages.

The maintainer runbook is [docs/UPDATES.md](https://github.com/paksaitsolutions/Paksa-OS/blob/main/docs/UPDATES.md).

## What the update channel publishes

- The channel publishes `paksa-desktop`.
- `paksa-installer` is for the live session and removes itself after installation.
- Ubuntu packages continue to use Ubuntu repositories.
- Firefox continues to use Mozilla's configured signed source.
- APT preferences pin the Paksa source to the Paksa desktop package.

The client update source is included only when `config/update-key.asc` exists at package-build time.

## Signing model

The maintainer holds the private GPG key. The repository contains only the public key. The installed package uses the public key to verify signed APT Release metadata.

The publishing workflow builds the package in one job and signs/publishes it in a separate protected `updates` environment. The workflow checks that the private key matches the committed public key and requires environment approval when configured.

## One-time setup

Follow the complete [update runbook](https://github.com/paksaitsolutions/Paksa-OS/blob/main/docs/UPDATES.md). In summary:

1. Run `scripts/make-update-key.sh` on a trusted maintainer machine.
2. Keep `$HOME/paksa-update-key/private-key.asc` offline and secret.
3. Commit only `config/update-key.asc`.
4. Create the GitHub `updates` environment and require reviewer approval.
5. Add the private key as the `UPDATE_SIGNING_KEY` environment secret.
6. Set GitHub Pages source to **GitHub Actions**.
7. Build a new ISO so new installations trust the public key.

Never commit, paste into issues or upload the private key to a public location.

## Publish an update

1. Test the source change and build the package.
2. Push the intended commit to `main`.
3. Open [Actions → Publish updates](https://github.com/paksaitsolutions/Paksa-OS/actions/workflows/updates.yml).
4. Run the workflow and verify the commit.
5. Approve the protected environment job.
6. Verify the Pages deployment and package index.

Installed computers discover updates through APT. To check and install manually:

```bash
sudo apt update
sudo apt upgrade
```

Review the packages before confirming.

## Rollback

Clients do not automatically downgrade. Revert the source change and publish a newer package version containing the correction. Test this package before release.

## Key compromise or loss

If the private key is compromised, remove the GitHub secret and stop publication immediately. Notify users. Existing devices trust the key they were built with, so recovery requires a manually installed package that establishes trust in a replacement key.

Treat signing keys as production infrastructure: restrict access, keep offline backups, and retain environment approval.