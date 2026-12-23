# Download and Verify

## Build an ISO with GitHub Actions

The repository defines a manually triggered **Build ISO** workflow.

1. Open [Actions → Build ISO](https://github.com/paksaitsolutions/Paksa-OS/actions/workflows/build.yml).
2. Select **Run workflow** on the branch and commit you intend to test.
3. Wait for the workflow to finish successfully.
4. Open the workflow run and download the artifact named `iso`.
5. Extract the artifact to access the ISO and SHA-256 checksum.

The workflow runs on an Ubuntu 24.04 GitHub-hosted runner, executes `sudo ./build.sh`, uploads `output/`, and creates a GitHub build-provenance attestation for the ISO. An artifact exists only after a successful run.

## Verify provenance

Install the [GitHub CLI](https://cli.github.com/) and verify the exact ISO filename:

```bash
gh attestation verify paksa-1.0-amd64.iso --repo paksaitsolutions/Paksa-OS
```

Use the actual filename produced by the workflow if it differs. Provenance verification checks that the artifact was built in the expected repository workflow context.

## Verify file integrity

From the directory containing the ISO and checksum file:

```bash
sha256sum -c paksa-1.0-amd64.iso.sha256
```

A successful checksum confirms that the ISO matches the checksum file. A checksum alone does not establish who produced the file; provenance provides a separate origin check.

## Safe handling

- Check the workflow's branch and commit SHA before using the artifact.
- Do not use an ISO from an unknown mirror or file-sharing link.
- Do not install an unverified image on a computer containing important data.
- Re-verify after copying the ISO to removable media if you suspect corruption.

## Release status

A defined workflow is not the same as a published release. Check the repository's Actions and Releases pages for an actual successful build and release record.