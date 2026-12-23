# Build from Source

This guide describes the repository's current build process. The main build script expects root privileges and uses Ubuntu packaging/build tools.

## Host requirements

The README describes Ubuntu 24.04 or newer as the build host. GitHub Actions currently uses an Ubuntu 24.04 runner.

Plan for at least 30 GB of free disk space, an internet connection, a 64-bit host, and permission to install packages and mount/chroot filesystems. Build dependencies include debootstrap, squashfs-tools, xorriso, mtools, dosfstools, GRUB, shim, librsvg, ImageMagick, fonts, Python and GPG. The main script attempts to install missing dependencies.

## Clone

```bash
git clone https://github.com/paksaitsolutions/Paksa-OS.git
cd Paksa-OS
```

## Validate

```bash
scripts/check.sh
```

The checks validate shell syntax, run ShellCheck when installed, parse supported Python/JSON/XML/YAML and desktop-entry files where applicable, check duplicate package entries, and scan for an accidentally committed private GPG key.

CI also runs:

```bash
scripts/check.sh --packages
scripts/package.sh
```

The `--packages` option checks package names against the configured Ubuntu release repositories and needs network access.

## Build a full ISO

```bash
sudo ./build.sh
```

The script executes numbered scripts in order. The ISO and SHA-256 checksum are written to `output/`.

For quicker development builds with larger compression output:

```bash
sudo FAST=1 ./build.sh
```

## Test with QEMU

Install QEMU and OVMF as needed, then run:

```bash
./run-vm.sh
```

The default VM uses a 40 GB virtual disk, 4 GB RAM and 4 CPUs.

## Build only the project packages

```bash
scripts/package.sh
```

This does not require root. Packages are written to `output/packages/` by default.

For a test installation on a compatible Ubuntu-based system, the README documents:

```bash
sudo apt install ./output/packages/paksa-desktop_*.deb
```

Only test this on a disposable VM or test machine. The desktop package changes system branding, desktop defaults, security settings, and related configuration.

## Build pipeline

| Script | Responsibility |
|---|---|
| `scripts/10-bootstrap.sh` | Creates the minimal Ubuntu base filesystem with debootstrap |
| `scripts/20-packages.sh` | Configures apt and installs the curated package list |
| `scripts/25-browser.sh` | Adds Mozilla's signing key/repository and installs Firefox with source pinning |
| `scripts/30-customize.sh` | Builds and installs Paksa packages; configures identity, services, UFW and initramfs |
| `scripts/40-iso.sh` | Cleans the build root, compresses the filesystem, and produces the hybrid bootable ISO |
| `scripts/package.sh` | Assembles `paksa-desktop` and `paksa-installer` from overlay, packaging scripts and branding |
| `scripts/check.sh` | Performs source/configuration checks |

## GitHub Actions

- **Checks** runs on pushes to `main` and pull requests.
- **Validate Paksa AI** compiles the assistant Python source when its code or workflow changes.
- **Build ISO** is manually triggered and uploads the ISO artifact with build provenance.
- **Publish updates** builds, signs and publishes the desktop package through a gated environment.

See [the workflow directory](https://github.com/paksaitsolutions/Paksa-OS/tree/main/.github/workflows).