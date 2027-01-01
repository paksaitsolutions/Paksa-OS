# Download

One file for home and business. It is free, without an account, and it can be tried without installing.

<!-- download -->

## Check the file

The fingerprint shows that the download is complete and that nobody changed it. Download the small `.sha256` file to the same folder, and then compare:

**Windows** (PowerShell, in the download folder):

```powershell
(Get-FileHash paksa-1.0-amd64.iso).Hash.ToLower()
Get-Content paksa-1.0-amd64.iso.sha256
```

**Linux:**

```bash
sha256sum -c paksa-1.0-amd64.iso.sha256
```

**Mac:**

```bash
shasum -a 256 -c paksa-1.0-amd64.iso.sha256
```

The two values must be the same, or the answer must be `OK`. If not, download the file again.

### Check who built it

Every ISO is built in public by GitHub from the source code, and gets a signed record of that. With the [GitHub CLI](https://cli.github.com/):

```bash
gh attestation verify paksa-1.0-amd64.iso --repo paksaitsolutions/Paksa-OS
```

This proves that the file comes from our repository, which a fingerprint alone can't do.

## Write it to a USB stick

Use a stick of 4 GB or more. **Everything on it is erased.**

1. Start [balenaEtcher](https://etcher.balena.io) (Windows, Mac, Linux) or [Rufus](https://rufus.ie) (Windows).
2. Choose the `.iso` file, and then the stick. Look twice that it is the right one.
3. Write it, and eject the stick.

Continue with [Install and First Boot](Install-and-First-Boot).

## What downloads after installation

The ISO has everything to start, protect and install the system, with Firefox and LibreOffice. To stay under 2 GB, it leaves out mail, the password manager, media players, more video formats, more printers, more languages, and the engines of the private AI and the private voice.

These apps come from Ubuntu's signed archive, quietly in the background after the first start, but not over a metered connection. To start it yourself, choose **Download now** in Paksa OS Center. Without internet, the installation finishes with the apps on the ISO.

## Older versions

They are on the [releases page](https://github.com/paksaitsolutions/Paksa-OS/releases). If a release only shows “Source code”, it has no ISO: choose another one. Don't use an ISO from a file-sharing site or an unknown mirror.
