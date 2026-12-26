#!/usr/bin/python3
"""The private voice: understands speech and reads aloud on this computer. No sound and no text leaves it.

What the microphone hears is kept in memory only, never in a file. The engines (whisper.cpp and ONNX Runtime, from Ubuntu) run
locked in, without network and without the user's files. Models are downloaded once and used only if their fingerprint is right.
  --install NAME…       for administrators and for people without a window: base or small, and en, ur"""
import array, io, locale, os, re, shutil, signal, subprocess, sys, tarfile, wave

import private_ai
from private_ai import GB, Problem, Stopped

EARS, MOUTH = "/usr/bin/whisper-cli", os.path.join(os.path.dirname(os.path.abspath(__file__)), "voice_engine.py")
RUNTIME = "/usr/lib/x86_64-linux-gnu/libonnxruntime.so.1.23"
SHARED = f"/var/lib/{private_ai.OS_ID}/private-voice"  # an administrator can put models here for everyone
HEARD, SAID = 16000, 22050                             # how many numbers a second of sound has: from the microphone, and from the voice
WHISPER, PIPER = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main", "https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models"

MODELS = {  # Whisper by OpenAI (MIT). The voices: LJ Speech (public domain) and Fasih (MIT). The fingerprints decide what is accepted, not the site.
    "base": {"kind": "ears", "label": "Quick", "size": 147951465, "sha256": "60ed5bc3dd14eea856493d334349b405782ddcaf0028d4b5df4088345fba2efe", "address": f"{WHISPER}/ggml-base.bin",
             "about": "Understands English and other widely spoken languages well."},
    "small": {"kind": "ears", "label": "Exact", "size": 487601967, "sha256": "1be3a9b2063867b937e64e2ec7483364a79917e157fa98c5d94b5c1fffea987b", "address": f"{WHISPER}/ggml-small.bin",
              "about": "Makes fewer mistakes, above all in languages other than English. In Urdu some words still come out wrong. Takes two to three times as long."},
    "en": {"kind": "voice", "label": "English", "size": 67169893, "sha256": "3dfb4b759d8be032a4903a9538d128b0fda2a06ab1de6cbc2d93a97e2dd83dba", "address": f"{PIPER}/vits-piper-en_US-ljspeech-medium.tar.bz2"},
    "ur": {"kind": "voice", "label": "Urdu (اردو)", "size": 67227718, "sha256": "de64e03109f3c896b7cf910db6d9ffd2703e3d665580d9a19bedbf3e0760d0e4", "address": f"{PIPER}/vits-piper-ur_PK-fasih-medium.tar.bz2"},
}
LANGUAGES = {"auto": "Find out by itself (slower)", "en": "English", "ur": "اردو", "ar": "العربية", "bn": "বাংলা", "de": "Deutsch", "es": "Español", "fa": "فارسی", "fr": "Français", "hi": "हिन्दी", "id": "Bahasa Indonesia", "it": "Italiano", "pt": "Português", "ru": "Русский", "tr": "Türkçe", "zh": "中文"}


# ---------- What is installed ----------
def folder(): return os.path.join(os.path.dirname(private_ai.folder()), "voice")
def files(name): return [f"{name}.bin"] if MODELS[name]["kind"] == "ears" else [f"{name}.onnx", f"{name}.json"]


def installed(name):
    """The files of this model, or None."""
    for place in (folder(), SHARED):
        paths = [os.path.join(place, f) for f in files(name)]
        if all(os.path.exists(p) for p in paths) and (MODELS[name]["kind"] == "voice" or os.path.getsize(paths[0]) == MODELS[name]["size"]): return paths
    return None


def ears(): return next((n for n in ("small", "base") if installed(n)), None) if os.path.exists(EARS) else None
ENGINES = EARS, RUNTIME
def here(): return all(map(os.path.exists, ENGINES))  # the engines are not on the ISO, and come after the installation
def ready(): return bool(ears())


def suggested():
    """What to install here: ears that this computer can use quickly, and the voices for the language of the user."""
    memory, cores, _ = private_ai.computer(); here = system_language()
    return ["small" if memory >= 7.3 and cores >= 4 else "base", *(["ur"] if here == "ur" else []), "en"]


def system_language():
    try: return (locale.getlocale()[0] or os.environ.get("LANG", "en"))[:2].lower()
    except ValueError: return "en"


def own_language():
    """Guessing the language takes as long again, and goes wrong in short sentences: so it is only done if the system's language is not in the list."""
    return language if (language := system_language()) in LANGUAGES else "auto"


# ---------- Getting the models ----------
def _put(name, part, digest, place):
    """Only a file with the right fingerprint is unpacked and used."""
    if digest != MODELS[name]["sha256"]: os.unlink(part); raise Problem("The file is damaged or is not the right one, so it was removed. Try again.")
    if MODELS[name]["kind"] == "ears":
        os.replace(part, os.path.join(place, f"{name}.bin"))
        for other in ("small", "base"):  # one is enough
            if other != name and os.path.exists(old := os.path.join(place, f"{other}.bin")): os.unlink(old)
        return
    with tarfile.open(part, "r:bz2") as pack:
        for member in pack:
            ending = next((e for e in (".onnx.json", ".onnx") if member.name.endswith(e)), None)
            if not ending or not member.isfile() or member.size > 2e8: continue
            target = os.path.join(place, name + ending.replace(".onnx.json", ".json"))
            with pack.extractfile(member) as source, open(target + ".new", "wb") as out: shutil.copyfileobj(source, out)
            os.replace(target + ".new", target)
    os.unlink(part)
    if not all(os.path.exists(os.path.join(place, f)) for f in files(name)): raise Problem("Something is missing in this file.")


def _ready_folder(place, bytes_needed):
    os.makedirs(place, 0o755 if place == SHARED else 0o700, exist_ok=True)
    if shutil.disk_usage(place).free < bytes_needed * 2 + .5 * GB: raise Problem("There is not enough free space.")


def download(names, progress=lambda done, size: None, cancelled=lambda: False, place=None):
    """Gets several models as one download."""
    place = place or folder(); wanted = [n for n in names if not installed(n)]; total = sum(MODELS[n]["size"] for n in wanted); before = 0
    if not wanted: return
    _ready_folder(place, total)
    with private_ai._lock(place):
        for name in wanted:
            model, part = MODELS[name], os.path.join(place, f"{name}.part")
            reach = lambda start, model=model: private_ai._open(model["address"], {"User-Agent": "Mozilla/5.0", **({"Range": f"bytes={start}-"} if start else {})})
            _put(name, part, private_ai.fetch(reach, model["size"], part, lambda done, _size, before=before: progress(before + done, total), cancelled), place); before += model["size"]


def bring(path, progress=lambda done, size: None, cancelled=lambda: False, place=None):
    """Uses a file that is already here, for example from a USB stick: for computers without internet."""
    place = place or folder(); size = os.path.getsize(path); name = next((n for n, m in MODELS.items() if m["size"] == size), None)
    if not name: raise Problem("This is not one of the files that can be used here.")
    _ready_folder(place, size); part = os.path.join(place, f"{name}.part")
    with private_ai._lock(place):
        try:
            with open(path, "rb") as source, open(part, "wb") as out:
                digest = private_ai.hashlib.sha256(); done = 0
                while piece := source.read(1 << 22):
                    if cancelled(): raise Stopped
                    out.write(piece); digest.update(piece); done += len(piece); progress(done, size)
        except (Stopped, OSError): os.unlink(part); raise
        _put(name, part, digest.hexdigest(), place)
    return name


def remove():
    """Takes the user's own models away. Those from the administrator stay."""
    for name in MODELS:
        for left in (*files(name), f"{name}.part"):
            try: os.unlink(os.path.join(folder(), left))
            except OSError: pass


# ---------- Listening ----------
class Ear:
    """Hears when someone starts to speak and when they have finished. Gets the sound in pieces of any length."""
    PIECE = HEARD * 30 // 1000  # 30 milliseconds

    def __init__(self, quiet=1.3, longest=120):
        self.quiet, self.longest = quiet, longest; self.sound = array.array("h"); self.looked = 0; self.floor = None; self.loud = self.silent = 0; self.level = 0.0; self.first = None

    def hear(self, data):
        """Gives True once the speaker has finished."""
        self.sound.frombytes(data[:len(data) // 2 * 2])
        while self.looked + self.PIECE <= len(self.sound):
            piece = self.sound[self.looked:self.looked + self.PIECE]; self.looked += self.PIECE
            middle = sum(piece) / len(piece); now = (sum((s - middle) ** 2 for s in piece) / len(piece)) ** .5
            self.level = min(1.0, now / 6000); self.floor = now if self.floor is None else min(now, 1500) if now < self.floor else min(self.floor * 1.004 + .05, 1500)  # the noise of the room
            if now > max(self.floor * 3, 180): self.loud += 1; self.silent = 0
            else: self.silent += 1; self.loud = self.loud if self.first is not None else max(0, self.loud - 1)
            if self.first is None and self.loud >= 5: self.first = max(0, self.looked - self.PIECE * 25)
        return self.spoke and (self.silent * .03 >= self.quiet or self.seconds >= self.longest)

    @property
    def spoke(self): return self.first is not None
    @property
    def seconds(self): return len(self.sound) / HEARD

    def recording(self):
        """What was said, as a sound file in memory, without the silence before it."""
        out = io.BytesIO()
        with wave.open(out, "wb") as f: f.setnchannels(1); f.setsampwidth(2); f.setframerate(HEARD); f.writeframes(self.sound[self.first or 0:].tobytes())
        return out.getvalue()


def microphone():
    """A program that gives the sound of the microphone."""
    if not shutil.which("arecord"): raise Problem("The recorder is missing. Install all updates in Discover, then try again.")
    return subprocess.Popen(["arecord", "-q", "-f", "S16_LE", "-r", str(HEARD), "-c", "1", "-t", "raw"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)


def clean(text):
    """Only the words: Whisper writes “[Music]” or “(coughs)” for what is no speech, and “5 p.m.” where people type 5 pm."""
    text = re.sub(r"\[[^\]]{0,60}\]|\([^)]{0,60}\)|\*[^*]{0,60}\*|♪", " ", text); text = re.sub(r"\b([ap])\. ?m\b\.?", r"\1m", re.sub(r"\s+", " ", text), flags=re.I).strip()
    return text if any(c.isalnum() for c in text) else ""


def understand(recording, language="auto", cancelled=lambda: False):
    """The words in a sound file (its content, not its name)."""
    name = ears()
    if not name: raise Problem("Install the private voice first." if os.path.exists(EARS) else "The engine of the private voice is not here yet. Open “Install or change the private voice” and press Install.")
    command = private_ai.cage("private-voice") + ["--ro-bind", installed(name)[0], "/model.bin", "--", EARS, "--model", "/model.bin", "--language", language if language in LANGUAGES else "auto", "--threads", str(min(private_ai.real_cores(), 8)),
                                                  "--no-timestamps", "--no-prints", "--suppress-nst", "--no-gpu", "--output-txt", "--file", "-"]
    # Whisper always works through 30 seconds, even for one word. Only the part with speech, and 8 seconds more, is two to three times as fast.
    if (reach := int(len(recording) / 2 / HEARD * 50) + 400) < 1500: command += ["--audio-ctx", str(reach)]
    work = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL); given = recording
    try:
        for _ in range(1200):  # four minutes
            if cancelled(): raise Stopped
            try: text, _ = work.communicate(given, timeout=.2); break
            except subprocess.TimeoutExpired: given = None
        else: raise Problem("Understanding took too long. This computer is very busy or too slow: close some apps, or choose “Quick” under Voice → Install or change the private voice.")
    finally:
        if work.poll() is None: work.kill(); work.wait()
    if work.returncode: raise Problem("The recording could not be understood. There may be too little free memory: close some apps and try again.")
    return clean(text.decode(errors="replace"))


# ---------- Speaking ----------
ENGLISH = set("the a an is are was were be to of and in that it for on you with not this but or have has can will your i we at by from if do no yes please".split())


def language_of(text):
    """Which voice fits: judged by the letters, and in Latin letters by small words."""
    letters = [c for c in text if c.isalpha()]; here = system_language()
    if not letters: return here
    kinds = {"ur": sum(c in "ٹڈڑںےۓہھۃ" for c in letters), "arab": sum("\u0600" <= c <= "\u06ff" or "\ufb50" <= c <= "\ufeff" for c in letters), "hi": sum("\u0900" <= c <= "\u097f" for c in letters), "bn": sum("\u0980" <= c <= "\u09ff" for c in letters),
             "ru": sum("\u0400" <= c <= "\u04ff" for c in letters), "zh": sum("\u4e00" <= c <= "\u9fff" for c in letters)}
    if kinds["arab"] * 2 > len(letters): return "ur" if kinds["ur"] * 40 > len(letters) else here if here in ("ar", "fa", "ur") else "ar"
    for name in ("hi", "bn", "ru", "zh"):
        if kinds[name] * 2 > len(letters): return name
    words = re.findall(r"[a-z]+", text.lower())
    return "en" if here not in LANGUAGES or here in ("en", "ur", "ar", "fa", "hi", "bn", "ru", "zh") or sum(w in ENGLISH for w in words) * 6 >= len(words) else here


def spoken(text):
    """An answer the way one would read it out: no signs for bold text, no addresses, no code."""
    text = re.sub(r"```.*?(```|\Z)", "\n(There is a piece of code here.)\n", text, flags=re.S); text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text); text = re.sub(r"https?://([\w.-]+)\S*", r"\1", text)
    lines = []
    for line in text.splitlines():
        if re.fullmatch(r"[\s|:*_=-]*", line): continue
        line = re.sub(r"^\s*(#+|[-*•+×!→]|>)\s+", "", line); line = re.sub(r"\s*\|\s*", ", ", line.strip().strip("|")); line = re.sub(r"\*\*|__|`|(?<!\w)[*_]|[*_](?!\w)", "", line).replace("→", ", ")
        line = "".join(c for c in line if ord(c) < 0x2190 or 0x2e80 <= ord(c) < 0xfe00 or 0xfe20 <= ord(c) < 0x1f000).strip()  # no arrows and small pictures
        if line: lines.append(line)
    return "\n".join(lines)


def cut(text):
    """(whole sentences that can be said already, the rest): while an answer is still being written."""
    end = max((m.end() for m in re.finditer(r"[.!?؟۔।。]+[\"”’»)]*\s|\n", text)), default=0)
    return ("", text) if text[:end].count("```") % 2 else (text[:end], text[end:])


class Voice:
    """Reads aloud. What say() gets is said one after the other; done() tells that nothing more comes."""
    def __init__(self, language, speed=1.0):
        found = installed(language) if language in MODELS and os.path.exists(RUNTIME) else None; self.natural = bool(found); speed = str(max(.5, min(2.0, speed)))
        if not shutil.which("aplay"): raise Problem("The player is missing. Install all updates in Discover, then try again.")
        what = [part for path, place in zip(found, ("/voice.onnx", "/voice.json")) for part in ("--ro-bind", path, place)] if found else []
        command = private_ai.cage("private-voice") + what + ["--", "/usr/bin/python3", "-I", "-B", MOUTH, *(["/voice.onnx", "/voice.json"] if found else ["--basic", language]), speed]
        self.engine = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.player = subprocess.Popen(["aplay", "-q", "-t", "raw", "-f", "S16_LE", "-r", str(SAID), "-c", "1"], stdin=self.engine.stdout, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.engine.stdout.close(); self.room = 30000  # so that this never has to wait

    def say(self, text):
        data = text.encode()
        if self.engine.stdin.closed or not data.strip(): return
        data = data[:self.room].rsplit(b" ", 1)[0] if len(data) > self.room else data; self.room -= len(data)
        try: self.engine.stdin.write(data + b"\n"); self.engine.stdin.flush()
        except OSError: pass

    def done(self):
        try: self.engine.stdin.close()
        except OSError: pass

    def speaking(self): return self.player.poll() is None

    def stop(self):
        for program in (self.player, self.engine):
            if program.poll() is None: program.kill()
            program.wait()
        self.done()


def main():
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    match sys.argv[1:]:
        case ["--install", *names] if names and all(n in MODELS for n in names):
            place = SHARED if os.geteuid() == 0 else folder(); shown = [-1]
            def progress(done, size):
                if (now := done * 100 // size) != shown[0]: shown[0] = now; print(f"\r{now}%", end="", flush=True)
            private_ai.need("private-voice", EARS, RUNTIME); download(names, progress, place=place)
            for name in names:
                for f in files(name): os.path.exists(os.path.join(place, f)) and os.chmod(os.path.join(place, f), 0o644)
            print(f"\rInstalled in {place}")
        case _: raise Problem(__doc__)


if __name__ == "__main__":
    try: main()
    except Problem as problem: sys.exit(str(problem))
