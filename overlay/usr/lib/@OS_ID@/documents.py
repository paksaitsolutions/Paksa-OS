"""Shared by Daily jobs and PDF tools: works on documents that may be harmful, locked in.

The program that reads the document gets no internet, no screen, and only the files it is given."""
import ctypes, errno, os, shutil, subprocess, sys, tempfile

OS_ID = "@OS_ID@"
HOME = "/home/safe"
LANGUAGES = {"en": "eng", "ar": "ara", "ur": "urd", "de": "deu", "es": "spa", "fr": "fra", "hi": "hin", "it": "ita", "pt": "por", "ru": "rus", "tr": "tur"}
PICTURES = ("jpg", "jpeg", "png", "tif", "tiff")


class Problem(Exception):
    """Something to tell the user, in plain words."""


def ending(name): return os.path.splitext(name)[1][1:].lower()


def free_name(path):
    base, end = os.path.splitext(path); n = 1
    while os.path.lexists(path): n += 1; path = f"{base} ({n}){end}"
    return path


def move(source, target):
    """Moves within a disk and never replaces anything, not even if the target appears at the last moment."""
    try: os.link(source, target, follow_symlinks=False)
    except OSError as e:
        if e.errno not in (errno.EPERM, errno.EOPNOTSUPP, errno.ENOSYS): raise
        # Linux renameat2(RENAME_NOREPLACE) is atomic even on filesystems without hardlinks.
        # Never silently fall back to an overwrite-prone check then rename.
        libc = ctypes.CDLL(None, use_errno=True)
        if not hasattr(libc, "renameat2"): raise OSError(errno.ENOTSUP, "Atomic no-replace rename is unavailable")
        if libc.renameat2(-100, os.fsencode(source), -100, os.fsencode(target), 1):
            code = ctypes.get_errno()
            raise OSError(code, os.strerror(code), target)
        return
    os.unlink(source)


def locked(command, give, out=None, timeout=300, text=None, office=False):
    """Runs a program locked in. give: {path outside: path inside}, read-only. out: a folder it may write to, as /out."""
    cmd = ["bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--cap-drop", "ALL", "--hostname", "safe", "--clearenv",
           "--ro-bind", "/usr", "/usr", "--ro-bind", "/etc", "/etc", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--tmpfs", "/home", "--dir", HOME]
    for link in ("/bin", "/sbin", "/lib", "/lib64"):
        if os.path.islink(link): cmd += ["--symlink", os.readlink(link), link]
    cmd += ["--ro-bind-try", "/var/cache/fontconfig", "/var/cache/fontconfig", "--ro-bind-try", "/var/lib/ghostscript", "/var/lib/ghostscript"]
    for outside, inside in give.items(): cmd += ["--ro-bind", outside, inside]
    # Ghostscript has an AppArmor rule of its own, which lets it write only below a home folder.
    if out: cmd += ["--bind", out, "/out", "--bind", out, f"{HOME}/out"]
    for name, value in {"HOME": HOME, "PATH": "/usr/bin", "LANG": os.environ.get("LANG", "C.UTF-8"), "OMP_THREAD_LIMIT": "1"}.items(): cmd += ["--setenv", name, value]
    with tempfile.TemporaryFile("w+") as f:
        if office:
            f.write(office_settings()); f.seek(0)
            # At its usual path LibreOffice gets its own AppArmor rule, which does not fit in here.
            cmd += ["--ro-bind-try", "/var/lib/libreoffice", "/var/lib/libreoffice", "--ro-bind", "/usr/lib/libreoffice", "/opt/libreoffice",
                    "--file", str(f.fileno()), f"{HOME}/.config/libreoffice/4/user/registrymodifications.xcu"]
        try: done = subprocess.run(cmd + ["--chdir", HOME, "--", *command], pass_fds=[f.fileno()], capture_output=True, text=True, errors="replace", input=text or "", timeout=timeout)
        except subprocess.TimeoutExpired: raise Problem("It took too long. The file may be damaged or very large.") from None
    if done.returncode and done.stderr.startswith("bwrap:"):
        print(done.stderr, file=sys.stderr); raise Problem("The locked space for opening files safely does not work on this computer.")
    return done


def office_settings():
    from importlib.machinery import SourceFileLoader
    from importlib.util import module_from_spec, spec_from_loader
    loader = SourceFileLoader("safely", f"/usr/bin/{OS_ID}-open-safely"); sys.dont_write_bytecode = True
    safely = module_from_spec(spec_from_loader("safely", loader)); loader.exec_module(safely)
    return safely.office_settings()


def is_pdf(path):
    try:
        with open(path, "rb") as f: return b"%PDF-" in f.read(1024) and not os.path.islink(path)
    except OSError: return False


def office_to_pdf(path, out):
    inside = f"{HOME}/document.{ending(path)}"
    locked(["/opt/libreoffice/program/soffice", "--headless", "--norestore", "--convert-to", "pdf", "--outdir", "/out", inside], {path: inside}, out, office=True)
    if not is_pdf(f"{out}/document.pdf"): raise Problem("The file may be damaged or have a password.")
    return f"{out}/document.pdf"


def installed_languages():
    known = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True).stdout.split("\n")[1:]
    return [code for code in LANGUAGES.values() if code in known]


def usual_languages():
    """The user's language and English, because many documents mix them."""
    mine = LANGUAGES.get(os.environ.get("LANG", "en")[:2]); known = installed_languages()
    return "+".join(dict.fromkeys(code for code in (mine, "eng") if code in known)) or "eng"


def languages_of(path, out):
    """Looks at the letters on the first page. The computer's language says little: many people use it in English."""
    page = f"{HOME}/page.{ending(path)}"
    if ending(path) == "pdf":
        locked(["pdftoppm", "-r", "150", "-gray", "-png", "-singlefile", page, "/out/page"], {path: page}, out)
        path, page = f"{out}/page.png", f"{HOME}/page.png"
        if not os.path.isfile(path): return usual_languages()
    said = locked(["tesseract", page, "-", "--psm", "0", "-c", "min_characters_to_try=8"], {path: page}).stdout
    script = next((line.split(":")[1].strip() for line in said.split("\n") if line.startswith("Script:")), "Latin")
    arabic = ["ara"] if os.environ.get("LANG", "").startswith("ar") else ["urd", "ara"]
    wanted = {"Arabic": arabic, "Cyrillic": ["rus"], "Devanagari": ["hin"]}.get(script)
    if not wanted: return usual_languages()
    known = installed_languages(); return "+".join(code for code in [*wanted, "eng"] if code in known) or "eng"


def searchable(path, out, languages=None):
    """Recognises the text in a scan or photo, so it can be searched and copied. Pages that already have text stay as they are."""
    if not (shutil.which("ocrmypdf") and shutil.which("tesseract")): raise Problem("Reading the text in scans is one of the parts that are downloaded after the installation. Go online and open @OS_NAME@ Center → “Download now”, then try again.")
    inside = f"{HOME}/document.{ending(path)}"
    command = ["ocrmypdf", "--quiet", "--skip-text", "--rotate-pages", "--output-type", "pdf", "--jobs", str(max(1, (os.cpu_count() or 2) // 2)), "--language", languages or languages_of(path, out)]
    if ending(path) in PICTURES: command += ["--image-dpi", "200"]  # only used if the picture does not say it
    else: command += ["--deskew"]
    done = locked([*command, inside, "/out/result.pdf"], {path: inside}, out, timeout=1800)
    if done.returncode == 8: raise Problem("It has a password. Remove the password first.")
    if not is_pdf(f"{out}/result.pdf"):
        if "signature" in done.stderr.lower(): raise Problem("It is signed. A change would break the signature.")
        raise Problem("The file may be damaged.")
    return f"{out}/result.pdf"
