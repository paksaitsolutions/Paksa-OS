# Paksa AI — ChatGPT integration for Paksa OS

Paksa AI is the operating-system entry point for OpenAI-powered assistance.

## What is included

- A **Paksa AI** launcher in the KDE application menu and desktop search.
- Opens the official ChatGPT service at https://chatgpt.com in the user's default browser.
- A separate integration contract for future native OS features using the OpenAI API.

This first integration uses the actual ChatGPT product in its official web interface. It does not scrape ChatGPT, automate a browser session, copy private application code, or bundle a user credential.

## ChatGPT account versus OpenAI API

These are different products and billing paths:

- The launcher opens ChatGPT. The user signs in with their own ChatGPT account; access and features depend on their ChatGPT plan.
- Native features built with the OpenAI API require an API key and are billed according to API usage. A ChatGPT subscription does not automatically provide API credits.

## Security

Never place an OpenAI API key in the ISO, repository, source code, shell scripts, desktop files, or build logs; a browser or client-side application; or a key shared by all Paksa OS installations.

A future API-backed service must obtain credentials per user, store them using the user's OS secret store (for example, KDE Wallet), and make API calls from a trusted local service or a Paksa-operated backend. Do not ship a Paksa-operated shared key in the ISO. For centralized billing, build a properly authenticated backend with per-user quotas, abuse controls, consent, and privacy disclosures before enabling it.

## Branding and affiliation

Paksa AI is an independent Paksa IT Solutions integration that uses OpenAI services. Paksa OS is not represented as an official OpenAI product or partner. Do not use OpenAI or ChatGPT logos in Paksa OS artwork or promotional materials unless their current brand guidelines expressly permit the use.

Official resources:
- ChatGPT: https://chatgpt.com
- OpenAI API documentation: https://developers.openai.com/api/docs
- API quickstart: https://developers.openai.com/api/docs/quickstart
- API key safety: https://help.openai.com/en/articles/5112595-best-practices-for-api-key-safety
- OpenAI brand guidelines: https://openai.com/brand/

## Smoke test

After installing or booting Paksa OS:
1. Open the application launcher and search for **Paksa AI**.
2. Launch it. The default browser should open `https://chatgpt.com`.
3. Confirm that the user can sign in and start a conversation.
4. If the browser is unavailable, install a supported browser to use the service.

## Roadmap

1. Shipped: native application-menu entry to the official ChatGPT website.
2. Planned: optional user-configured native assistant, using per-user credentials and KDE Wallet.
3. Planned: voice, system settings assistance, and OS actions only after adding explicit user consent, permission boundaries, and auditable confirmations.