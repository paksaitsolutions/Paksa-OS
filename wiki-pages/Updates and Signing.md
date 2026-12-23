# Updates and Signing

Paksa OS has an optional signed APT repository for updates to the persistent Paksa desktop package. This is kept separate from Ubuntu and Mozilla software repositories.

The complete maintainer procedure is in [docs/UPDATES.md](https://github.com/paksaitsolutions/Paksa-OS/blob/main/docs/UPDATES.md).

## What updates

The update channel targets `paksa-desktop`. It does not replace Ubuntu base packages or Firefox packages. The installer package is intended only for the live environment and is removed after installation.

When the build includes `config/update-key.asc`, the installed package configures the signed update source. APT verifies the repository metadata against the public key. Package preferences pin the custom repository to the Paksa desktop package.

## One-time setup

1. On a trusted maintainer computer, run:

   ```bash
   scripts/make-update-key.sh
   ```

2. Keep `$HOME/paksa-update-key/private-key.asc` secret and backed up offline. Never commit, upload to an issue, or send it in chat.
3. Commit only `config/update-key.asc`, the public key.
4. In GitHub Settings → Environments, create `updates`.
5. Require approval for the environment and add the maintainer as reviewer.
6. Restrict deployment branches to `main`.
7. Add the private key contents as the `UPDATE_SIGNING_KEY` environment secret.
8. Enable GitHub Pages with GitHub Actions as its source.
9. Build a new ISO after committing the public key so new installations trust it.

## Publish

1. Test the exact changes first.
2. Push the intended changes to `main`.
3. Open [Actions → Publish updates](https://github.com/paksaitsolutions/Paksa-OS/actions/workflows/updates.yml).
4. Run the workflow and check the commit being published.
5. Approve the protected `updates` environment job.
6. Verify the deployment and package index.

The workflow builds the package first, then the signing job imports the protected private key and verifies that it matches the committed public key. The signed repository is uploaded to GitHub Pages.

## Client installation

Installed machines normally discover updates through their configured update process. To request an immediate APT check/install:

```bash
sudo apt update
sudo apt upgrade
```

Review the package list before confirming.

## Rollback

Machines do not automatically downgrade. To revert a bad update, revert the source change on `main` and publish a newer package version. Test the rollback package before deployment.

## Key compromise or loss

If the private signing key is stolen, remove the GitHub secret and disable Pages publication immediately, then notify users. Devices trust the key embedded at install/build time; recovery requires a manually installed package built with a replacement key.

Treat the signing key as production infrastructure. Restrict access, keep offline backups, and retain update workflow approvals.