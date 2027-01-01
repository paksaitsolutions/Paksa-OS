# Updates and Signing

Updates install quietly in the background. Every package is signed, and your computer refuses one that isn't.

## Where updates come from

| What | From | Signed by |
|---|---|---|
| The system and most apps | Ubuntu | Ubuntu |
| Firefox | Mozilla | Mozilla |
| The parts made for Paksa OS | This website | The Paksa OS update key |

Our source may only update the package `paksa-desktop`. It can't replace anything from Ubuntu or Mozilla, even if someone took it over.

## Update now

Security updates install by themselves. For everything else, open **Discover → Updates**, or run:

```bash
sudo apt update
sudo apt upgrade
```

Some updates need a restart. The Center tells you, and lets you choose a time.

## If an update causes trouble

Open **Center → Repair**, which can finish an interrupted update. With **Timeshift** you can go back to an earlier state of the system. Set it up before you need it.

## For maintainers

The full runbook is [docs/UPDATES.md](https://github.com/paksaitsolutions/Paksa-OS/blob/main/docs/UPDATES.md). In short:

### Set up once

1. Run `scripts/make-update-key.sh` on a trusted maintainer machine.
2. Keep `$HOME/paksa-update-key/private-key.asc` offline and secret.
3. Commit only `config/update-key.asc`.
4. Create the GitHub `updates` environment and require reviewer approval.
5. Add the private key as the `UPDATE_SIGNING_KEY` environment secret.
6. Set GitHub Pages source to **GitHub Actions**.
7. Build a new ISO so new installations trust the public key.

Never commit, paste into issues or upload the private key to a public location.

### Publish an update

1. Test the source change and build the package.
2. Push the intended commit to `main`.
3. Open [Actions → Publish updates](https://github.com/paksaitsolutions/Paksa-OS/actions/workflows/updates.yml).
4. Run the workflow and verify the commit.
5. Approve the protected environment job.
6. Verify the Pages deployment and package index.

The package is built in one job, and signed in another one that waits for approval. That job also checks that the private key belongs to the public key in the repository.

### Go back

Clients do not automatically downgrade. Revert the source change and publish a newer package version containing the correction. Test this package before release.

### If the key is stolen or lost

If the private key is compromised, remove the GitHub secret and stop publication immediately. Notify users. Existing devices trust the key they were built with, so recovery requires a manually installed package that establishes trust in a replacement key.

Treat signing keys as production infrastructure: restrict access, keep offline backups, and retain environment approval.
