# Paksa AI

Paksa AI is the native desktop assistant included with Paksa OS. It is implemented as a Python 3 / PyQt6 application and combines a local, allowlisted OS-help mode with optional OpenAI cloud features.

Paksa AI is an independent Paksa IT Solutions integration, not an official OpenAI product or partnership.

## Local assistance

Basic desktop help works without an API key, ChatGPT account, or internet connection. Documented local capabilities include:

- Launch allowlisted applications.
- Inspect battery, memory, disk, Wi-Fi, audio, and network-device status.
- Check available system package updates without installing them.
- Open Software Center for user-reviewed software changes.
- Show desktop notifications.
- Adjust volume and display brightness.
- Toggle Wi-Fi and Bluetooth.
- Lock the screen.
- Perform selected file operations through a dedicated dialog.
- Save desktop workflows consisting of approved application launches.

Local commands are handled on-device and do not require cloud inference. Type `help` in the assistant to view commands supported by the installed version.

## File tools and action history

File operations are deliberately constrained:

- User-selected file operations are restricted to the home folder.
- Folder creation is explicit.
- Rename and move operations require confirmation.
- Individual files are moved to desktop Trash rather than permanently deleted.
- Folder deletion, recursive deletion, symbolic links, and paths outside the home folder are rejected.
- A local action history supports search and date filtering.
- Guarded multi-step undo is available for supported folder creation, rename and move operations. Trash actions must be restored through desktop Trash.

Always read the confirmation prompt and inspect the destination before approving an operation.

## Memory

The Memory dialog allows users to add, edit, and delete up to 30 local notes, each up to 1,000 characters.

- Notes are explicitly user-managed; the assistant does not automatically infer or save them.
- Notes are stored under `$XDG_STATE_HOME/paksa-ai/assistant-memory.json`, or `~/.local/state/paksa-ai/assistant-memory.json`.
- Owner-only permissions are applied to the memory directory and file.
- Saved notes are included as context in cloud AI requests.
- Notes are not included in local-only OS commands.
- Do not save passwords, API keys, financial credentials, or other secrets.

Deleting a note removes it from the local store; it does not delete information already sent to an external service.

## Task planning and checklist

**Plan task** requests a structured cloud plan with ordered steps, dependencies, inputs, outputs, risks and completion checks. Planning does not execute commands, open apps or modify files. A completed plan can be saved as Markdown to a user-selected location.

The Task checklist is a local task workspace for one active task name, objective, next-action note, status (Active, Blocked, Paused or Completed), and up to 50 manually authored steps with completion states. Task details are stored in local Paksa AI settings and reappear when the dialog is reopened. They are sent to cloud AI only when the user explicitly checks **Include this task context in cloud AI requests** in the workspace; this option is off by default. Shared task notes are treated as untrusted context, not commands or permission grants.

## Work modes

Choose a mode to guide responses for different kinds of work:

- General
- Spreadsheet / Excel
- Presentations
- Documents / Writing
- Coding / Development
- Email / Communication
- Research / Analysis

The mode is stored in local Paksa AI settings. It changes response guidance; it does **not** grant background access to other applications, automatically inspect open documents, or execute actions inside Excel, PowerPoint, Word, browsers or other programs. Attach an approved screenshot or supported document when context is needed.

Paksa AI is designed for cross-application assistance: helping users reason about, create, troubleshoot and improve work across desktop applications. The current implementation provides contextual work modes and user-approved attachments rather than unrestricted application control.

## Cloud access options

### ChatGPT website

**Open ChatGPT Free** opens ChatGPT Free in the browser. This is separate from the native assistant's cloud API workflow.

### Sign in with ChatGPT

**Continue with ChatGPT** uses OpenAI's sign-in flow. The repository integration guide describes PKCE S256, state and nonce checks, a loopback callback, JWKS-backed ID-token verification and refreshable OAuth credentials stored in the desktop keyring.

The integration guide states eligible ChatGPT Plus and Pro accounts can authorize plan usage for cloud requests. A ChatGPT Free account can sign in, but Free-plan inference is not currently available through this plan-sharing flow. Eligibility and product behavior can change; check current sign-in consent and OpenAI guidance.

Credentials require a secure desktop keyring. The application refuses to persist credentials when no secure keyring backend is available.

### Personal OpenAI API key

Alternatively, add your own OpenAI API key in Paksa AI Settings. API usage is billed separately from ChatGPT subscriptions. The key is stored through Python Keyring, not ordinary Qt settings or the repository.

Never share API keys or commit them to source control.

## Cloud capabilities

The checked-in integration guide describes multi-turn text chat through the Responses API, streaming text, image attachments, selectable-text PDF extraction, Office document context extraction, push-to-talk transcription, persistent Realtime voice, on-demand spoken answers, user-approved primary-display screenshots, and explicit conversation export to JSON or Markdown.

Supported Office formats are `.xlsx`, `.xlsm`, `.docx`, and `.pptx`. The source documents are not modified. Scanned/image-only PDF pages may not yield selectable text.

Attachments are sent with the relevant user-submitted message. Screenshot capture shows a preview and requires approval. Chat history is not automatically saved.

## Voice

- **Record voice** records from the default input, transcribes audio, and places the transcript in the composer for review before sending.
- **Voice conversation** starts a persistent Realtime session after explicit user action. Microphone audio is streamed while the session is active; the user can mute/resume or end it.
- **Read aloud** generates speech for the latest answer only when requested. Playback can be stopped.

Microphone capture does not begin until the user starts the relevant workflow. Consider people nearby before activating voice features.

## Local action approval

Paksa AI creates a bounded, versioned preview for exact supported local state-changing requests. The preview names the action and explains its effect; it never carries an executable command or arbitrary arguments. The confirmation dialog defaults to No. Declining means no action is dispatched. Approval applies only to the exact request currently shown and does not create standing permission. Read-only status checks do not require confirmation.

## User-approved workflows

Workflows can contain up to 12 applications selected from the built-in allowlist. The app previews the launch order and asks for confirmation. It validates all applications before launching any of them. Workflows cannot store arbitrary shell commands, scripts, arbitrary paths, or free-form executable arguments. The current implementation launches applications; it does not automate clicks or perform operations inside those applications.


Stored workflow data is revalidated on load and before use. Only printable names up to 60 characters, up to 50 workflows, and 1–12 allowlisted application IDs per workflow are accepted; malformed or tampered records are ignored.
## Security check

Paksa AI's Security check is a read-only local posture review of UFW firewall state, AppArmor enforcement, Secure Boot state, automatic update timer state, SSH service state, listening TCP sockets and pending package updates.

The report is advisory. It does not elevate privileges, change settings, install updates or prove that a machine is free of vulnerabilities. A listening socket is not by itself proof that a service is reachable from the internet.

## Local conversation auto-save

Local conversation auto-save is optional and disabled by default. When enabled, Paksa AI stores bounded text-only conversation sessions on the device under the user's state directory. The conversation directory and session files use owner-only permissions, and updates use atomic file replacement. At startup, Paksa AI asks before restoring the previous active session. Image and file attachments are not saved and must be attached again. Turning auto-save off stops future writes but leaves existing session files in place; remove them manually from `~/.local/state/paksa-ai/conversations/` or the equivalent `$XDG_STATE_HOME` location if you want to delete them.

## Export and privacy

Chat export is explicit and supports JSON or Markdown. Paksa AI does not automatically save chat history. Memory notes and desktop settings are local, but content attached or entered into cloud requests is processed by the selected OpenAI service under the applicable account and service terms.

Do not use assistant memory as a password manager. Do not attach secrets, private keys, API tokens, or information you are not authorized to share.

## Troubleshooting Paksa AI

- **Local commands unavailable:** type `help` and check that the intended `paksa-desktop` package is installed.
- **Sign-in/key errors:** unlock KDE Wallet or configure a Secret Service-compatible keyring, then restart Paksa AI.
- **Cloud requests fail:** verify internet access, model availability, account eligibility, API project billing and key permissions.
- **Voice capture fails:** check the audio input and microphone permissions.
- **Screen capture unavailable:** Wayland compositor permissions can restrict capture.
- **No document text extracted:** confirm supported type and, for PDFs, selectable text.

For implementation details, see the [full integration guide](https://github.com/paksaitsolutions/Paksa-OS/blob/main/docs/CHATGPT-INTEGRATION.md).

## Local action audit

For supported local state-changing requests, Paksa AI writes a minimal local audit trail for requested, approved, declined, completed and failed outcomes. It stores only timestamp, event type, allowlisted action ID and short title; it does not store raw prompts, notification text, credentials, shell commands or executable arguments. The JSONL file is kept in the user's Paksa AI state directory with owner-only permissions and rotates at 1 MiB. A recorded completion reflects the local handler's response, not independent verification of device state.
