# Download and Verify

## Download the ISO

1. Open the [latest release](https://github.com/paksaitsolutions/Paksa-OS/releases/latest).
2. Download the file that ends in `.iso` and check it as the release describes.

If a release only shows "Source code", it was made by hand without an ISO. Choose another one.

### What the installer downloads

The ISO has everything to start, protect and install the system, with Firefox and LibreOffice. It leaves out other apps so that it stays under 2 GB, the most that GitHub allows: mail, media players, more video formats, more printers, and more languages for spell checking, scans and typing. The list is [config/download.list](https://github.com/paksaitsolutions/Paksa-OS/blob/main/config/download.list).

- **With internet:** the installer downloads them from Ubuntu's signed archive, so installing takes longer.
- **Without internet, or on a slow connection:** the system installs without them. They come by themselves when the installed computer is online, but not over a connection with a data limit. To start it yourself, choose **Download now** in Paksa OS Center.

## Build an ISO with GitHub Actions

The repository defines a manually triggered **Build ISO** workflow.

1. Open [Actions → Build ISO](https://github.com/paksaitsolutions/Paksa-OS/actions/workflows/build.yml).
2. Select **Run workflow** on the branch and commit you intend to test.
3. Wait for the workflow to finish successfully.
4. A build on `main` appears on the Releases page by itself. Untick the release option for a private test build.
5. The whole ISO is also stored with the run as the artifact `iso` for 90 days. Downloading it needs a GitHub account.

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

- Check the branch and commit before using a build artifact.
- Do not use an ISO from an unknown mirror or file-sharing link.
- Do not install an unverified image on a computer containing important data.
- Re-verify after copying the ISO to removable media if you suspect corruption.

## Release status

A defined workflow is not the same as a published release. Check the repository's Actions and Releases pages for an actual successful build and release record.