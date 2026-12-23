# Desktop and Applications

Paksa OS uses KDE Plasma and a curated set of Linux desktop applications.

## Desktop experience

The project includes a taskbar and application launcher, desktop icons, window snapping, light and dark themes, custom wallpapers, login and boot branding, KDE System Settings, and a live desktop session with graphical installer.

## Paksa OS Center

Paksa OS Center is the first-run desktop hub. The README describes shortcuts for browsing, email, installing applications, connecting a phone, backing up files and running Windows applications. It also presents security and performance information in plain language.

Its checks and controls are diagnostics and guided actions, not a guarantee that the system is secure or fast on every configuration. Review any proposed change before applying it.

## Included application categories

| Category | Examples |
|---|---|
| Web and communication | Firefox, Evolution |
| Office and productivity | LibreOffice Writer, Calc, Impress, Draw, Math |
| Documents and text | Okular, Kate |
| Graphics and photography | GIMP, Gwenview, KolourPaint |
| Video and audio | VLC, Elisa, Kdenlive, OBS Studio |
| Phone and peripherals | KDE Connect, Skanlite, printer tools |
| Remote access and downloads | KRDC, qBittorrent |
| Passwords and encrypted files | KeePassXC, Plasma Vault |
| Backup and recovery | Kup, Timeshift |
| Security | ClamAV, UFW and system security tooling |
| Games | KPatience, KMines |

The exact installed set is controlled by `config/packages.list`. Dependencies may add supporting packages not listed as end-user applications.

## Install more software

Use KDE Discover / Software Center. The package list includes Flatpak and Discover's Flatpak backend; Flathub is available after setup according to the README.

Prefer official distribution repositories or trusted application publishers. Review permissions and publisher identity before installing third-party software.

## Language and accessibility

The package list includes fonts for multiple scripts, Chinese/Japanese/Korean input method support, spell-check dictionaries, Orca screen reader, and speech-dispatcher components. Exact availability depends on package installation and user configuration.