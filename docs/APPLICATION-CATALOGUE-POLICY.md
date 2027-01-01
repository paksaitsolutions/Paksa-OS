# Application catalogue policy

For maintainers. The page for users is [Included Apps](https://paksaitsolutions.github.io/Paksa-OS/Application-Catalogue).

## Product direction

Paksa OS targets home users, students, professionals, businesses, developers and IT administrators from one desktop platform. The delivery model is balanced: a useful set of everyday applications is installed by default; specialist software is discoverable through Paksa OS Center / KDE Discover and trusted package sources.

This catalogue is the product policy. It does not claim that every listed application is currently installed or integrated. The **Current repository status** column distinguishes what the source tree actually packages from future recommendations.

## Delivery tiers

- **Core:** preinstalled because it supports everyday desktop use or an essential operating-system workflow.
- **Paksa platform:** Paksa-developed components integrated with the OS and maintained as part of the platform.
- **Optional:** discoverable and installable when the user needs it; not part of the default image.
- **Future integration:** a proposed product capability that requires implementation and validation before it is advertised as available.

## Core desktop catalogue

| Area | Application | Delivery | Current repository status |
|---|---|---|---|
| Web | Firefox | Core | Installed by scripts/25-browser.sh from Mozilla's signed APT repository |
| Files | Dolphin | Core | In config/packages.list |
| Office | LibreOffice Writer, Calc, Impress | Core | In package manifest |
| PDF and documents | Okular, PDF Arranger, Paksa PDF tools | Core | Packages and Paksa PDF tooling are present |
| Text editing | Kate | Core | In package manifest |
| Terminal | Konsole | Core | In package manifest |
| Archive management | Ark, 7zip | Core | In package manifest |
| Images | Gwenview | Core | In package manifest |
| Screenshots | KDE Spectacle | Core | In package manifest |
| Email and calendar | Evolution | Core | In package manifest; configured by the user |
| Audio and video playback | VLC, Elisa | Core | In package manifest |
| Passwords | KeePassXC | Core | In package manifest |
| Connectivity | KDE Connect | Core | In package manifest |
| System settings | KDE System Settings, Info Center, System Monitor | Core | KDE packages in manifest |
| Calculator | KCalc | Core | In package manifest |
| Backup and recovery | Backup (Paksa platform, uses restic), Timeshift | Core | Backup needs a USB drive and a password chosen by the user; Timeshift must be set up by the user |

Core means the default experience should include the application. Before changing the image, confirm package availability and size for the target Ubuntu release and verify that the application launches correctly in a clean installed system.

## Paksa platform catalogue

| Component | Delivery | Responsibility | Repository status |
|---|---|---|---|
| Paksa OS Center | Paksa platform | Unified status, diagnostics and guided controls | Existing project component |
| Paksa AI | Paksa platform | OS help, document assistance and user-approved actions | Existing project component |
| Paksa Guard | Paksa platform | Local security monitoring and selected containment workflows | Existing project component |
| Paksa Daily Jobs | Paksa platform | Opt-in user-session automation and reminders | Existing project component |
| Company policy and event forwarding | Paksa platform / managed devices | Administrator-defined controls and secure event forwarding | Existing project capability |
| Paksa OS Center application discovery | Future integration | Curated catalogue, install/remove/update state and source trust information | Discover is packaged; Paksa-specific catalogue integration is a roadmap item |

Do not describe a future integration as an implemented feature until code, packaging, tests and documentation agree.

## Optional applications

These are useful, but should not all be installed in the default image.

| Category | Recommended applications | Why optional |
|---|---|---|
| Creative graphics | GIMP, Inkscape | Specialist image and vector editing |
| Video production | Kdenlive, OBS Studio | Large specialist workflows |
| Photography and scanning | Skanlite, darktable | Needed by particular users and hardware |
| Budget and finance | HomeBank | Personal finance workflow; not universal |
| Remote access | KRDC, Remmina, RustDesk | Different protocols and trust considerations |
| Communication | Thunderbird, Signal, Element, Jitsi, Zoom | Users choose providers and accounts; Evolution already supplies desktop email |
| Cloud and collaboration | Nextcloud desktop, ONLYOFFICE | Depends on organisation and service |
| Development | VSCodium / VS Code, Git GUI, DBeaver, Postman, Docker or Podman, language SDKs | Toolchains vary and can consume substantial disk space |
| Virtualisation | VirtualBox, virt-manager | Hardware and workload dependent |
| Media and gaming | Steam, additional media tools | Not required for the general desktop |
| Downloads | qBittorrent | Specialist use; do not make it a default recommendation |
| Games | KPatience, KMines | Entertainment rather than core productivity |

The first balanced-image pass moves HomeBank, GIMP, Kdenlive, OBS Studio, KRDC, qBittorrent, KPatience and KMines out of the default manifest. Their package IDs are recorded in config/optional-applications.list; KDE Discover remains the package manager. Their stable IDs and descriptive metadata are recorded in config/optional-applications.json. The catalogue explicitly labels them as Ubuntu archive package candidates, not Paksa-certified applications. This is metadata and discovery groundwork; the graphical catalogue and live installed/update state are not implemented yet. Kamoso, Skanlite, accessibility, language input, printer/scanner support and security components remain in the default image pending hardware and workflow testing.


## Paksa OS Center discovery status

The Applications page reads the packaged JSON catalogue and optional package allowlist. It rejects schema drift, invalid package identifiers, duplicate entries and entries outside the optional allowlist. Installed state is queried read-only through `dpkg-query`; an unavailable query is shown as unavailable rather than guessed. **Get** opens KDE Discover with a search for that app, **All apps** opens Discover, and **Details** shows publisher, licence, source, package and permissions. The Center does not install, remove or update packages itself.

## Security and trust requirements

1. Prefer Ubuntu archive packages and Paksa-signed packages for system integration.
2. Use Flatpak for suitable desktop applications where the publisher and source can be verified. Do not silently enable an unreviewed remote.
3. Display the publisher, package source, version, permissions and update channel in the software centre.
4. Never install an application merely because an AI assistant recommends it. Show the proposed package and source and ask for user approval.
5. Do not grant root access to ordinary desktop applications. Use narrow, auditable privileged helpers and polkit rules where system changes are necessary.
6. Keep application updates separate from Paksa OS system-policy changes and explain restart requirements.
7. Respect AppArmor, Flatpak permissions and existing system hardening. Avoid duplicate security agents that compete for the same controls.
8. Provide a clear uninstall path and explain when user data or configuration remains after removal.

## Software catalogue implementation rules

- Treat config/packages.list and config/download.list together as the authoritative manifest of the default applications. The first is on the ISO, the second is downloaded in the background after the first start.
- Treat config/optional-applications.json as descriptive catalogue metadata and config/optional-applications.list as the package-ID allowlist; automated tests require an exact one-to-one match.
- Catalogue publisher, license and permission fields are disclosure prompts, not claims of independent certification; verify actual package metadata at install time.
- Keep separately sourced Firefox installation in scripts/25-browser.sh; do not add a duplicate Firefox package line without reviewing the Mozilla pinning logic.
- Use KDE Discover as the existing package-management front end. Paksa OS Center should integrate or guide users to it rather than create a second package manager.
- Add application metadata and curated categories before adding a large number of packages.
- Test every default application in a clean virtual machine and on representative hardware.
- Document whether an application is installed by default, optional, or planned. Never imply that a catalogue listing means it is preinstalled.

## Current scope

The present repository already provides a substantial KDE desktop, LibreOffice, Evolution, document/PDF tools, multimedia utilities, security tooling, Flatpak support and Paksa-specific components. The immediate priority is not to add more software. It is to make the default selection coherent, reduce unnecessary image weight, and give users a safe, understandable route to optional applications.
