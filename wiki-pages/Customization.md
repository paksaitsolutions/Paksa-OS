# Customization

Make your own edition: your name, colours, wallpaper, apps and rules, for a company, a school or a region. Name, apps, artwork and system files are kept apart, so you change only what you need.

## Operating-system identity

Edit `config/os.conf`:

```bash
OS_NAME="Paksa OS"
OS_ID="paksa"
OS_VERSION="1.0"
OS_CODENAME="First Light"
OS_URL="https://github.com/paksaitsolutions/Paksa-OS"
UPDATES_URL="https://paksaitsolutions.github.io/Paksa-OS"
ACCENT="#2f9e8f"
SUITE="resolute"
SUITE_VERSION="26.04"
```

Use a lowercase `OS_ID` beginning with a letter and containing lowercase letters and digits only. It becomes part of package names, filesystem paths, service names and theme identifiers.

Changing the Ubuntu suite is not a branding-only change. Update the package manifest, repositories, build dependencies, installer settings and CI environment, then validate the new base in a clean build.

## Package manifest

Edit `config/packages.list` for what is on the ISO, and `config/download.list` for what downloads after the first start. Write one APT package name per line. Lines beginning with `#` are comments.

Validate syntax and duplicate entries:

```bash
scripts/check.sh
```

Validate package availability against the configured Ubuntu suite:

```bash
scripts/check.sh --packages
```

The package check requires network access to Ubuntu package indexes.

## Branding

Place replacement artwork under `branding/custom/` using the filenames expected by `branding/make-art.sh`, including `logo.svg`, `wallpaper-light.jpg` and `wallpaper-dark.jpg`.

The artwork generator creates defaults and then applies custom assets. Change `ACCENT` in `config/os.conf` to adjust the desktop/installer accent.

## Filesystem overlay

Files in `overlay/` are copied into the target root filesystem and packaged. Use placeholders instead of hard-coding distribution identity:

- `@OS_NAME@`
- `@OS_ID@`
- `@OS_ID_CAP@`
- `@OS_VERSION@`
- `@OS_CODENAME@`
- `@OS_URL@`
- `@ACCENT@`

Keep each overlay path aligned with its intended target path. Review privileged scripts and systemd units carefully.

## Paksa Guard customization

Guard behavior is implemented in `overlay/usr/libexec/@OS_ID@-guard`. Its detection paths, decoy names and response logic are security-sensitive. Do not weaken a detection or change automatic process freezing without adding tests and documenting false-positive/false-negative implications.

## Company policy example

The example policy is `overlay/usr/share/@OS_ID@/policy.example.conf`. It documents supported settings for USB storage, USB lock, camera, cloud AI, blocked sites, screen-lock timeout and log forwarding.

The installed policy file must be root-owned and not group/world writable. Validate a candidate policy with the installed `@OS_ID@-policy --check FILE` command before applying it.

## Custom build hook

If executable `config/custom.sh` exists, the customization stage runs it inside the target root filesystem with elevated build-time privileges. Keep it deterministic, auditable and limited to trusted operations. Never embed API keys, private signing keys or user data.

## Rebuild guidance

| Change | Suggested approach |
|---|---|
| Identity, artwork or theme | Rebuild packages and ISO; verify branding in VM |
| Package manifest | Run package checks, then a full `sudo ./build.sh` |
| OS_ID or package removal | Start from a clean build directory |
| Paksa package content | Run `scripts/package.sh` and test the generated Debian package |
| Guard or policy behavior | Add/execute security-focused tests and test in an isolated VM |

For release candidates, prefer a clean clone and full build over relying only on incremental artifacts.
