# Publishing updates

Installed computers get Paksa OS updates from `https://paksaitsolutions.github.io/Paksa-OS`. They only accept updates signed with your key, and only for the `paksa-desktop` package. Ubuntu and Firefox updates come from Ubuntu and Mozilla as before.

## Set it up once

Do these in order.

**1. Create the key** on your own computer (on Windows, use Git Bash):

```
git clone https://github.com/paksaitsolutions/Paksa-OS && cd Paksa-OS
scripts/make-update-key.sh
```

It creates two files:

| File | What to do with it |
|---|---|
| `paksa-update-key/private-key.asc` in your home folder | Keep it secret, and keep a copy offline, such as on a USB stick. Anyone who has it can change every installed computer. Without it, you can't publish updates |
| `config/update-key.asc` | Not secret. You commit it in step 4 |

**2. Add the private key to GitHub.** In [Settings → Environments](https://github.com/paksaitsolutions/Paksa-OS/settings/environments), create an environment named `updates`, then:

- Turn on **Required reviewers**, add yourself, and leave **Prevent self-review** off. Nothing is signed until you approve it.
- Under **Deployment branches and tags**, allow only `main`.
- Under **Environment secrets**, add `UPDATE_SIGNING_KEY` with the whole content of `private-key.asc`.

**3. Turn on the website.** In [Settings → Pages](https://github.com/paksaitsolutions/Paksa-OS/settings/pages), set **Source** to **GitHub Actions**. With **Deploy from a branch**, every push would delete the published updates.

**4. Commit the public key** to `main`:

```
git add config/update-key.asc && git commit -m "Add the update key" && git push
```

**5. Publish** the first update as described below, then build the ISO you give to people. An ISO built before step 4 doesn't know about updates.

## Publish an update

1. Test the change first. A mistake reaches every installed computer.
2. Open [Actions → Publish updates](https://github.com/paksaitsolutions/Paksa-OS/actions/workflows/updates.yml) and choose **Run workflow**.
3. When it asks, check which commit it is for, then approve it.

Computers install it automatically, normally within a day or two. To install it right away, run `sudo apt update && sudo apt upgrade`.

To undo a bad update, revert the change on `main` and publish again. Computers never go back to an older version by themselves.

## If the private key is lost or stolen

Installed computers trust only the key they came with. If it is stolen, delete the `UPDATE_SIGNING_KEY` secret and turn off GitHub Pages at once, then tell people. They need to install a new `paksa-desktop` package, built with a new key, by hand.

## If you make your own version

Delete `config/update-key.asc`, set `UPDATES_URL` in `config/os.conf`, and create your own key. Without a key file, the update source is left out.
