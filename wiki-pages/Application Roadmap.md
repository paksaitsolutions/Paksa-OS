# Application Catalogue and Integration Roadmap

## Objective

Deliver a balanced, universal Paksa OS application experience without turning the installation image into an oversized bundle. The roadmap builds on the existing KDE Plasma desktop, Discover / Flatpak support, config/packages.list, Paksa OS Center, Paksa AI, Paksa Guard and Daily Jobs.

## Guiding decisions

- One Paksa OS platform for home, business, education and development users.
- One curated default application set, not separate operating-system editions.
- Specialist applications remain optional and are installed only when needed.
- KDE Discover remains the package-management foundation; Paksa OS Center provides Paksa-specific discovery, guidance and status.
- AI can explain and propose application actions, but installation, removal and privileged changes require explicit user approval.
- Package sources, publisher identity, permissions and update state must be visible.

## Phase 0 — Baseline and inventory

**Status: baseline and first balanced-image pass implemented; clean installed-system measurements remain outstanding**

1. Parse config/packages.list and config/optional-applications.list; scripts/check.sh --packages checks both lists against the Ubuntu 26.04 (resolute) archive.
2. Identify packages that are libraries, drivers, services, desktop utilities and user-facing applications.
3. Record installed size, dependencies, launchers, duplicate functionality and hardware requirements.
4. Confirm the separate Firefox flow in scripts/25-browser.sh and the Mozilla repository pinning.
5. Inventory existing Paksa components and their desktop launchers, service units, polkit actions and configuration.
6. Establish a clean-build baseline: ISO size, installed disk footprint, boot time, memory use and package installation failures. These runtime measurements require a clean ISO build and installed VM; source-only CI does not provide them.

**Exit criteria:** package manifests and the separately sourced Firefox flow are reproducibly validated. ISO size, installed footprint, boot time, memory use and clean-install failures remain unmeasured until a clean build and VM run are recorded.

## Phase 1 — Balanced default image

**Priority: highest — first package selection pass implemented; clean VM validation required before release sign-off**

1. Keep the essential desktop, browser, office, email, PDF, file, archive, media playback, password and system tools.
2. Review specialist applications currently in the base manifest: GIMP, Kdenlive, OBS Studio, qBittorrent, HomeBank, KRDC and games. These eight packages are now in config/optional-applications.list rather than the default manifest.
3. Move suitable specialist applications to config/optional-applications.list. Retain anything required by an existing Paksa workflow or hardware support. Kamoso remains in the default image for now.
4. Keep accessibility, language input, printer/scanner support and security components available; do not remove them solely to reduce image size.
5. Build and test a clean ISO and installed system after each manifest change. Source-level package validation is automated; a clean installed-system regression run is still required.

**Exit criteria:** all core workflows work after installation; the image and installed footprint are measured; no existing Paksa feature regresses. Do not mark this phase release-complete until the clean ISO/VM measurements and desktop checks are recorded.

## Phase 2 — Curated optional application catalogue

**Priority: high**

1. Define catalogue metadata: stable ID, display name, summary, category, package ID, package source, publisher, license, architecture, permissions and support status. A first versioned JSON metadata catalogue now covers all eight optional package IDs; live versions and actual permissions remain package-manager data.
2. Add curated categories: Office, Communication, Creative, Development, Security, System Tools, Education and Media.
3. Start with applications already available through trusted Ubuntu repositories and verified Flatpak publishers.
4. Show installed / available / update available states using the package-management system as the source of truth.
5. Provide application detail, publisher/source information, permissions and a clear uninstall action.
6. Do not create a parallel package database or bypass APT / Flatpak transaction handling.

**Exit criteria:** catalogue entries resolve to real packages; install, update and removal states are accurate; source and publisher information is visible. Metadata consistency is tested, but graphical discovery and live package states are still pending.

## Phase 3 — Paksa OS Center integration

**Priority: high**

1. Add an Applications area to Paksa OS Center that opens or integrates with Discover.
2. Surface curated recommendations without presenting advertisements as system recommendations.
3. Add filters for category, installed state, source and accessibility. The Applications tab now has category filtering and read-only dpkg installed-state display; source and accessibility filters remain future work.
4. Explain when an application is Flatpak, Ubuntu APT, Mozilla APT or Paksa-signed. Current optional entries disclose Ubuntu archive package source and publisher label; richer source-specific detail awaits integration with Discover metadata.
5. Show warnings for unverified sources or broad permissions.
6. Keep system updates and application updates distinguishable.

**Exit criteria:** users can find and inspect optional applications and hand off to Discover without confusing the catalogue with a security certification or an independent package manager. The first UI stage is implemented; install/update/remove state remains managed by Discover.

## Phase 4 — Paksa AI application assistance

**Priority: medium**

1. Add a read-only application discovery intent to Paksa AI.
2. Let AI explain an application and compare safe alternatives using catalogue metadata.
3. Let AI prepare an installation proposal that names the package, source, publisher and permissions.
4. Require explicit user confirmation before any package transaction.
5. Route approved transactions through existing package-management interfaces and privilege controls.
6. Log the outcome without storing passwords, API keys or unrelated personal content.

**Exit criteria:** no package is installed, removed or upgraded without an explicit approval step; AI cannot execute arbitrary package-manager commands.

## Phase 5 — Optional user profiles

**Priority: medium**

Profiles are application bundles, not separate OS editions:

- **Home:** everyday communication, documents, media and personal finance options.
- **Professional:** office collaboration, PDF tools, meetings, scanning and remote-work options.
- **Developer:** editors, Git, SDKs, containers, databases and API tools.

Profiles should be previewable and editable before installation. They must not silently add services, enable remote repositories or change security policy.

**Exit criteria:** profile selection lists every package and source before installation; users can deselect individual items; failed transactions can be reported and recovered safely.

## Phase 6 — Release quality and maintenance

1. Add automated validation for catalogue schema, package IDs, duplicate entries and broken links.
2. Test supported install, upgrade and removal paths in clean VMs.
3. Test offline and low-bandwidth behavior, interrupted downloads and repository failures.
4. Check application launchers, MIME associations, file previews and desktop integration.
5. Test Flatpak permission visibility and removal behavior.
6. Publish supported application versions and a compatibility policy.
7. Review the catalogue each release and remove stale or unmaintained recommendations.

**Exit criteria:** reproducible tests pass on the supported image; documentation matches actual package state; no unsupported availability claims remain.

## Suggested first implementation sequence

1. Create a machine-readable catalogue from the package manifest, while keeping the manifest authoritative for the ISO.
2. Classify current packages into Core, Paksa platform, Optional and System dependency.
3. Add the catalogue and roadmap documentation to the project website.
4. Produce a measured baseline build.
5. Propose a minimal package-manifest change set only after the baseline inventory is complete.
6. Implement the Discover integration after package/source metadata and transaction behavior are understood.

## Non-goals

- Do not replace APT or Flatpak with a custom package manager.
- Do not bundle every popular application into the ISO.
- Do not silently enable Flathub or other third-party remotes.
- Do not let Paksa AI bypass user confirmation or system privilege controls.
- Do not market planned catalogue integrations as completed features.
