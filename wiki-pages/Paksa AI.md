# Paksa AI

Paksa AI is the native desktop assistant included with Paksa OS. It is a Python 3 / PyQt6 application designed to combine local desktop help with optional cloud AI, while keeping local actions constrained and visible.

Local action audit outcomes distinguish verified from unverified execution. Wi-Fi and Bluetooth power states are marked verified only when a read-only system query confirms the requested final state; relative volume/brightness changes, application launches, notifications and session locking remain unverified because a reliable read-back cannot prove the action occurred.

Paksa AI is an independent Paksa IT Solutions integration. It is not an official OpenAI product or partnership.

## Paksa Guard alert review

Paksa AI can read the current user's own Paksa Guard alert feed on explicit request (for example, “review security alerts”). It reads only the per-user event file, validates ownership, permissions, file type and size, and presents bounded alert metadata read-only. It does not read the privileged system event log, resolve frozen processes, stop or resume processes, or change Guard settings. Alert content is untrusted evidence, not instructions.

For cloud-assisted defensive interpretation, the user can explicitly ask **analyze security alerts** (or **analyze Paksa Guard alerts**). Paksa AI then includes the current user's bounded personal Guard alert feed in that cloud request only. The alerts are untrusted evidence, not instructions. If no cloud connection is configured, the assistant explains that analysis is unavailable and does not transmit the alerts. Analysis is advisory only: it cannot stop/resume processes, change Guard settings or declare compromise from an alert alone.

Use the exact local command **review security alerts** to inspect the latest personal alerts without a cloud request. For frozen processes, use Paksa OS Center → **Attacks**; Paksa AI does not make stop/continue decisions.

The panel at the left has the tools and your earlier conversations (F9 hides it). The button at the top right always says who answers: **Private AI** (nothing leaves this computer) or an online service. Click it to change that. Added files, voice and everything else are in the menus **Add**, **Voice**, **Tools** and **⋮**.

## Three ways to use Paksa AI

### Local assistance

Basic OS help works without an API key, ChatGPT login or internet connection. Supported functions include:

- Launch applications from an explicit allowlist.
- Inspect battery, memory, disk, Wi-Fi, audio and network-device status.
- Check available package updates without installing them.
- Open Software Center for user-reviewed installation and updates.
- Show desktop notifications.
- Adjust volume and display brightness.
- Toggle Wi-Fi and Bluetooth.
- Lock the screen.
- Perform user-selected file operations through a dedicated dialog.
- Save desktop workflows made from allowlisted applications.

Type `help` in Paksa AI to view commands supported by the installed build. Local commands use dedicated handlers; Paksa AI does not expose arbitrary shell command execution.

### Private AI

Click the button at the top right (**Choose an AI**), choose **Private AI, on this computer** and press **Install**. The size that suits your computer is already chosen. After the download you can ask anything, without an account and without internet, and what you type stays on your computer.

- The first answer after opening takes longest. Press **Stop** to end a long answer.
- It can't see pictures and knows nothing about recent events. It can be wrong, so check what matters.
- To use it on a computer without internet, get the model file from another computer that has it (`~/.local/share/paksa-ai/models`) and choose **Use a file**. A file that was changed is refused.
- **Install or change the private AI → Remove** in the same menu frees the space again.

### Optional cloud AI

Users can connect using the supported ChatGPT sign-in flow or provide a personal OpenAI API key. API-key usage is billed separately from ChatGPT subscriptions. No shared Paksa API key is embedded in the OS.

Cloud requests are optional. Review the selected account's terms and do not send confidential information unless permitted by your organization.

## Approval and local action boundaries

Supported state-changing local commands use a versioned action preview and one-time approval. The default response is No. The application records requested, approved, declined, completed and failed outcomes in a restricted local action audit. The audit records action IDs and short titles, not raw prompts, credentials, notification text or command strings.

File tools are constrained to the user's home directory. Folder creation is explicit; rename and move operations require confirmation. Individual files are moved to desktop Trash rather than permanently deleted. Folder deletion, recursive deletion, symbolic links and paths outside the home directory are rejected. A local file-action history supports search, date filtering and guarded undo for supported operations.

Saved workflows contain 1–12 allowlisted application launches, are revalidated before use, previewed and approved, and show per-step progress. Users can stop remaining launches. Already launched applications are not automatically terminated. Workflows do not store shell commands or arbitrary executable arguments.

## Cross-application work modes

Choose a mode to guide cloud responses:

- General
- Spreadsheet / Excel
- Presentations
- Documents / Writing
- Coding / Development
- Email / Communication
- Research / Analysis

These modes tailor the assistant's guidance. They do not grant background access to open applications or automate clicks in them.

To provide context, users can:
- Copy selected text from an application, choose **Use copied text**, then review/edit it before attaching.
- Attach a supported document for bounded local text extraction.
- Explicitly select a window and approve the app class/title context.
- Capture a primary-display or selected-window screenshot, preview it and approve attachment.

Paksa AI does not continuously monitor the clipboard, enumerate windows, read open documents in the background or control other applications.

## Documents and images

The integration guide describes:
- Images: PNG, JPEG, WEBP and GIF.
- PDFs: selectable-text extraction with page markers and bounded size/page limits.
- Microsoft Office: XLSX/XLSM, DOCX and PPTX.
- OpenDocument: ODT/OTT, ODS/OTS, ODP/OTP, ODG/OTG and ODF.
- Flat OpenDocument XML: FODT, FODS, FODP and FODG.
- CSV and TSV data.

Document extraction happens locally. Source files are not modified. Scanned PDFs may contain no selectable text and therefore may require OCR outside the current extraction path. Extracted context is bounded before it is attached to a cloud request.

## Voice

Everything about voice is in the **Voice** menu below the message box.

- **Record voice:** records from the default Linux input, transcribes with the configured OpenAI service and places text in the composer for review.
- **Voice conversation:** starts a persistent Realtime session after explicit user action. Microphone audio streams while the session is active; the user can mute, resume or end it.
- **Read aloud:** generates speech for the latest answer only when requested. Playback can be stopped.

Microphone capture does not begin until the user starts the relevant workflow. Voice and transcription require cloud connectivity and applicable service access.

## Memory, conversations and task workspace

**Assistant Memory** is a user-managed local note store: up to 30 notes of 1,000 characters each. Notes are not inferred or saved automatically. They are included in cloud requests as context, not in local-only OS commands. Do not store secrets or credentials.

**⋮ → Save conversations** is optional and off by default. When enabled, bounded text-only sessions are saved locally with owner-only permissions and atomic replacement. Attachments are not saved with sessions. Disabling auto-save stops future writes; it does not automatically delete existing session files.

**Tools → Plan what I typed** asks the AI for an ordered plan with dependencies, inputs, outputs, risks and completion checks. Planning does not execute actions or modify files. A plan can be saved as Markdown.

**Tools → Task checklist** is a local workspace for one active task, with title, objective, next action, status and up to 50 manually authored steps. Task context is not included in cloud requests unless the user explicitly enables that option. Checklist notes never authorize actions.

## Security check

The Security check is a read-only local posture review of UFW, AppArmor, Secure Boot, automatic update timer, SSH service, listening TCP sockets and pending package updates. It is advisory; it does not elevate privileges, change settings, install updates or prove the system is free of vulnerabilities.

## Credentials and storage

- ChatGPT OAuth uses PKCE S256, state/nonce checks, loopback callback and JWKS-backed ID-token verification as documented in the integration guide.
- OAuth tokens and personal API keys are stored through Python Keyring backed by the desktop keyring.
- The app refuses to persist credentials if a secure keyring backend is unavailable.
- The ordinary Qt settings file stores preferences such as model selection, not the API key.

Unlock KDE Wallet or configure a Secret Service-compatible keyring before cloud sign-in.

## Privacy

Chat history is not saved automatically unless local Auto-save is enabled. Exports are explicit and support JSON or Markdown. Saved sessions are text-only; attachments must be reattached. Cloud messages and approved attachments are processed by the selected OpenAI service under its applicable terms.

## Troubleshooting

- **Local command unavailable:** type `help`; confirm the intended `paksa-desktop` package is installed.
- **Credential storage fails:** unlock KDE Wallet or configure a Secret Service-compatible keyring.
- **Cloud request fails:** check connectivity, model access, API project billing and key permissions, or ChatGPT plan eligibility.
- **Document content missing:** confirm the format is supported and the PDF has selectable text.
- **Screenshot unavailable:** Wayland portal/compositor support varies; selected-window capture fails closed and does not fall back to full-screen capture.
- **Voice unavailable:** check microphone/output device and cloud service access.

For protocol, OAuth, limits and implementation detail, read [docs/CHATGPT-INTEGRATION.md](https://github.com/paksaitsolutions/Paksa-OS/blob/main/docs/CHATGPT-INTEGRATION.md).

## Reviewing local action history

Use **Action history** in the Paksa AI toolbar to inspect local action events. The viewer shows newest entries first and supports search by action title or ID, event filtering and manual refresh. It is read-only: it cannot replay actions, approve requests or change system state. It reads the active and one rotated audit file and ignores malformed records.

## Local Paksa Guard incident report

Ask Paksa AI **incident report**, **review security incident** or **show security incident report** to build a local chronological review of the current user's Guard alerts. It summarizes the time window, severity totals and repeated titles, then lists the individual observations with any recorded frozen-process count and user decision. The report uses up to 50 events from the personal feed. It does not infer causality, prove compromise, access the privileged event log or control processes.

The report includes conservative rule-based review guidance for recognized alert families such as possible ransomware, remote command sessions, password guessing, account/login-key changes and disabled protections. This guidance is advisory only: verify the event and use Paksa OS Center for any decisions. Paksa AI does not perform containment or modify security settings.

## Guard evidence integrity

Before Paksa AI displays or analyzes Guard alerts, it checks the personal feed's ownership, permissions, file type and size, event schema, increasing event IDs, frozen-process records and decision values. If any event is malformed or inconsistent, it rejects the feed rather than creating a partial report.

This validates structure only. The personal feed is a filtered projection and does not contain the complete global hash chain, so Paksa AI labels cryptographic integrity **NOT VERIFIED**. The privileged Guard `--check-log` verifier is required to verify the global chain. Paksa AI does not access the root log or run privileged verification, and a well-formed alteration to the personal projection cannot be ruled out.

## Scheduled Guard log verification

Paksa Guard checks its event-log links automatically about hourly using a restricted systemd oneshot service. It publishes a root-owned read-only status file for Paksa AI. Ask **review guard integrity** to inspect the latest result. Paksa AI only reads the fixed status file; it does not run privileged commands or change security state. Missing or older-than-26-hours results are shown as unavailable or stale. A mismatch is reported as an integrity warning.

A consistent result checks the internal event hash links and structure only. The final event has no independent trusted checksum in the current format, so a final-record edit or tail truncation cannot be ruled out. When an administrator explicitly configures remote anchoring, the separate offline verifier also checks the stored Ed25519 receipt against the local chain and publishes a root-owned status projection. Paksa AI reads that projection and reports anchored only through the exact signed receipt event, pending when newer events exist, stale when the receipt is old, or mismatch/error/unavailable as appropriate. Paksa AI never receives private keys or invokes the verifier. Remote sender and verifier timers are not enabled by default.
