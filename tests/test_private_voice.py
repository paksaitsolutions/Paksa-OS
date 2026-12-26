"""The private voice: sound stays in memory and on this computer, engines are locked in, and only the right files are used."""
import array, ast, hashlib, io, os, random, re, sys, tarfile, tempfile, unittest, wave
from pathlib import Path
from unittest import mock
ROOT = Path(__file__).resolve().parents[1]; LIB = ROOT / "overlay/usr/lib/paksa-ai"; sys.path.insert(0, str(LIB))
import private_ai, private_voice as voice, voice_engine
WINDOW, AI, VOICE = (LIB / "voice_window.py").read_text(), (LIB / "paksa_ai.py").read_text(), (LIB / "private_voice.py").read_text()


def tone(seconds, loud, rate=voice.HEARD): r = random.Random(1); return array.array("h", (max(-32000, min(32000, int(r.gauss(0, loud)))) for _ in range(int(seconds * rate)))).tobytes()


class Listening(unittest.TestCase):
    def give(self, ear, data):
        for n in range(0, len(data), 3200):
            if ear.hear(data[n:n + 3200]): return True
        return False

    def test_stops_when_the_speaker_has_finished(self):
        for room, speech in ((30, 900), (150, 2500), (5, 400)):
            ear = voice.Ear(quiet=1.3); self.assertTrue(self.give(ear, tone(1, room) + tone(2, speech) + tone(.8, room) + tone(1, speech) + tone(5, room)), (room, speech)); self.assertAlmostEqual(ear.seconds, 6.1, delta=.4)  # the short pause did not end it
            with wave.open(io.BytesIO(ear.recording())) as f: self.assertEqual((f.getframerate(), f.getnchannels()), (16000, 1)); self.assertLess(f.getnframes() / 16000, 6)

    def test_a_quiet_room_is_no_speech(self): ear = voice.Ear(); self.assertFalse(self.give(ear, tone(12, 80))); self.assertFalse(ear.spoke)
    def test_a_knock_is_no_speech(self): ear = voice.Ear(); self.give(ear, tone(1, 30) + tone(.08, 9000) + tone(4, 30)); self.assertFalse(ear.spoke)
    def test_noise_without_end_does_not_record_for_ever(self): self.assertTrue(self.give(voice.Ear(longest=5), tone(1, 20) + tone(8, 8000)))

    def test_only_words(self):
        for heard, said in ((" [BLANK_AUDIO]", ""), ("(music) Hello [noise] there. ", "Hello there."), ("...", ""), ("Every Friday at 5 p.m. back up.", "Every Friday at 5 pm back up."), ("At 9 a.m.", "At 9 am"), ("کیا حال ہے؟", "کیا حال ہے؟")): self.assertEqual(voice.clean(heard), said)

    def test_nothing_is_written_to_the_disk(self):
        listening = VOICE[VOICE.index("# ---------- Listening"):VOICE.index("def main")]
        for way in ("open(", "tempfile", "NamedTemporary", "mkstemp"): self.assertNotIn(way, listening.replace("wave.open(out", "").replace("Popen(", ""))
        self.assertIn('"-t", "raw"]', listening); self.assertIn('"--file", "-"', listening)


class LockedIn(unittest.TestCase):
    def run_with(self, work):
        seen = []
        class Program:
            returncode = 0; stdin = io.BytesIO(); stdout = io.BytesIO()
            def __init__(self, command, **how): seen.append((command, how))
            def communicate(self, *_a, **_k): return b" Hello. ", b""
            def poll(self): return 0
        with mock.patch.object(voice.subprocess, "Popen", Program), mock.patch.object(voice, "installed", lambda n: [f"/home/x/{f}" for f in voice.files(n)]), mock.patch.object(voice.os.path, "exists", lambda _: True), mock.patch.object(voice.shutil, "which", lambda _: "/x"): work()
        return seen

    def test_engines_have_no_network_and_no_files(self):
        seen = self.run_with(lambda: (self.assertEqual(voice.understand(b"x", "en; rm"), "Hello."), voice.Voice("en"), voice.Voice("de")))
        cages = [c for c, _ in seen if c[0] == "bwrap"]; self.assertEqual(len(cages), 3); self.assertEqual([c[0] for c, _ in seen if c[0] != "bwrap"], ["aplay", "aplay"])
        for command in cages:
            self.assertIn("--unshare-all", command); self.assertNotIn("--share-net", command); self.assertNotIn("--bind", command); self.assertEqual(command[command.index("--cap-drop") + 1], "ALL")
            self.assertEqual([command[i + 1] for i, part in enumerate(command) if part == "--ro-bind" and not command[i + 1].startswith(("/usr", "/home/x/"))], [])
        self.assertEqual(cages[0][cages[0].index("--audio-ctx") + 1], "400"); self.assertEqual(cages[0][cages[0].index("--language") + 1], "auto"); self.assertIn("--basic", cages[2])


class Files(unittest.TestCase):
    def setUp(self): self.home = tempfile.TemporaryDirectory(); self.addCleanup(self.home.cleanup); p = mock.patch.object(voice, "folder", lambda: self.home.name); p.start(); self.addCleanup(p.stop); q = mock.patch.object(voice, "SHARED", self.home.name + "/none"); q.start(); self.addCleanup(q.stop)

    def pack(self, *names):
        out = io.BytesIO()
        with tarfile.open(fileobj=out, mode="w:bz2") as t:
            for n in names: info = tarfile.TarInfo(n); info.size = 3; t.addfile(info, io.BytesIO(b"abc"))
        return out.getvalue()

    def bring(self, name, data, right=True):
        path = Path(self.home.name, "given"); path.write_bytes(data)
        with mock.patch.dict(voice.MODELS, {name: {**voice.MODELS[name], "size": len(data), "sha256": hashlib.sha256(data if right else b"").hexdigest()}}): voice.bring(str(path)); return voice.installed(name)

    def test_only_the_right_file_is_used(self):
        with self.assertRaises(private_ai.Problem): self.bring("base", b"wrong", False)
        with self.assertRaises(private_ai.Problem): self.bring("en", self.pack("x/v.onnx", "x/v.onnx.json"), False)
        self.assertEqual([f for f in os.listdir(self.home.name) if f not in ("given", ".lock")], []); self.assertTrue(self.bring("base", b"good"))

    def test_a_voice_is_unpacked_without_leaving_its_folder(self):
        self.assertTrue(self.bring("en", self.pack("../../evil", "/etc/x", "a/../../v.onnx", "a/v.onnx.json", "a/espeak-ng-data/en_dict"))); self.assertEqual(sorted(os.listdir(self.home.name)), [".lock", "en.json", "en.onnx", "given"])

    def test_addresses_are_safe(self):
        for name, model in voice.MODELS.items(): self.assertTrue(model["address"].startswith("https://"), name); self.assertRegex(model["sha256"], "^[0-9a-f]{64}$")


class Speaking(unittest.TestCase):
    def test_the_language_is_not_guessed_without_need(self):
        for system, spoken in (("ur", "ur"), ("en", "en"), ("sv", "auto")):
            with mock.patch.object(voice, "system_language", lambda: system): self.assertEqual(voice.own_language(), spoken)
        self.assertNotIn('"voice_language", "auto"', WINDOW)

    def test_which_voice(self):
        with mock.patch.object(voice, "system_language", lambda: "en"):
            for text, language in (("Hello", "en"), ("آپ کیسے ہیں؟ یہ ٹھیک ہے۔", "ur"), ("كيف حالك اليوم", "ar"), ("नमस्ते दुनिया", "hi"), ("Привет", "ru"), ("123", "en")): self.assertEqual(voice.language_of(text), language, text)
        with mock.patch.object(voice, "system_language", lambda: "de"): self.assertEqual(voice.language_of("Ihr Rechner läuft gut"), "de"); self.assertEqual(voice.language_of("This is the answer to your question"), "en")

    def test_signs_are_not_read(self):
        self.assertEqual(voice.spoken("## Title\n**Bold** and `code`, see [the page](https://a.b/c) or https://paksa.org/x?y=1\n\n- one\n- two → three 😀\n\n| a | b |\n|---|---|\n| 1 | 2 |"), "Title\nBold and code, see the page or paksa.org\none\ntwo ,  three\na, b\n1, 2")
        self.assertEqual(voice.spoken("× Internet: slow.\n   → Restart the router.\n! Speed: busy.\n✓ Fine: Disk."), "Internet: slow.\nRestart the router.\nSpeed: busy.\nFine: Disk.")
        self.assertNotIn("rm", voice.spoken("Do this:\n```\nrm x\n```\nDone")); self.assertNotIn("rm", voice.spoken("Do this:\n```\nrm x")); self.assertIn("snake_case", voice.spoken("the name snake_case")); self.assertIn("آپ", voice.spoken("**آپ**"))

    def test_whole_sentences_while_it_is_written(self):
        self.assertEqual(voice.cut("One. Two is 3.5 long. Thr"), ("One. Two is 3.5 long. ", "Thr")); self.assertEqual(voice.cut("یہ ایک ہے۔ دو"), ("یہ ایک ہے۔ ", "دو")); self.assertEqual(voice.cut("See:\n```\nx. "), ("", "See:\n```\nx. ")); self.assertEqual(voice.cut("not yet"), ("", "not yet"))

    def test_pauses(self):
        self.assertEqual(voice_engine.sentences("Hi, you! At 10:30 it is 3.5 degrees\n\n...\n"), [[("Hi", ","), ("you", "!")], [("At 10:30 it is 3.5 degrees", ".")]]); self.assertEqual(voice_engine.sentences("کیا؟ ہاں۔"), [[("کیا", "?")], [("ہاں", ".")]])
        table = {"^": [1], "$": [2], "_": [0], " ": [3], "a": [5], ".": [10], "?": [13]}; self.assertEqual(voice_engine.numbers([("a", "?"), ("a", ".")], lambda w: w + "§", table), [1, 0, 5, 0, 13, 0, 3, 0, 5, 0, 10, 0, 2])


class Talking(unittest.TestCase):
    def test_goodbye(self):
        farewell = {}; exec(next(line for line in WINDOW.splitlines() if line.startswith("FAREWELL")), {"re": re}, farewell); ends = farewell["FAREWELL"].fullmatch
        for text in ("Goodbye", "good bye", "Stop", "Okay, thank you, bye", "That's all", "خدا حافظ"): self.assertTrue(ends(text), text)
        for text in ("Stop the printer", "How do I say goodbye in Urdu", "thank you"): self.assertFalse(ends(text), text)

    def test_what_is_said_goes_the_same_way_as_what_is_typed(self):
        """So every action still asks for approval, with a click."""
        words = AI[AI.index("    def on_words"):AI.index("    def start_talk")]; self.assertIn("self.prompt.setPlainText(text)\n            self.send_message()", words); self.assertNotIn("approve", words + WINDOW)

    def test_nothing_goes_online_unless_chosen(self):
        for name in ("read_aloud", "toggle_voice_conversation", "toggle_voice_input"): body = AI[AI.index(f"    def {name}(self):"):]; self.assertTrue(re.match(r"    def \w+\(self\):\n        if self\.private_voice\(\):\n", body), name)
        self.assertIn("settings.value('voice_online', False, type=bool)", AI)

    def test_the_microphone_goes_off(self):
        self.assertIn("finally: mic.kill()", WINDOW); self.assertIn("self.talk.close()", AI[AI.index("    def closeEvent"):]); self.assertIn("self.talk.end()", AI[AI.index("    def leave_answer"):][:400]); self.assertIn("self.end() if self.missed > 1", WINDOW)

    def test_every_word_and_part_exists(self):
        packages = (ROOT / "config/packages.list").read_text(); pack = (ROOT / "scripts/package.sh").read_text()
        for name in ("whisper.cpp", "libonnxruntime1.23"): self.assertRegex(packages, rf"(?m)^{re.escape(name)}\s"); self.assertIn(name + ",", pack)
        for text in (WINDOW, VOICE, (LIB / "voice_engine.py").read_text()): ast.parse(text)


if __name__ == "__main__": unittest.main()
