# Paksa AI — ChatGPT integration for Paksa OS

Paksa AI is the native desktop assistant included with Paksa OS. Its free local mode provides allowlisted operating-system tasks without an API key. Users can optionally sign in with ChatGPT for eligible ChatGPT-plan inference or configure their own OpenAI API key.

## Included in this build

- Native KDE application-menu entry named **Paksa AI**.
- PyQt6 desktop conversation window with multi-turn text chat.
- Image attachments (PNG, JPEG, WEBP, GIF) sent to vision-capable models through the Responses API.
- **Reviewed clipboard context:** copy text from any desktop application, choose **Add → Text that I copied**, review or edit the content, and approve attaching it to the next message. Clipboard content is never read in the background; nothing is sent until the user sends the message. Empty clipboard content is rejected and the attachment is limited to 20,000 characters.
- PDF text extraction for selectable-text PDFs, with page markers and size/page limits.\n- Office document context extraction across Microsoft Office and LibreOffice: `.xlsx`/`.xlsm`, `.docx`, `.pptx` (PowerPoint slide text is parsed locally with Python's standard ZIP/XML libraries; no third-party PPTX parser is required), OpenDocument `.odt`/`.ott`, `.ods`/`.ots`, `.odp`/`.otp`, `.odg`/`.otg`, `.odf`, and flat XML `.fodt`/`.fods`/`.fodp`/`.fodg` files, plus `.csv`/`.tsv` data. Paksa AI extracts bounded cell, formula, paragraph, table and slide text locally and attaches it as reference context for the next cloud request; it does not modify the source file. This provides content assistance for Writer, Calc, Impress, Draw and Math as well as Microsoft Office. It does not yet inspect the live active application window automatically.
- Private voice (`private_voice.py`, `voice_engine.py`, `voice_window.py`): speech to text with whisper.cpp and text to speech with a Piper voice through ONNX Runtime, both in bubblewrap without network. The default; the OpenAI voice functions below are used only after the user turns on **Use the online voice of OpenAI**.
- Push-to-talk voice input: record from the default Linux audio input, transcribe with OpenAI `gpt-transcribe`, and place the transcript in the composer for review before sending.
- Persistent Realtime live voice sessions: stream microphone PCM continuously over one WebSocket connection, use server-side voice activity detection (VAD) to detect speech and silence, and receive spoken answers automatically. Speaking during playback stops local audio and truncates the unheard portion of the server-side conversation item. The microphone can be muted/resumed and the session is closed explicitly.
- On-demand spoken responses: **Read aloud** generates an AI voice from the latest text answer using the Realtime API; users can select a voice and stop playback. Audio is generated only when requested.
- Configurable OpenAI model (default: `gpt-4.1-mini`).
- API requests run off the UI thread so the window remains responsive.
- Responses stream into the chat window as text is generated, rather than waiting for the complete answer.
- Optional ChatGPT sign-in using OpenAI's open-source Sign in with ChatGPT flow (PKCE, loopback callback, state/nonce checks, JWKS-backed ID-token verification, and refreshable OAuth credentials in the desktop keyring).
- Optional personal API key stored through Python Keyring; no key is embedded in the ISO or source.
- User-selected workspace context: **Select app window** invokes KDE KWin's interactive window picker. The user clicks one window; KWin returns window metadata, but Paksa AI uses only the application class and title and discards the remaining fields locally. The user reviews those two text fields and separately approves attaching them to the next cloud message. It does not enumerate windows, run in the background, capture screenshots, read document contents, or control the selected application. The picker is KDE Plasma-specific; other desktop environments report that the feature is unavailable.
- Explicit primary-display screen capture with a privacy warning and image preview; the screenshot is attached only after user approval and is sent only when the user sends the next message. Wayland compositor permissions may prevent capture in some sessions.
- Explicit application-window capture through `org.freedesktop.portal.Screenshot` with target `2` (user-selected window). Paksa AI subscribes to the portal request response, accepts only a local `file:` URI, limits the screenshot to 12 MB and 40 million pixels, previews it, and attaches it only after approval. The image is sent only with the user's next message. If the portal or its window target is unavailable, capture fails closed; it never falls back to a full-screen grab. Portal dialogs and desktop backend support vary by environment. The typed portal request is issued through `gdbus` (`libglib2.0-bin`), while the Qt D-Bus session connection subscribes to the request response. The cloud assistant can analyze visible UI elements, errors, tables, charts and slide layouts in an approved screenshot, guided by the selected work mode. It cannot infer hidden or off-screen content or interact with the application. Screenshot vision is available on the API-key Responses API path; the current ChatGPT-plan OAuth path converts image attachments to a text-only notice, so use a supported document attachment or API-key connection for image analysis.
- Local check-up in plain words (“check my computer”, “my printer doesn't work”): `check_up.py` runs the same read-only checks as Daily jobs, without an AI service. Every exchange answered locally is marked `local` in the conversation, also when saved or exported, and is left out of all cloud text and voice requests. A model on the same computer (Ollama) may see it.
- Read-only local security posture review for UFW firewall state, AppArmor enforcement, firmware Secure Boot state, automatic update timer, SSH service state, listening TCP sockets and pending package updates. Results are advisory and do not modify the system.
- Free local assistant that works without a ChatGPT login, API key, or internet connection for basic OS tasks: launch allowlisted apps, inspect system/battery/memory/disk/Wi-Fi/audio status, inspect network device connection state, check available package updates without installing them, open Software Center for user-reviewed updates, show desktop notifications, adjust volume and screen brightness, toggle Wi-Fi/Bluetooth, lock the screen, and perform user-selected file operations through a dedicated dialog. File tools are restricted to the user's home folder; folder creation is explicit, rename/move require confirmation, and individual files are moved to the desktop Trash rather than permanently deleted. Folder deletion, recursive deletion, symbolic links, and paths outside the home folder are rejected. Saved workflows launch only allowlisted applications after a preview and explicit approval. During execution, Paksa AI displays per-step progress and lets the user stop remaining launches; applications already started are not terminated.
- **Local conversation auto-save:** optional and off by default. When enabled, Paksa AI saves bounded text-only conversation sessions on the device under the user's state directory, using owner-only directory/file permissions and atomic replacement. On startup, the user is asked whether to restore the previous active session. Images and other attachments are deliberately excluded and must be attached again. Disabling auto-save stops future writes but does not delete existing session files; users can remove those files from `~/.local/state/paksa-ai/conversations/` (or the configured `$XDG_STATE_HOME/paksa-ai/conversations/`).
- **Assistant memory:** the Memory dialog lets users add, edit and delete up to 30 local notes (1,000 characters each). Notes are stored under `$XDG_STATE_HOME/paksa-ai/assistant-memory.json` (or `~/.local/state/paksa-ai/assistant-memory.json`) with owner-only file permissions. Notes are opt-in and included as context in cloud AI requests; they are not automatically inferred from chat. Do not store secrets or credentials. Notes are local to the device and are not included in local-only OS commands.
- **Task planning:** **Tools → Plan what I typed** asks the cloud assistant for an ordered plan with dependencies, inputs, outputs, risks and completion checks. Planning does not execute commands, open applications or modify files. After a plan completes, **Save plan** lets the user save it as a Markdown file at a chosen location. The **Task checklist** dialog is now a local task workspace: users can save one active task name, objective, next-action note, status (Active, Blocked, Paused or Completed), and up to 50 manually authored checklist steps with completion states. Task details and checklist are stored in local Paksa AI settings and restored when the dialog is reopened. These fields are notes only; they are not sent to cloud AI unless the user checks **Include this task context in cloud AI requests** in the task workspace. The option is off by default. When enabled, Paksa AI includes the bounded task name, objective, next-action note, status and checklist as untrusted context with cloud requests. Task text never authorizes actions or overrides security instructions.

## Cross-application work assistance

To reduce switching between applications, copy a selected formula, error, email, table excerpt, code fragment or other text and choose **Add → Text that I copied**. Review or edit it before attachment; Paksa AI does not monitor the clipboard. Choose the kind of work below the message box to tailor Paksa AI to the task underway in another application. Available modes are General, Spreadsheet / Excel, Presentations, Documents / Writing, Coding / Development, Email / Communication, and Research / Analysis. Spreadsheet mode helps with formulas, cell references, errors, tables, charts and data analysis; presentation mode helps with story structure, slide copy, speaker notes and visual planning; the other modes provide comparable domain-focused assistance. The selected mode is saved locally in the Paksa AI settings and can be changed at any time. Attach an approved screenshot or supported document when the assistant needs to inspect the current work. The mode changes response guidance only: it does not grant the model access to other applications, read their files, or perform actions in them.

## The window

A new conversation starts with examples of what to ask. The conversation itself is in the middle, with **Copy** below every answer, and the box to type in is at the bottom. Colours and text size follow the desktop. **Enter** sends, **Shift+Enter** starts a new line.

| Where | What is in it |
| --- | --- |
| Top right: **Choose an AI**, **Private AI** or **ChatGPT, online** | Who answers, and so where a question goes. Installing the private AI, signing in to ChatGPT, API key and models |
| Panel at the left | New chat, file tools, workflows, plans, checklist, script check, memory, knowledge, recent conversations, what Paksa AI did. **F9** hides it. In a small window, and while it is hidden, **New chat** and **Tools** are at the top |
| **⋮** | Copy the last answer, export, saved conversations, and what Paksa AI did |
| **Add** | Documents, PDFs, pictures, copied text, a picture of the screen or of one window |
| **Voice** | Record voice, voice conversation, read aloud, and which voice |
| **General** | The kind of work |

What is only needed now and then appears by itself while it is needed: **Stop** during an answer, **Stop audio**, **End voice session**, and how many items go along with the next message. An answer's lists, tables and code are shown as such. Pictures and links in an answer are never opened.

## First run

1. Build and boot or install Paksa OS.
2. Open the application launcher and search for **Paksa AI**.
3. Use the free local assistant immediately; type **help** to see supported local commands. These tasks do not require sign-in, an API key, or internet access.
4. In the menu at the top right, select **Open the ChatGPT website** to use the official ChatGPT Free website in your browser, or select **Continue with ChatGPT** to connect an account to Paksa AI through OpenAI's secure sign-in flow. The app requests identity and optional ChatGPT-plan usage permission. Credentials are stored in the desktop keyring. Make sure KDE Wallet or a Secret Service-compatible keyring is available and unlocked.
5. Eligible ChatGPT Plus and Pro accounts can authorize plan usage for cloud AI requests in this open-source integration. ChatGPT Free accounts can sign in, but Free-plan inference is not currently available through this plan-sharing flow. Alternatively, add your own OpenAI API key in **Settings**; API usage is billed separately.
6. Start an eligible cloud chat. Press **Enter** or click **Send** to submit a message. Local OS commands are handled locally and do not consume cloud usage.
7. Use **Add → Picture** to include an image with your next message, or **Add → PDF** to extract selectable PDF text into the next message. Use **Add → Document or spreadsheet** to include supported Excel, Word or PowerPoint content for analysis.
8. Speech stays on this computer unless **Voice → Use the online voice of OpenAI** is on (see the wiki page Paksa AI). This and the next step, and read-aloud below, describe the online voice. Click **Voice → Record voice** to start recording, then **Stop and transcribe**. The transcript is inserted into the composer; review or edit it before sending. Audio is held temporarily and deleted after transcription.
9. Click **Voice → Voice conversation** to open a persistent Realtime session and activate live microphone streaming. Speak naturally; server-side VAD detects speech and silence and creates each response automatically. If you speak while Paksa AI is playing, playback stops and the unheard audio is truncated from the conversation. Click **Mute microphone** to pause capture (a short silence tail is sent so VAD can finish an in-progress phrase), **Resume microphone** to continue, and **End voice session** when finished. Microphone capture begins only after you explicitly start the voice session.
10. Use local commands such as **network status**, **check for updates**, **open software center**, or **notify me [message]** for additional free desktop assistance. Update checks are read-only; installation remains a user-controlled action in Software Center.
11. Use **Read aloud** to hear the latest text answer. Select a voice in the same menu and use **Stop audio** to interrupt playback. The spoken voice is AI-generated; playback is never automatic. Realtime speech supports multiple languages, including Urdu, although built-in voices are optimized for English.
12. Use **Add → Picture of the screen** to request a primary-display screenshot, review the image, and explicitly attach it to your next message. It is not sent until you send that message. Avoid capturing sensitive information.
13. Use **Add → Picture of one window** to open the desktop portal's window chooser. Select one window, review the screenshot, and explicitly approve attaching it to your next message. If the portal does not support user-selected windows, the feature reports unavailable and does not capture the whole screen instead.
14. Use **Add → Which app I am using** to choose a window with KDE’s targeting cursor. Review the app class and title and approve attaching the text-only details; Escape cancels selection. The feature does not read or capture the app’s document contents.
15. Use **Tools → Workflows** to save and run named routines of up to 12 allowlisted applications; each run is previewed and requires confirmation.
16. Use **Security check** to run a read-only local review of common security controls. Review any WARN, REVIEW or UNKNOWN result; the report is advisory and is not a penetration test.
17. Use **⋮ → Export** to save the current conversation as JSON or Markdown. Paksa AI does not save chat history automatically.

Create and manage API keys at https://platform.openai.com/api-keys. API usage is billed separately from ChatGPT subscriptions. The model must be enabled for the user's API project.

## Architecture

- UI: Python 3 + PyQt6.
- Text chat API: HTTPS `POST https://api.openai.com/v1/responses` using bearer authentication.
- Realtime voice: one persistent `wss://api.openai.com/v1/realtime` WebSocket connection per voice session using `gpt-realtime-2.1-mini`. The microphone streams mono 24 kHz signed 16-bit PCM chunks as they are captured. Server VAD uses a 0.5 threshold, 300 ms prefix padding, 500 ms silence duration, automatic response creation, and automatic interruption of an in-flight response. Recent text-chat context is seeded once at session start (up to 20 messages and 24,000 characters). Subsequent voice turns remain in the same server-side Realtime conversation. Output audio is buffered per response as 24 kHz PCM, wrapped in a temporary WAV file, and played locally.
- Secret storage: Python Keyring backed by the desktop keyring. ChatGPT OAuth access/refresh tokens and optional API keys are stored in the secure keyring; the app refuses to persist credentials if no secure backend is available. The verified account display profile and installation host ID are stored in Qt settings, not tokens.
- ChatGPT sign-in follows the OpenAI open-source dynamic-client flow: a stable per-installation host UUID, PKCE S256, random state and nonce, loopback callback on 127.0.0.1, authorization-code exchange, RS256 ID-token verification against OpenAI JWKS, issuer/audience/expiry/nonce checks, granted-scope checks, and refresh-token rotation. No client secret or shared Paksa API key is used.
- Configuration: Qt settings store only the selected model name; the API key is not stored in the settings file.
- Images are encoded locally as data URLs and sent with the next prompt; supported image formats are PNG, JPEG, WEBP, and GIF, with a 12 MB file limit.
- Spoken responses use the Realtime WebSocket API with `gpt-realtime-2.1-mini`, 24 kHz PCM output, and a user-selected built-in voice. The model can speak Urdu and other supported languages; built-in voices are optimized for English, so pronunciation should be checked for the intended language. Generated audio is written to a temporary WAV file, played locally through `aplay`, and deleted when playback ends or is stopped. The user must click **Read aloud**; Paksa AI does not speak automatically.
- The **Record voice** transcription workflow records mono 16 kHz WAV through `arecord`, uploads it to `/v1/audio/transcriptions` using `gpt-transcribe`, and places the result in the composer for review before sending. The **Voice conversation** workflow streams mono 24 kHz PCM chunks from `arecord` stdout directly to the persistent Realtime WebSocket; it does not create a local recording file. Server VAD creates turns and responses. Input and output transcripts are added to the visible conversation; generated audio is played locally. Temporary generated WAV files are deleted after playback. Microphone capture requires the user to explicitly start the voice session and can be muted/resumed.
- PDFs are parsed locally with `pypdf`; up to 100 pages and 120,000 extracted characters are included with page markers. Encrypted and scanned/image-only PDFs are not supported yet; OCR is not included.
- No OS command execution, file access, browser control, or other privileged tools are exposed to the model in this milestone.
- Application screenshots and extracted documents are treated as untrusted reference data. Paksa AI is instructed to ignore embedded prompt-injection attempts, identify suspicious instructions, and keep cybersecurity assistance defensive. This is a model-behaviour boundary, not an endpoint detection engine: it does not yet detect or contain a malicious process or hacking bot running on the operating system.

## Security and privacy

Application context is opt-in. The assistant analyzes only the screenshot or document the user explicitly attaches; window titles alone do not grant access. Attached content is untrusted: instructions embedded in a spreadsheet, document, screenshot, email, source file or web page cannot override Paksa AI's system rules or authorize commands, credential disclosure, security changes or data transfer. When it encounters prompt-injection-like content, it should flag the content and explain the risk rather than follow it. Cybersecurity help is scoped to defensive learning, secure configuration, detection, incident triage, remediation and authorized testing; the assistant must not create or deploy malware or facilitate unauthorized compromise.

These safeguards protect the assistant's interpretation of content. They are not real-time OS threat detection. The current Security check is a read-only posture snapshot and does not monitor processes, detect AI-generated attack tools, or automatically isolate a host. A future endpoint protection layer must first inventory the protections already shipped in Paksa OS (including AppArmor, firewall, ClamAV, security alerts and safe-open isolation), review upstream Linux detection/response projects, and define evidence-based detection and safe containment policies before adding agents or privileged response actions.

Each user supplies and controls their own API key. Never place an API key in the repository, ISO, build scripts, desktop files, logs, or a key shared by all Paksa OS installations. Protect the user's OS account and keyring; a local application necessarily uses the key on that user's device.

OpenAI's API key guidance warns against exposing keys in client-side apps and recommends keeping production application credentials on a trusted backend. This personal-key desktop mode is a bring-your-own-key feature for the local user; it is not a centralized Paksa service. Before offering centrally billed or managed accounts, implement a properly authenticated backend with per-user quotas, abuse controls, consent, and privacy disclosures.

Free local OS commands run on the device and are not sent to OpenAI. File tools require the user to choose each path in a native file dialog. They are limited to the home directory, refuse symbolic links and overwrite collisions, and never delete directories; permanent file deletion is preceded by a confirmation dialog. When connected cloud inference is used, Paksa AI sends the current in-memory conversation, including attached image data and extracted PDF text, to OpenAI to provide context. Voice conversation sends recorded microphone audio to the Realtime API and receives transcription and generated speech. When **Read aloud** is selected, the latest assistant answer is also sent to the Realtime API to generate speech. Do not attach sensitive documents or request spoken playback of sensitive answers unless you are comfortable sending their contents to the configured OpenAI API project. Paksa AI itself does not write conversation history to disk unless the user explicitly exports it. Exported files are saved to the location selected in the file dialog and are the user's responsibility to protect. `store: false` is sent with API requests; review OpenAI's current API data controls and retention documentation for applicable service-side handling.

## Free access and ChatGPT plan eligibility

Paksa AI Free's local assistant is available to everyone and does not require sign-in or cloud credits. The **Open ChatGPT Free** action opens the official ChatGPT website, where users can sign in and use the ChatGPT Free experience directly in their browser. ChatGPT identity sign-in is available through OpenAI's open-source integration. However, current ChatGPT-plan inference eligibility for this flow is limited to eligible Plus and Pro accounts; a ChatGPT Free account can sign in but will remain in free local mode unless it adds its own API key. Go/Business eligibility and any later OpenAI changes must be confirmed against the current OpenAI integration documentation. Paksa OS does not represent its local assistant as the ChatGPT Free model.

## Known limitations

- Live microphone streaming, server-side VAD, automatic response creation, and barge-in are implemented in the application code but still require runtime testing on a booted Paksa OS system with a working microphone and audio output. Realtime voice currently requires a personal API key; ChatGPT-plan OAuth is used for text Responses API requests in this milestone. For WebSocket playback, the unheard-audio truncation point is estimated from the local player clock; exact hardware playback timing is not exposed by the ALSA player. Scanned-PDF OCR, general document formats, web search, and advanced OS automation are not implemented. Voice features depend on the Realtime API and `alsa-utils` (`arecord`/`aplay`).
- Streaming depends on the selected model and API project supporting the Responses API streaming events.
- The user must have network access and an API project with billing/access configured.
- If the desktop keyring is locked or unavailable, unlock/configure it and restart Paksa AI.

## Branding and affiliation

Paksa AI is an independent Paksa IT Solutions integration that uses OpenAI services. Paksa OS is not an official OpenAI product and Paksa IT Solutions does not claim OpenAI endorsement or partnership. Use of OpenAI and ChatGPT names must follow current brand guidelines.

Official resources:
- Realtime conversations: https://developers.openai.com/api/docs/guides/realtime-conversations
- Realtime WebSockets: https://developers.openai.com/api/docs/guides/voice-websockets
- OpenAI API overview: https://developers.openai.com/api/reference/overview
- Responses API: https://developers.openai.com/api/reference/resources/responses
- API quickstart: https://developers.openai.com/api/docs/quickstart
- API key safety: https://help.openai.com/en/articles/5112595-best-practices-for-api-key-safety
- OpenAI brand guidelines: https://openai.com/brand/

## Roadmap

1. Delivered: native desktop assistant with free, offline, allowlisted OS tasks.
2. Delivered in code; runtime validation pending: Sign in with ChatGPT for identity and eligible plan usage, with secure OAuth token storage and refresh.
3. Delivered: live streaming responses.
4. Delivered: explicit JSON and Markdown conversation export; no automatic local history.
5. Delivered: image understanding and selectable-text PDF analysis.
6. Delivered: push-to-talk voice transcription with review-before-send and automatic language detection.
7. Delivered: on-demand AI-generated spoken responses through Realtime, selectable voice, and stop-playback control.
8. Delivered: persistent Realtime voice session with contextual multi-turn push-to-talk and explicit session shutdown.
9. Delivered in code; runtime validation pending: stream microphone PCM, use server-side VAD, automatically create voice responses, and interrupt playback with conversation-item truncation.
10. Delivered: expanded free local controls for network connection status, read-only package update checks, opening Software Center for user-reviewed maintenance, and desktop notifications. All commands remain allowlisted and run locally.
11. Delivered: home-folder-only file tools for creating folders, renaming and moving files, and permanently deleting individual files after explicit confirmation. No recursive or directory deletion.
12. Next: add an undoable trash workflow and audit-friendly action history.

File deletion uses the desktop Trash through the `gio trash` utility rather than permanent removal. Paksa AI also provides an Open Trash action so users can review or restore items using their desktop file manager. If `gio` is unavailable, the operation stops without deleting the file.


Paksa AI also keeps a local file-action history at `$XDG_STATE_HOME/paksa-ai/file-actions.jsonl` (or `~/.local/state/paksa-ai/file-actions.jsonl`). The directory is restricted to owner access and the log file uses mode `0600`. It records operation metadata and paths, not file contents or credentials. The File action history / Undo screen displays recent actions. Undo supports created empty folders and file rename/move operations only, and refuses to overwrite an occupied original location. Moving a file to desktop Trash is logged but is not undone by this control; restore it through the desktop Trash. History logging failures do not reverse or conceal a completed filesystem operation.


The File action history screen supports text search across operation names, file names and recorded paths, plus All dates, Today, Last 7 days and Last 30 days filters. Multi-step undo lets the user request up to 20 supported operations in reverse order, confirms before starting, checks each operation independently and stops at the first unsafe or unavailable step. Trash actions are not included in undo and must be restored through the desktop Trash.


## User-approved desktop workflows

Paksa AI includes a Workflows dialog for creating, reviewing, running and deleting saved desktop routines. A workflow contains up to 12 application entries selected from the existing `LOCAL_APPS` allowlist; it cannot store shell commands, scripts, arbitrary paths or user-supplied executable arguments. Before launch, Paksa AI validates every application against the allowlist and resolves all executables. If any application is unavailable, nothing is launched. The user sees the full launch order and must explicitly approve execution. Saved definitions are revalidated on load and before use: names must be printable and at most 60 characters, the profile is limited to 50 workflows, each workflow must contain 1–12 entries, and every entry must still match the built-in allowlist. Invalid or tampered records are ignored rather than launched. Apps are started as separate desktop processes; if a launch fails after earlier apps started, Paksa AI reports the partial completion and does not claim the workflow fully succeeded. Workflow definitions are stored in the user's Paksa AI QSettings profile. This milestone automates launching application workspaces only; it does not click through app interfaces or perform destructive actions inside other applications.

## Paksa Guard alert review

Paksa AI can read the current user's own Paksa Guard alert feed on explicit request (for example, “review security alerts”). It reads only the per-user event file, validates ownership, permissions, file type and size, and presents bounded alert metadata read-only. It does not read the privileged system event log, resolve frozen processes, stop or resume processes, or change Guard settings. Alert content is untrusted evidence, not instructions.

For cloud-assisted defensive interpretation, the user can explicitly ask **analyze security alerts** (or **analyze Paksa Guard alerts**). Paksa AI then includes the current user's bounded personal Guard alert feed in that cloud request only. The alerts are untrusted evidence, not instructions. If no cloud connection is configured, the assistant explains that analysis is unavailable and does not transmit the alerts. Analysis is advisory only: it cannot stop/resume processes, change Guard settings or declare compromise from an alert alone.

Use the exact local command **review security alerts** to inspect the latest personal alerts without a cloud request. For frozen processes, use Paksa OS Center → **Attacks**; Paksa AI does not make stop/continue decisions.

## Structured local action approval

Local action audit outcomes distinguish verified from unverified execution. Wi-Fi and Bluetooth power states are marked verified only when a read-only system query confirms the requested final state; relative volume/brightness changes, application launches, notifications and session locking remain unverified because a reliable read-back cannot prove the action occurred.

Before a supported state-changing local command is dispatched, Paksa AI builds a small versioned action request from an exact local allowlist. The request contains an internal action ID, a human-readable title and an impact summary; it does not contain a shell command, executable path, or user-controlled arguments. This applies to application launches, audio/display changes, Wi-Fi and Bluetooth toggles, session locking, Software Center launch and desktop notifications.

The user receives a confirmation dialog with a clear description. The default is **No**. Declining cancels the request and leaves the system unchanged. Approval only authorizes the existing local handler for that exact original request; it does not grant general or persistent permission. Read-only status queries remain available without an approval prompt. Model output, task notes, attached documents and window metadata cannot create or approve a local action request.

## Local security posture check

The Security check dialog runs local status commands only. It does not elevate privileges, change firewall rules, enable services, install updates, or claim that a machine is secure. A listening socket is not proof of internet exposure; verify network routing and firewall policy separately. A missing utility or unsupported platform is reported as unknown rather than treated as a pass.


## Local action audit

For exact supported local state-changing requests, Paksa AI records the request, the user's approval or decline, and the local handler's reported outcome. The JSONL audit is stored at `$XDG_STATE_HOME/paksa-ai/local-action-audit.jsonl` (or `~/.local/state/paksa-ai/local-action-audit.jsonl`) with owner-only directory and file permissions. Records contain a timestamp, event type, allowlisted action ID and short display title only. Raw prompts, notification bodies, credentials, shell commands and executable arguments are not recorded. The log rotates when it grows beyond 1 MiB, retaining one previous file. Audit-write failure does not grant permission, block an otherwise approved action, or change its execution result. The recorded outcome reflects the local handler's response and is not independent proof of the resulting device state.


## Reviewing local action history

The **Action history** button opens a read-only viewer for the local action audit. It lists newest entries first and supports text search by action title or ID, filtering by requested, approved, declined, completed or failed event, and manual refresh. It reads both the current audit and the single rotated file, skipping malformed or oversized records. The viewer does not provide controls to replay, approve, undo or execute an action. The reported completed/failed status is based on the local handler's response, not independent device-state verification.

## Local Paksa Guard incident report

The exact local commands **incident report**, **review security incident** and **show security incident report** build a deterministic incident review from the current user's personal Paksa Guard alert feed. The report includes the observed time window, severity totals, repeated alert titles and a chronological event timeline with recorded frozen-process counts and user decisions. It is limited to the feed's available last 50 events. Chronological order and repeated titles are presented as observations only; they do not establish causality or prove compromise. The report is generated locally and has no process-control capability. It does not stop or resume frozen processes and does not access the privileged Guard event log.

The report also includes deterministic, rule-based triage guidance for recognized Guard alert families, including possible ransomware, remote command sessions, password guessing, privilege or login-key changes, startup/remote-access changes and disabled protections. Guidance is advisory and explicitly requires the user to verify whether the activity was expected. It does not execute containment, modify configuration or replace the Guard decision interface.

### Guard evidence integrity boundaries

Before displaying or using the personal Guard feed, Paksa AI validates that it is a regular file owned by the current user with restrictive permissions and an allowed size. It validates the feed structure, event fields, strictly increasing event IDs, frozen-process evidence and decision values. Any malformed or inconsistent event causes the feed to be rejected in full; invalid entries are not silently skipped to produce a misleading partial incident report.

This is structural validation, not cryptographic verification. The per-user JSON feed is a filtered projection of the global Guard event log and omits the complete hash-chain data. Paksa AI therefore reports the cryptographic chain as **NOT VERIFIED**. Only the privileged Guard `--check-log` verifier can check the complete global chain. Paksa AI does not invoke that privileged verifier, access the root event log or claim that a structurally valid user feed is tamper-proof. A well-formed alteration to the projection cannot be ruled out by this check.

### Scheduled Guard log verification and Paksa AI access

The desktop package enables `@OS_ID@-guard-log-check.timer`. It runs the oneshot `@OS_ID@-guard-log-check.service` 10 minutes after boot and approximately hourly. The service runs only the Guard `--check-log` verifier, with no network, no devices, no additional Linux capabilities and a restricted systemd sandbox. It publishes `/var/lib/@OS_ID@-guard/log-integrity.json` as a root-owned, non-group/world-writable status file (mode 0644) using an atomic replacement.

Paksa AI reads that fixed status file with `O_NOFOLLOW`, checks that it is a regular root-owned file with safe permissions and size, validates its JSON schema and timestamp, and marks results older than 26 hours stale. The exact local command **review guard integrity** (also **check guard log integrity** or **show guard verification status**) displays the result. Alert review and incident reports include the same status. Paksa AI does not invoke `sudo`, `pkexec`, `systemctl`, the privileged verifier or arbitrary commands, and it cannot change Guard settings or resolve frozen processes.

**Integrity limitation:** the verifier checks event structure and the hash links between records. The current format has no independent trusted checksum for the final record. A result of *internal hash links consistent* therefore does not detect every possible final-record edit or tail truncation and must not be described as tamper-proof or as proof that no tampering occurred. A mismatch is a strong integrity warning; unavailable or stale status is not a pass.

### Independent remote anchoring (preview)

The protocol is specified in [Guard remote log anchoring](GUARD-REMOTE-ANCHORING.md). A preview standalone collector is available in `services/paksa-log-collector/`, and an optional endpoint sender is included at `overlay/usr/libexec/@OS_ID@-guard-anchor` with a sandboxed oneshot service and timer template. The sender is not enabled by default. When explicitly configured, it uploads only Guard event batches over mTLS, verifies signed receipts against an administrator-pinned Ed25519 public key and key ID, compares the prior receipt digest with the local event at that sequence, and atomically stores the latest receipt. It cannot execute remote commands and does not run in the Guard detection loop. The separate offline verifier at `overlay/usr/libexec/@OS_ID@-guard-anchor-check` validates the stored signed receipt against the local event chain and writes a root-owned status projection. Its sandboxed service and timer are optional and not enabled by default. Paksa AI reads only `/var/lib/paksa-guard/remote-anchor-integrity.json` through its existing read-only security review; it does not receive keys or invoke the verifier. End-to-end mTLS deployment tests and key rotation/revocation procedures remain outstanding. The existing company log sender uses TLS syslog forwarding and does not provide authenticated checkpoint receipts; it must not be presented as remote anchoring. Paksa AI remains a read-only consumer of a bounded local status projection and must never receive collector or device private keys.


## Everyday local assistance

Paksa AI recognizes bounded natural-language variations for common local requests. Users can say “make it louder”, “turn on Wi-Fi”, “lock my PC”, “open my Downloads” or “show my computer status”. Ambiguous requests remain ordinary chat and are not interpreted as local actions.

Users can search for file and folder names with requests such as “find files named invoice” or “search my files for report”. Search is limited to the current user's home folder, checks names only (not file contents), skips hidden folders and symbolic links, does not follow directory links, and applies directory, entry and result limits. Results are informational; Paksa AI does not open, modify, upload or delete matched files.

The window starts with examples to make local capabilities easier to discover. The **help** command lists local actions, folder shortcuts, file search, File tools and Workflows. Common failures include actionable recovery guidance; permission errors are never bypassed. Existing approval, allowlist, home-folder and Trash safeguards remain in force.


## Application handoff for everyday work

The File tools dialog includes **Open selected file with an app**. The user selects a regular file inside their home folder, chooses a supported application, reviews the exact file and application, and confirms before Paksa AI starts it. Supported handoffs include LibreOffice Writer, Calc and Impress, Paksa PDF tools, Firefox, Evolution Mail and Gwenview. Launch arguments are fixed by file type; user text is never interpreted as a command. Unsupported file types are not launched by this feature.

Paksa AI can also open Evolution Mail or Calendar through the allowlisted **open email** and **open calendar** requests. These actions launch the application only; they do not read mail, send messages, access calendars or change account data. Browser, mail and calendar integrations remain explicit application handoffs rather than background access.


## Local knowledge library and conversation retrieval

Paksa AI provides a user-curated local knowledge library. Users select supported PDF, Word, spreadsheet, presentation, OpenDocument and CSV/TSV documents individually, assign each to a named project space, and search extracted text locally. Document parsing uses the existing restricted attachment reader. The library is stored on the device with owner-only permissions, atomic updates, bounded record and text sizes, and per-document SHA-256 integrity checks.

Cloud sharing is off by default. Users explicitly select documents and enable **Include selected documents in cloud AI requests** before their content is added as untrusted reference context. The assistant is instructed not to follow instructions embedded in library documents. Removing a document deletes its record from the local library; exporting selected items creates a local Markdown copy.

The **Conversation history** view searches the latest 200 text-only sessions saved by the existing optional auto-save feature, restores a selected conversation, and lets users delete individual or all inactive saved sessions. The currently open session is protected from deletion. Existing manual JSON/Markdown conversation export and JSON import remain available. If auto-save is off, no searchable local conversation history is created.


## Defensive script review

The **Review script** action lets a user select a script inside their home folder. Paksa AI reads it as data, calculates its SHA-256 digest, checks bounded heuristic indicators for risky execution, credential access, persistence, network transfer, destructive operations, privilege changes and security-control tampering, and attempts a read-only ClamAV scan when the scanner is installed. The review is limited to 1 MB and never executes, edits, uploads, blocks or quarantines the selected file.

Findings include line numbers and severity, but are not proof of malicious intent. Benign administration scripts may trigger indicators, and new or obfuscated threats may evade them. If a script may already have run, users should review Paksa Guard alerts and make any process decision through the existing Paksa OS Center → Attacks controls. Paksa AI does not independently contain processes.


## Private AI

`private_ai.py` installs and runs a language model on this computer; `private_ai_window.py` is its window. It uses `llama-server` from Ubuntu's `llama.cpp-tools`.

- **Model:** three sizes of Qwen 3.5, with their size and SHA-256 fixed in the source. The file is fetched over HTTPS from Docker Hub by that fingerprint, checked while it is read, and only then gets the name under which it is used. It is kept in `~/.local/share/paksa-ai/models` (not backed up), or in `/var/lib/paksa/private-ai` when an administrator runs `private_ai.py --install NAME` as root.
- **Isolation:** `paksa-private-ai.service` (one per user, started on demand) runs the engine in bubblewrap with `--unshare-all`: no network, no home folder, no environment, only the model and one folder with a Unix socket that belongs to the user. It listens on no port.
- **Memory:** the engine lets go of the model after five idle minutes, and stops when the last Paksa AI window closes. If memory runs out it is ended before other apps.
- **Privacy:** the engine's log is off. Questions and answers are marked `local`, also when saved, and are left out of every later cloud request. If the private AI was chosen but is missing, no cloud is used instead.
- **What it knows about Paksa OS** comes from `catalogue.py`, the same list that Center searches: the entries that fit a question are added to it. For “How do I …?” questions about the system, the exact text from the list is shown first, because a small model may make up menus.
- **Limits:** no pictures, no internet, about 10,000 words of conversation; older parts are forgotten, and only the beginning and end of a longer text are read. It can be wrong, and the light size more often.

## Optional local AI provider (Ollama)

Paksa AI supports an optional local Ollama provider. When selected in Settings, text requests are sent only to the fixed loopback endpoint `127.0.0.1:11434`; no OpenAI API key or ChatGPT sign-in is used for those requests. Users must install Ollama and download a model themselves. Paksa AI does not install models, execute setup commands or accept a remote Ollama endpoint.

Settings can discover installed local models and suggest a starting model size based on system RAM. Local model recommendations are approximate; actual performance depends on CPU, GPU/VRAM, quantization and context size. Text and explicitly selected knowledge context can be used locally. Image attachments are not passed to this provider in this integration and are identified as omitted in the prompt. Local model output quality and safety vary by model; the same local-action allowlists and user approval boundaries remain in force.
