# Desktop and Applications

Paksa OS uses KDE Plasma as its desktop environment and supplies a curated set of applications for common personal and professional work.

## Desktop experience

The repository provides:

- Taskbar, application launcher, desktop icons and window snapping.
- Coordinated light and dark Plasma themes.
- Paksa wallpapers, login screen, boot splash and installer artwork.
- KDE System Settings, Discover and desktop utilities.
- Live session for evaluation and a Calamares installer.

![Paksa OS desktop](images/desktop.png)

## Paksa OS Center

Paksa OS Center is the main status and guided-control interface. Its tabs are:

- **Welcome:** shortcuts to common desktop tasks.
- **Security:** firewall, updates, AppArmor, Secure Boot, Guard, malware signatures, safe DNS, phone access, USB, camera, encryption and backup checks.
- **Speed:** power profile, memory, disk space, startup time and startup applications.
- **Attacks:** recent Guard events and decisions for processes that Guard has frozen.

The Center explains findings in plain language. It is a diagnostic and guided-control interface, not a certification that the computer is secure.

![Paksa OS Center](images/center.png)

## Daily Jobs

Daily Jobs provides optional, user-session chores. Every job starts disabled. Users can enable sorting of Downloads, moving old files to Trash, converting selected files to PDF in a restricted environment, generating a weekly DOCX report and scheduling reminders.

The History tab records work. File sorting avoids overwriting names and supports undo when paths remain available. Old downloads go to desktop Trash rather than permanent deletion. See [Daily Jobs](Daily-Jobs).

## Included application categories

| Category | Examples from the package manifest |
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
| Security | ClamAV, UFW, AppArmor and Paksa Guard |
| Games | KPatience, KMines |

The exact installed packages are controlled by `config/packages.list`. Dependencies may add supporting packages.

## Install more software

Use KDE Discover / Software Center. The package manifest includes Flatpak and Discover's Flatpak backend. Flathub availability depends on setup and repository configuration. Prefer trusted publishers and review application permissions before installing third-party software.

## Language and accessibility

The package manifest includes fonts for multiple scripts, Chinese/Japanese/Korean input methods, spell-check dictionaries, Orca screen reader and speech-dispatcher components. Actual language and accessibility behavior depends on installed packages and user configuration.

## Hardware controls

Paksa OS Center exposes supported actions for phone connectivity, camera control, USB restrictions and other desktop settings. Some changes require administrator authentication. Company policy may override user-level choices on managed computers.