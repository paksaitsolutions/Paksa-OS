# Paksa AI — ChatGPT integration for Paksa OS

Paksa AI is the native desktop assistant included with Paksa OS. It uses the official OpenAI Responses API and requires each user to configure their own API key.

## Included in this build

- Native KDE application-menu entry named **Paksa AI**.
- PyQt6 desktop conversation window with multi-turn text chat.
- Configurable OpenAI model (default: `gpt-4.1-mini`).
- API requests run off the UI thread so the window remains responsive.
- Responses stream into the chat window as text is generated, rather than waiting for the complete answer.
- Personal API key stored through Python Keyring in the desktop's secure keyring; no key is embedded in the ISO or source.
- Conversations remain in application memory only and are not saved automatically. Users can explicitly export a conversation as JSON or Markdown. API requests set `store: false`.

## First run

1. Build and boot or install Paksa OS.
2. Open the application launcher and search for **Paksa AI**.
3. Open **Settings**, enter your personal OpenAI API key, and save it.
4. Make sure KDE Wallet or a Secret Service-compatible desktop keyring is available and unlocked.
5. Start chatting. Press **Ctrl+Enter** or click **Send** to submit a message.
6. Use **Export chat** to save the current conversation as JSON or Markdown. Paksa AI does not save chat history automatically.

Create and manage API keys at https://platform.openai.com/api-keys. API usage is billed separately from ChatGPT subscriptions. The model must be enabled for the user's API project.

## Architecture

- UI: Python 3 + PyQt6.
- API: HTTPS `POST https://api.openai.com/v1/responses` using bearer authentication.
- Secret storage: Python Keyring backed by the desktop keyring. The app refuses to save or use a key if no secure keyring backend is available.
- Configuration: Qt settings store only the selected model name; the API key is not stored in the settings file.
- No OS command execution, file access, browser control, or other privileged tools are exposed to the model in this milestone.

## Security and privacy

Each user supplies and controls their own API key. Never place an API key in the repository, ISO, build scripts, desktop files, logs, or a key shared by all Paksa OS installations. Protect the user's OS account and keyring; a local application necessarily uses the key on that user's device.

OpenAI's API key guidance warns against exposing keys in client-side apps and recommends keeping production application credentials on a trusted backend. This personal-key desktop mode is a bring-your-own-key feature for the local user; it is not a centralized Paksa service. Before offering centrally billed or managed accounts, implement a properly authenticated backend with per-user quotas, abuse controls, consent, and privacy disclosures.

Paksa AI sends the current in-memory conversation to OpenAI to provide context. Paksa AI itself does not write conversation history to disk unless the user explicitly exports it. Exported files are saved to the location selected in the file dialog and are the user's responsibility to protect. `store: false` is sent with API requests; review OpenAI's current API data controls and retention documentation for applicable service-side handling.

## Known limitations

- Text chat only; voice, image/file attachments, web search, and OS actions are not implemented yet.
- Streaming depends on the selected model and API project supporting the Responses API streaming events.
- The user must have network access and an API project with billing/access configured.
- If the desktop keyring is locked or unavailable, unlock/configure it and restart Paksa AI.

## Branding and affiliation

Paksa AI is an independent Paksa IT Solutions integration that uses OpenAI services. Paksa OS is not an official OpenAI product and Paksa IT Solutions does not claim OpenAI endorsement or partnership. Use of OpenAI and ChatGPT names must follow current brand guidelines.

Official resources:
- OpenAI API overview: https://developers.openai.com/api/reference/overview
- Responses API: https://developers.openai.com/api/reference/resources/responses
- API quickstart: https://developers.openai.com/api/docs/quickstart
- API key safety: https://help.openai.com/en/articles/5112595-best-practices-for-api-key-safety
- OpenAI brand guidelines: https://openai.com/brand/

## Roadmap

1. Delivered: native desktop text assistant using per-user API credentials.
2. Delivered: live streaming responses.
3. Delivered: explicit JSON and Markdown conversation export; no automatic local history.
4. Next: image/file understanding and voice, with explicit privacy controls.
5. Later: permission-gated OS actions with confirmation dialogs, allowlists, and audit logs. No arbitrary shell access.