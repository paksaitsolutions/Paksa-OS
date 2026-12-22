# Paksa AI — ChatGPT integration for Paksa OS

Paksa AI is the native desktop assistant included with Paksa OS. It uses the official OpenAI Responses API and requires each user to configure their own API key.

## Included in this build

- Native KDE application-menu entry named **Paksa AI**.
- PyQt6 desktop conversation window with multi-turn text chat.
- Image attachments (PNG, JPEG, WEBP, GIF) sent to vision-capable models through the Responses API.
- PDF text extraction for selectable-text PDFs, with page markers and size/page limits.
- Push-to-talk voice input: record from the default Linux audio input, transcribe with OpenAI `gpt-transcribe`, and place the transcript in the composer for review before sending.
- Persistent Realtime live voice sessions: stream microphone PCM continuously over one WebSocket connection, use server-side voice activity detection (VAD) to detect speech and silence, and receive spoken answers automatically. Speaking during playback stops local audio and truncates the unheard portion of the server-side conversation item. The microphone can be muted/resumed and the session is closed explicitly.
- On-demand spoken responses: **Read aloud** generates an AI voice from the latest text answer using the Realtime API; users can select a voice and stop playback. Audio is generated only when requested.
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
6. Use **Attach image** to include an image with your next message, or **Attach PDF** to extract selectable PDF text into the next message.
7. Click **Record voice** to start recording, then **Stop & transcribe**. The transcript is inserted into the composer; review or edit it before sending. Audio is held temporarily and deleted after transcription.
8. Click **Voice conversation** to open a persistent Realtime session and activate live microphone streaming. Speak naturally; server-side VAD detects speech and silence and creates each response automatically. If you speak while Paksa AI is playing, playback stops and the unheard audio is truncated from the conversation. Click **Mute microphone** to pause capture (a short silence tail is sent so VAD can finish an in-progress phrase), **Resume microphone** to continue, and **End voice session** when finished. Microphone capture begins only after you explicitly start the voice session.
9. Use **Read aloud** to hear the latest text answer. Select a voice beside the button and use **Stop audio** to interrupt playback. The spoken voice is AI-generated; playback is never automatic. Realtime speech supports multiple languages, including Urdu, although built-in voices are optimized for English.
10. Use **Export chat** to save the current conversation as JSON or Markdown. Paksa AI does not save chat history automatically.

Create and manage API keys at https://platform.openai.com/api-keys. API usage is billed separately from ChatGPT subscriptions. The model must be enabled for the user's API project.

## Architecture

- UI: Python 3 + PyQt6.
- Text chat API: HTTPS `POST https://api.openai.com/v1/responses` using bearer authentication.
- Realtime voice: one persistent `wss://api.openai.com/v1/realtime` WebSocket connection per voice session using `gpt-realtime-2.1-mini`. The microphone streams mono 24 kHz signed 16-bit PCM chunks as they are captured. Server VAD uses a 0.5 threshold, 300 ms prefix padding, 500 ms silence duration, automatic response creation, and automatic interruption of an in-flight response. Recent text-chat context is seeded once at session start (up to 20 messages and 24,000 characters). Subsequent voice turns remain in the same server-side Realtime conversation. Output audio is buffered per response as 24 kHz PCM, wrapped in a temporary WAV file, and played locally.
- Secret storage: Python Keyring backed by the desktop keyring. The app refuses to save or use a key if no secure keyring backend is available.
- Configuration: Qt settings store only the selected model name; the API key is not stored in the settings file.
- Images are encoded locally as data URLs and sent with the next prompt; supported image formats are PNG, JPEG, WEBP, and GIF, with a 12 MB file limit.
- Spoken responses use the Realtime WebSocket API with `gpt-realtime-2.1-mini`, 24 kHz PCM output, and a user-selected built-in voice. The model can speak Urdu and other supported languages; built-in voices are optimized for English, so pronunciation should be checked for the intended language. Generated audio is written to a temporary WAV file, played locally through `aplay`, and deleted when playback ends or is stopped. The user must click **Read aloud**; Paksa AI does not speak automatically.
- The **Record voice** transcription workflow records mono 16 kHz WAV through `arecord`, uploads it to `/v1/audio/transcriptions` using `gpt-transcribe`, and places the result in the composer for review before sending. The **Voice conversation** workflow streams mono 24 kHz PCM chunks from `arecord` stdout directly to the persistent Realtime WebSocket; it does not create a local recording file. Server VAD creates turns and responses. Input and output transcripts are added to the visible conversation; generated audio is played locally. Temporary generated WAV files are deleted after playback. Microphone capture requires the user to explicitly start the voice session and can be muted/resumed.
- PDFs are parsed locally with `pypdf`; up to 100 pages and 120,000 extracted characters are included with page markers. Encrypted and scanned/image-only PDFs are not supported yet; OCR is not included.
- No OS command execution, file access, browser control, or other privileged tools are exposed to the model in this milestone.

## Security and privacy

Each user supplies and controls their own API key. Never place an API key in the repository, ISO, build scripts, desktop files, logs, or a key shared by all Paksa OS installations. Protect the user's OS account and keyring; a local application necessarily uses the key on that user's device.

OpenAI's API key guidance warns against exposing keys in client-side apps and recommends keeping production application credentials on a trusted backend. This personal-key desktop mode is a bring-your-own-key feature for the local user; it is not a centralized Paksa service. Before offering centrally billed or managed accounts, implement a properly authenticated backend with per-user quotas, abuse controls, consent, and privacy disclosures.

Paksa AI sends the current in-memory conversation, including attached image data and extracted PDF text, to OpenAI to provide context. Voice conversation sends recorded microphone audio to the Realtime API and receives transcription and generated speech. When **Read aloud** is selected, the latest assistant answer is also sent to the Realtime API to generate speech. Do not attach sensitive documents or request spoken playback of sensitive answers unless you are comfortable sending their contents to the configured OpenAI API project. Paksa AI itself does not write conversation history to disk unless the user explicitly exports it. Exported files are saved to the location selected in the file dialog and are the user's responsibility to protect. `store: false` is sent with API requests; review OpenAI's current API data controls and retention documentation for applicable service-side handling.

## Known limitations

- Live microphone streaming, server-side VAD, automatic response creation, and barge-in are implemented in the application code but still require runtime testing on a booted Paksa OS system with a working microphone and audio output. For WebSocket playback, the unheard-audio truncation point is estimated from the local player clock; exact hardware playback timing is not exposed by the ALSA player. Scanned-PDF OCR, general document formats, web search, and OS actions are also not implemented. Voice features depend on the Realtime API and `alsa-utils` (`arecord`/`aplay`).
- Streaming depends on the selected model and API project supporting the Responses API streaming events.
- The user must have network access and an API project with billing/access configured.
- If the desktop keyring is locked or unavailable, unlock/configure it and restart Paksa AI.

## Branding and affiliation

Paksa AI is an independent Paksa IT Solutions integration that uses OpenAI services. Paksa OS is not an official OpenAI product and Paksa IT Solutions does not claim OpenAI endorsement or partnership. Use of OpenAI and ChatGPT names must follow current brand guidelines.

Official resources:
- Realtime conversations: https://developers.openai.com/api/docs/guides/realtime-conversations\n- Realtime WebSockets: https://developers.openai.com/api/docs/guides/voice-websockets\n- OpenAI API overview: https://developers.openai.com/api/reference/overview
- Responses API: https://developers.openai.com/api/reference/resources/responses
- API quickstart: https://developers.openai.com/api/docs/quickstart
- API key safety: https://help.openai.com/en/articles/5112595-best-practices-for-api-key-safety
- OpenAI brand guidelines: https://openai.com/brand/

## Roadmap

1. Delivered: native desktop text assistant using per-user API credentials.
2. Delivered: live streaming responses.
3. Delivered: explicit JSON and Markdown conversation export; no automatic local history.
4. Delivered: image understanding and selectable-text PDF analysis.
5. Delivered: push-to-talk voice transcription with review-before-send and automatic language detection.
6. Delivered: on-demand AI-generated spoken responses through Realtime, selectable voice, and stop-playback control.
7. Delivered: persistent Realtime voice session with contextual multi-turn push-to-talk and explicit session shutdown.
8. Delivered in code; runtime validation pending: stream microphone PCM, use server-side VAD, automatically create voice responses, and interrupt playback with conversation-item truncation.
9. Later: permission-gated OS actions with confirmation dialogs, allowlists, and audit logs. No arbitrary shell access.