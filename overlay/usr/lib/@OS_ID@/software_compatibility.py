"""Local, advisory application migration; no executable or installation automation."""
import shutil
import subprocess

BOTTLES_ID = "com.usebottles.bottles"
BOTTLES_LISTING = ("xdg-open", "appstream://" + BOTTLES_ID)
# These are alternatives, not claims of equivalent behaviour or format support.
# ID, familiar use, native app, executable, archive package, limitations.
ALTERNATIVES = (
    ("documents", "Word / documents", "LibreOffice Writer", "lowriter", "libreoffice-writer",
     "Test document layout, fonts, tracked changes and macros on copies."),
    ("spreadsheets", "Excel / spreadsheets", "LibreOffice Calc", "localc", "libreoffice-calc",
     "Check formulas, charts, VBA macros, external links and add-ins on copies."),
    ("slides", "PowerPoint / slides", "LibreOffice Impress", "loimpress", "libreoffice-impress",
     "Review fonts, animations, embedded media and layout before presenting."),
    ("pdf", "PDF reading", "Okular", "okular", "okular",
     "Check special forms, digital signatures and vendor-specific PDF workflows."),
    ("graphics", "Photoshop / image editing", "GIMP", "gimp", "gimp",
     "Review layers, effects, plug-ins and color management; preserve original files."),
    ("video", "Premiere / video editing", "Kdenlive", "kdenlive", "kdenlive",
     "Keep source media and test a new project; proprietary project files may not open."),
)
MIGRATION_STEPS = (
    "List essential programs, versions, license terms and required features.",
    "Keep a verified backup of documents, media and exported data on separate storage.",
    "Check native or browser alternatives using copies of your files. Test required formats, macros and plug-ins.",
    "Keep the original computer until essential workflows and recovery are verified. Do not copy passwords, program folders or Windows drivers.",
)


def alternative(key):
    """Only a typed, fixed catalogue ID can select a reviewed route."""
    if not isinstance(key, str):
        return None
    return next((row for row in ALTERNATIVES if row[0] == key), None)


def alternative_actions(key, which=shutil.which):
    row = alternative(key)
    if row is None:
        return None, None
    _, _, name, executable, _, _ = row
    return ((executable,) if which(executable) else None,
            ("plasma-discover", "--search", name) if which("plasma-discover") else None)


def runtime_inventory(which=shutil.which, run=subprocess.run):
    """Path visibility and exact local Flatpak listing; never start a runtime."""
    wine = "Found on PATH" if which("wine") else "Not found on PATH"
    native = "Found on PATH" if which("bottles") else "Not found on PATH"
    flatpak = which("flatpak")
    discover = "Found on PATH" if which("plasma-discover") else "Not found on PATH"
    installed = "Not checked (Flatpak not found)"
    if flatpak:
        installed = "Status unavailable"
        try:
            result = run([flatpak, "list", "--app", "--columns=application"],
                         capture_output=True, text=True, timeout=3, check=False,
                         stdin=subprocess.DEVNULL)
            if result.returncode == 0 and isinstance(result.stdout, str):
                listed = {line.strip() for line in result.stdout.splitlines()}
                installed = "Listed locally" if BOTTLES_ID in listed else "Not listed locally"
        except (OSError, UnicodeError, subprocess.TimeoutExpired):
            pass
    return f"Wine: {wine}\nNative Bottles: {native}\nFlatpak Bottles: {installed}\nDiscover: {discover}"
