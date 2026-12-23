# Customization

Paksa OS supports downstream variants without editing every branded file by hand.

## OS identity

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

Use a lowercase identifier beginning with a letter and containing only lowercase letters and digits for `OS_ID`. It becomes part of package names, paths, host identity and theme identifiers.

Changing the Ubuntu suite/base version is a substantial engineering change. Update the package list, repositories, build dependencies, installer configuration and CI host as appropriate; do not change only the version string.

## Applications

Edit `config/packages.list`, one apt package per line. Comments begin with `#`. Validate package names with:

```bash
scripts/check.sh --packages
```

## Branding

Place replacement artwork in `branding/custom/` using filenames expected by the artwork script, such as `logo.svg`, `wallpaper-light.jpg`, and `wallpaper-dark.jpg`.

The artwork generator creates defaults; files in `branding/custom/` are copied over generated output. Change `ACCENT` in `config/os.conf` to change the desktop/installer highlight color.

## Desktop overlay

Files in `overlay/` are copied into the target OS filesystem and assembled into the Paksa desktop package. Use placeholders rather than hard-coding branding:

- `@OS_NAME@`
- `@OS_ID@`
- `@OS_ID_CAP@`
- `@OS_VERSION@`
- `@OS_CODENAME@`
- `@OS_URL@`
- `@ACCENT@`

Keep paths aligned with their destination in the target filesystem.

## Custom build hook

The customization script runs an executable `config/custom.sh`, if present, inside the target root filesystem during customization. It is a privileged build-time hook. Review it carefully, keep it deterministic, and do not add unverified scripts.

## Rebuild after changes

| Change | Suggested command |
|---|---|
| Settings/artwork/theme | `sudo scripts/30-customize.sh && sudo scripts/40-iso.sh` |
| Package list | `sudo ./build.sh` |
| OS_ID or package removal | Remove the build directory and rebuild from a clean rootfs |
| Paksa-specific package contents | `scripts/package.sh` then test the generated package |

Incremental rebuilds depend on a consistent build root. For a release candidate, prefer a clean clone and complete build.