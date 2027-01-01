# Daily Jobs

Let the computer do the chores: tidy up downloads, make PDFs, write a weekly report, remind you, and follow your own rules.

**Every job is off until you switch it on.** Nothing is overwritten or deleted for good, and everything that was done is in **History**.

![Jobs that the computer does for you](images/daily-jobs-light.webp)

## Ready-made jobs

| Job | What it does |
|---|---|
| Sort Downloads | Once a day, moves finished files into folders such as Documents, Pictures, Videos and Installers. You choose how old they must be, and you can undo it |
| Move old downloads to Trash | Once a day, moves files older than the age you choose to the Trash. You can restore them from there |
| Clean old application caches | Removes old preview pictures and font and graphics files that apps make again by themselves. It shows you first what would go |
| Make PDFs | Put a text, table, presentation or picture in **Documents/Make PDF**. Within a minute or two there is a PDF next to it. Text in scans can then be searched and copied. Your original is kept |
| Weekly report | Writes a Word document: protections that need attention, what Guard noticed, updates, disk space and what Daily Jobs did |
| Reminders | Shows a message once, daily, on weekdays or on the days you choose |

## Automations: when this happens, do that

Make your own rules. Choose a ready-made one, build one from lists, or **just describe it**:

> “When a PDF with invoice in the name arrives in Downloads, move it to Documents/Invoices by year”

> “When I connect a USB drive, back up my files”

> “Every weekday at 9:00 open my mail”

> “When the battery is below 20%, save power”

![Ready-made automations](images/automations-light.webp)

**When** can be: a time, a login, a new file in a folder, a USB drive, a network, a network that you never used before, a low battery, the charger, or a nearly full disk.

**Do** can be: check the file for viruses, move, copy or date it, make a PDF of it, back up, sort Downloads, check the computer, open an app or folder, show a message, change the power mode, colours or volume, or lock the screen.

Your sentence is understood on the computer itself, without an AI service. Paksa AI understands the same sentences, shows you the rule and asks before it makes it.

### What a rule can't do

- It has no commands or scripts, and opens only apps that belong to the system.
- It works only in your home folder. Hidden folders and links that lead out of it are refused.
- It never replaces a file. Moved files can be put back in **History**.
- It starts with what is new: files that were there before the rule are left alone.
- If a file can't be checked for viruses, you are told, and the next steps are not done.

If the computer was off at the planned time, backups, sorting and check-ups follow up to 12 hours later. A message, an app or a screen lock follows at most half an hour later.

## Tools for this computer

| Tool | What it does |
|---|---|
| Performance | Shows live what uses the processor, memory and disk, and gives advice. It closes nothing by itself |
| Storage Analyzer | Finds the largest files and exact doubles in a folder. It deletes nothing, and can save the list as a table |
| Bulk File Renamer | Renames up to 500 files at once: replace text, add a prefix or numbers. You see every new name first, and you can undo it |
| Maintenance | Cleans old caches, after you have seen what would go |
| Check a part | Internet, printer, sound, screens, battery and more. See [Check and Repair](Check-and-Repair) |

## History and undo

**History** shows the last 300 entries. Moved files can be put back as long as they are still where they were moved to, and nothing else has taken their old place. Files in the Trash are restored from the Trash.

## For the curious

- Converting to PDF happens locked in: without internet, without your other files and without macros. What can't be converted goes to the folder **Could not convert**.
- Sorting skips hidden files, folders, links and downloads that are not finished.
- The cache cleaner knows only four folders, which hold preview pictures, fonts and graphics files. It never touches documents, downloads or browser data.
- Your settings are in `~/.config/paksa/jobs.json`, and the history is in `~/.local/state/paksa/`. If everything is off, nothing runs in the background.
