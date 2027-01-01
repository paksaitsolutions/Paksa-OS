# Paksa AI

An assistant that helps you with the computer, answers questions and listens, and can do all of that on your own computer. An online AI is possible, but only if you choose it.

![The start page of Paksa AI](images/paksa-ai-light.webp)

The button at the top right always says who answers: **Private AI**, where nothing leaves this computer, or an online service. Click it to change that.

| | Help with the computer | Private AI | Online AI |
|---|---|---|---|
| What it does | Checks, settings, apps, files | Answers anything, writes, summarises | The strongest answers, and pictures |
| Account | No | No | ChatGPT sign-in or your own API key |
| Internet | No | Only for the download | Yes |
| Where your words go | Stay on this computer | Stay on this computer | To OpenAI |

## Help with the computer

This works at once. Ask in your own words:

- “Check my computer”, “Why is my internet slow?”, “My printer doesn't work”, “Am I hacked?”
- “Open Firefox”, “Volume up”, “Turn off Bluetooth”, “Lock my screen”
- “How do I back up my files?”, “Where can I change the keyboard?”
- “When a PDF arrives in Downloads, move it to Documents”: it makes an [automation](Daily-Jobs#automations-when-this-happens-do-that)

Type `help` to see everything it understands. It **shows each change first and asks** before it does it. It has no way to run other commands.

## Private AI

An AI that runs on your computer, without an account and without internet.

1. Click the button at the top right (**Choose an AI**) and choose **Private AI, on this computer**.
2. The size that suits your computer is already chosen. Press **Install**.

| Size | Download | Memory | Good for |
|---|---|---|---|
| Light | 1.3 GB | 6 GB | Short texts and simple questions. Makes more mistakes |
| Standard | 2.7 GB | 8 GB, better 12 GB | Everyday questions, letters and summaries, in many languages |
| Strong | 5.7 GB | 16 GB and a fast processor | The best answers of the three |

- The first answer after opening takes longest. **Stop** ends a long answer.
- It can't see pictures and knows nothing about recent events. Like every AI **it can be wrong, so check what matters.**
- It runs locked in: without a network, and without access to your files. It sees only what you type or attach.
- The download is used only if its fingerprint is the one that is built into Paksa OS.
- If it is missing, Paksa AI never switches to an online AI by itself. What you told the private AI is never sent along later.
- For a computer without internet, get the file from another one (`~/.local/share/paksa-ai/models`) and choose **Use a file**. **Remove** frees the space again.

## Voice

Speak instead of typing, and let answers be read aloud. All of it happens on your computer: what you say is never sent anywhere and never stored, and it works without internet. Everything is in the **Voice** menu below the message box.

- **Voice conversation** (Ctrl+Shift+M): talk with Paksa AI without touching the keyboard. It listens until you have finished, answers aloud, and listens again. **Interrupt** stops the voice and listens at once. Say “goodbye”, or press **End conversation**. If nobody speaks, it ends by itself.
- **Record voice** (Ctrl+M): your words appear as text in the message box. Check them, then send.
- **Read aloud** reads the latest answer, and **Read every answer aloud** does so each time.
- **Language I speak:** the language of the system, until you choose another. Paksa AI can also find it out by itself, but that is slower and goes wrong more often.
- **Reading speed:** from slow to very fast.

The first time, a window offers to install the private voice:

| Part | Download | What for |
| --- | --- | --- |
| Quick | 148 MB | Understands English and other widely spoken languages well |
| Exact | 488 MB | Fewer mistakes, above all in languages other than English, but takes two to three times as long |
| English voice | 67 MB | Reads English with a natural voice |
| Urdu voice | 67 MB | Reads Urdu with a natural voice |

English is understood very well. In Urdu some words still come out wrong, even with **Exact**, so check them before you send; a voice conversation works best in English.

Other languages are read by a simple voice that is always there and sounds like a machine. Without internet, choose **Use a file** and take the files from a USB stick. An administrator can install it for everyone with `sudo python3 /usr/lib/paksa-ai/private_voice.py --install base en`.

### Speak to type, in any app

Press **Windows key + H** (the Windows key and H) in a letter, an email or a web page, and say what you want to write. When you stop speaking, your words appear where the cursor is. Pressing Windows key + H again, or Enter, means “I have finished”; Esc cancels.

- **The first time** the desktop asks whether “Speak to type” may control the keyboard. Allow it once and it will not ask again. If you do not allow it, your words go to the clipboard and you paste them with Ctrl+V.
- **To change this later,** open **Settings** in its window. You can take the permission away in System Settings → Application Permissions.
- Your words come as one line. Paksa OS leaves line breaks out on purpose, so that dictation can never start a command in a terminal.
- If the cursor was in no text field, press Ctrl+V within 30 seconds: your words are still there. After that the clipboard has its old content again, and nothing of what you said stays in its history.

**How it stays private.** The microphone is on only while you see “Listening”. The sound is kept in memory, never in a file. The programs that understand and speak ([whisper.cpp](https://github.com/ggml-org/whisper.cpp) and ONNX Runtime, both from Ubuntu) are locked in: they have no network and cannot see your files. Downloaded files are used only if their fingerprint is right.

**Your voice cannot approve anything.** If you ask for a change, such as turning off Wi-Fi, the same question appears as when you type, and only a click or a key allows it. So a video or someone in the room cannot change your computer.

**Online voice.** With your own OpenAI API key you can choose **Use the online voice of OpenAI** in the same menu. It is off until you choose it, and what you say then goes to OpenAI.

## Online AI, if you want it

Sign in with ChatGPT if your plan allows it, or enter your own OpenAI API key, which OpenAI bills separately. Your key is stored in the encrypted wallet of the desktop, never in a settings file. Paksa OS contains no shared key.

What you type and attach then goes to OpenAI, under its terms. Don't send confidential things unless your company allows it. An administrator can [switch online AI off](Company-Controls#company-policy-file). The private AI still works then.

## Work with documents and other apps

- **Add a file:** Word, Excel, PowerPoint, LibreOffice, PDF, CSV and pictures. The text is read on your computer, and the original is not changed. For a scanned PDF, [make its text searchable](Office-and-PDF#pdf-tools) first. Only an online AI can look at pictures.
- **Use copied text:** copy something in any app, look at it again, and attach it.
- **Show a window:** choose one window or the screen, look at the picture, and agree.
- **Modes** for spreadsheets, presentations, writing, code, email and research adapt the answers.

Paksa AI doesn't watch your screen, read your clipboard or control other apps.

## Security questions

- **review security alerts** explains what [Paksa Guard](Paksa-Guard) noticed, without sending it anywhere.
- **show security incident report** puts the events in order of time, with advice for each kind.
- **Tools → Security check** looks at the firewall, updates, app protection, Secure Boot and open ports.
- **analyze security alerts** sends your alerts to the online AI, if you use one. Only this sentence does that.

It can't stop or release a frozen program. You do that in **Center → Attacks**.

## What it keeps

| | |
|---|---|
| Conversations | Not saved, unless you choose **⋮ → Save conversations**. Then they stay on this computer, without attachments |
| Memory | Up to 30 notes that you write yourself. They go along with questions to an online AI, so don't put passwords there |
| Checklist and plans | Stay on this computer. A plan never does anything by itself |
| Action history | What was asked, allowed, declined and done, without your words. **Tools → Action history** shows it |
| File actions | Only in your home folder. Moves can be undone, and deleted files go to the Trash |

## For administrators and developers

- Install the private AI for everyone on a computer: `sudo python3 /usr/lib/paksa-ai/private_ai.py --install standard`. It also works when company rules block online AI services.
- The engine is [llama.cpp](https://github.com/ggml-org/llama.cpp) from Ubuntu. The models are Qwen 3.5 (Apache License 2.0), downloaded from Docker Hub.
- Sign-in, limits and protocol: [CHATGPT-INTEGRATION.md](https://github.com/paksaitsolutions/Paksa-OS/blob/main/docs/CHATGPT-INTEGRATION.md).

Paksa AI is made by Paksa IT Solutions. It is not a product or partner of OpenAI.
