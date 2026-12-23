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

## PDF tools

Open **PDF tools**, or right-click a PDF. Each result is a new file next to the original, and nothing is sent anywhere.

| Tool | What it does |
|---|---|
| Sign | Adds your digital signature. Create one yourself, or use a certificate file (`.p12`, `.pfx`) from your company or a certificate authority |
| Check signatures | Says in plain words who signed, whether the document was changed, and whether a known authority confirms the name |
| Protect with a password | Encrypts the PDF with AES-256 |
| Make text searchable | Recognises the text in scans and photos, on your own computer. Finds out by itself if it is English, Urdu, Arabic, Hindi or Russian; choose German, French, Spanish, Italian, Portuguese or Turkish yourself, unless it is the language of your computer. Urdu works in Naskh letters, not in Nastaliq or handwriting |
| Combine, Make smaller, Arrange pages | Joins PDFs, shrinks them for email, and moves, rotates or removes pages |

- A signature you create yourself proves that a document was not changed. It does not prove who you are, because nobody confirms your name. For that, use a certificate from your company or a certificate authority. Which signatures are legally binding depends on your country.
- Companies with their own certificate authority can put its certificate (PEM format, ending in `.crt`) in `/usr/local/share/ca-certificates/` and run `sudo update-ca-certificates`. **Check signatures** then confirms the names of their staff. This also makes the computer trust websites with certificates from that authority.
- **Check signatures** works offline, so it cannot tell if a certificate was cancelled early.
- Your key is stored encrypted with your signature password in `~/.local/share/paksa/signature/`. Nobody can recover a forgotten password.
- Text recognition can misread letters and numbers. Check amounts and account numbers yourself.

## Encrypted email

Evolution can sign and encrypt email in both common ways:

- **With a certificate (S/MIME)**, common in companies: import your `.p12` file in Evolution under **Edit → Preferences → Certificates**, then choose it in your account under **Security**.
- **With OpenPGP**, common among private users: create a key pair in **Kleopatra**, exchange public keys with the other person, then choose your key in your Evolution account under **Security**. Kleopatra also encrypts files.

Only the content is encrypted. The subject, sender and receiver stay readable.

## Home budget

**HomeBank** keeps track of your income, spending and budget. The data stays on your computer.

## Included application categories

| Category | Examples from the package manifest |
|---|---|
| Web and communication | Firefox, Evolution |
| Office and productivity | LibreOffice Writer, Calc, Impress, Draw, Math |
| Documents and text | Okular, PDF tools, PDF Arranger, Kate |
| Home budget | HomeBank |
| Graphics and photography | GIMP, Gwenview, KolourPaint |
| Video and audio | VLC, Elisa, Kdenlive, OBS Studio |
| Phone and peripherals | KDE Connect, Skanlite, printer tools |
| Remote access and downloads | KRDC, qBittorrent |
| Passwords and encrypted files | KeePassXC, Plasma Vault, Kleopatra |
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