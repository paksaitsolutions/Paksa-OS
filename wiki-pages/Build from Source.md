# Build from Source

Build the whole system yourself from readable scripts and package lists. You need an Ubuntu computer, administrator rights and the internet.

## Host requirements

- Ubuntu 24.04 or newer (the CI workflow currently uses Ubuntu 24.04).
- 64-bit host.
- At least 30 GB free disk space as project guidance.
- Working network access to Ubuntu package mirrors and Mozilla's package source.
- Permission to install packages, mount filesystems and use chroot.

The build script installs/checks dependencies such as debootstrap, squashfs-tools, xorriso, mtools, dosfstools, GRUB, shim, librsvg, ImageMagick, fonts, Python and GPG.

## Clone and inspect

```bash
git clone https://github.com/paksaitsolutions/Paksa-OS.git
cd Paksa-OS
```

Review `config/os.conf`, the package manifests (`packages.list`, `download.list`, `optional-applications.list` and `post-index-packages.list`), and the `overlay/` tree before building. Packages that register APT index-update hooks are installed only after the full Ubuntu and Mozilla indexes have been refreshed.

## Run source checks

```bash
scripts/check.sh
```

The validation script checks shell syntax, runs ShellCheck when available, parses supported Python/JSON/XML/YAML and desktop-entry files, checks duplicate package entries, scans for an accidentally committed private GPG key, and validates the generated website when Python Markdown is installed.

To check package names against the configured Ubuntu suite:

```bash
scripts/check.sh --packages
```

This check requires network access and can take longer.

## Build a full ISO

```bash
sudo ./build.sh
```

For faster development builds with lower compression effort:

```bash
sudo FAST=1 ./build.sh
```

The ISO and SHA-256 checksum are written to `output/`.

## Build Paksa packages only

```bash
scripts/package.sh
```

This does not require root. It generates the Paksa Debian packages under `output/packages/` by default.

The persistent package is `paksa-desktop`; the live installer package is `paksa-installer`. Test package installation only in a disposable Ubuntu-based VM because the desktop package changes system configuration and installs privileged services.

## Test in QEMU

Install QEMU and OVMF, build the ISO, then run:

```bash
./run-vm.sh
```

The helper expects `/usr/share/ovmf/OVMF.fd` and creates a 40 GB virtual disk if needed. Adjust the firmware path if your host distribution uses another location.

## Build pipeline

| Script / file | Responsibility |
|---|---|
| `scripts/10-bootstrap.sh` | Creates the minimal Ubuntu root filesystem with debootstrap |
| `scripts/20-packages.sh` | Installs the package manifest |
| `scripts/25-browser.sh` | Adds Mozilla's signed repository, refreshes all configured indexes and installs Firefox with APT source pinning |
| `config/post-index-packages.list` | Packages with APT index-update hooks; installed after repository refresh by `scripts/30-customize.sh` |
| `scripts/30-customize.sh` | Builds and installs Paksa packages, configures identity/services/security and updates initramfs |
| `scripts/40-iso.sh` | Cleans the root filesystem, creates SquashFS and writes the hybrid ISO |
| `scripts/package.sh` | Assembles the persistent desktop and live installer Debian packages |
| `scripts/check.sh` | Runs source/configuration checks |

## GitHub Actions

- **Checks:** runs on pushes to `main` and pull requests.
- **Validate Paksa AI:** validates/compiles the assistant source when relevant files change.
- **Build ISO:** manually triggered; builds the ISO, creates build provenance and, on `main`, puts the ISO on the Releases page. GitHub does not accept files of 2 GB or more.
- **Publish updates:** builds the desktop package, then uses a protected environment to sign and publish the APT repository.
- **Website:** builds this website from `wiki-pages/` and `website/` and deploys it to GitHub Pages.

## Release discipline

For a release candidate:
1. Start from a clean clone of the intended commit.
2. Run `scripts/check.sh --packages`.
3. Build the ISO.
4. Boot it in a VM and test installation.
5. Test local Paksa AI, Guard events, Daily Jobs and policy behavior.
6. Verify checksum and GitHub provenance.
7. Test updates in a disposable installed VM before publishing to users.

A successful source check does not prove runtime correctness or full hardware compatibility.
