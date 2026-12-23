# Download and Verify

## Build artifact from GitHub Actions

The repository defines a manual GitHub Actions workflow:

1. Open the repository's **Actions** tab.
2. Select **Build ISO**.
3. Choose **Run workflow** on the intended branch/commit.
4. Wait for the workflow to finish successfully.
5. Open that run and download the artifact named `iso`.
6. Extract the artifact and locate the ISO and its SHA-256 checksum.

Workflow: [Build ISO](https://github.com/paksaitsolutions/Paksa-OS/actions/workflows/build.yml)

The workflow runs on an Ubuntu 24.04 GitHub-hosted runner, invokes `sudo ./build.sh`, uploads the `output/` directory as an artifact, and generates a GitHub build-provenance attestation for the ISO.

## Verify provenance

Install the [GitHub CLI](https://cli.github.com/) and run from the directory containing the ISO:

```bash
gh attestation verify paksa-1.0-amd64.iso --repo paksaitsolutions/Paksa-OS
```

Use the exact ISO filename produced by the workflow if it differs. Attestation verification checks that the artifact was built in the repository's GitHub Actions context.

## Verify the checksum

```bash
sha256sum -c paksa-1.0-amd64.iso.sha256
```

The filename must match the generated checksum file and ISO. A successful checksum confirms file integrity against that checksum; by itself it does not prove who produced the ISO. Provenance attestation provides a separate source check.

## Important

An artifact is only available after a successful workflow run. Check the run's commit SHA and branch before using the ISO. Treat third-party mirrors and files without a matching checksum/attestation as unverified.