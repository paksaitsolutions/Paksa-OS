"""The private AI: only the right model is used, nothing it is told can reach a cloud, and long conversations fit."""
import hashlib, http.server, json, os, re, socketserver, sys, tempfile, threading, unittest, urllib.request
from pathlib import Path
from unittest import mock
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "overlay/usr/lib/paksa-ai"))
import private_ai as ai

DATA = os.urandom(5_000_000)
MODEL = {"label": "Light", "size": len(DATA), "sha256": hashlib.sha256(DATA).hexdigest(), "memory": 1, "least": 1, "about": ""}


class Answer:
    def __init__(self, data, status=200): self.data, self.status = data, status
    def __enter__(self): return self
    def __exit__(self, *_): pass
    def read(self, n): piece, self.data = self.data[:n], self.data[n:]; return piece


class Model(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.place = Path(d.name, "models"); self.dir = Path(d.name); self.asked = []
        for p in (mock.patch.dict(ai.MODELS, {"light": MODEL}), mock.patch.object(ai, "folder", lambda: str(self.place)), mock.patch.object(ai, "SHARED", str(self.dir / "shared")), mock.patch.object(ai.time, "sleep")):
            p.start(); self.addCleanup(p.stop)

    def reach(self, *answers):
        left = list(answers)
        def give(_model, start):
            self.asked.append(start); a = left.pop(0)
            if isinstance(a, Exception): raise a
            return a(start)
        return mock.patch.object(ai, "_reach", give)

    def test_a_broken_download_goes_on_where_it_was(self):
        with self.reach(lambda s: Answer(DATA[:2_000_000]), OSError("gone"), lambda s: Answer(DATA[s:], 206)): ai.download("light")
        self.assertEqual(self.asked, [0, 2_000_000, 2_000_000]); self.assertEqual(ai.installed(), ("light", str(self.place / "light.gguf"))); self.assertEqual((self.place / "light.gguf").read_bytes(), DATA)
        self.assertEqual(self.place.stat().st_mode & 0o777, 0o700)

    def test_a_site_that_starts_again_does_not_spoil_the_file(self):
        with self.reach(lambda s: Answer(DATA[:2_000_000]), lambda s: Answer(DATA)): ai.download("light")
        self.assertEqual((self.place / "light.gguf").read_bytes(), DATA)

    def test_another_file_is_never_used(self):
        with self.reach(lambda s: Answer(b"x" * len(DATA))), self.assertRaisesRegex(ai.Problem, "not the right one"): ai.download("light")
        self.assertIsNone(ai.installed()); self.assertFalse(list(self.place.glob("light*")))

    def test_more_than_was_expected_is_not_read(self):
        with self.reach(lambda s: Answer(DATA + b"more")): ai.download("light")
        self.assertEqual((self.place / "light.gguf").stat().st_size, len(DATA))

    def test_stop_keeps_what_is_there(self):
        with self.reach(lambda s: Answer(DATA)), self.assertRaises(ai.Stopped): ai.download("light", cancelled=lambda: True)
        self.assertIsNone(ai.installed()); self.assertGreater((self.place / "light.part").stat().st_size, 0)

    def test_gives_up_with_plain_words(self):
        with self.reach(*[OSError("no")] * 5), self.assertRaisesRegex(ai.Problem, "internet connection"): ai.download("light")

    def test_a_file_from_a_usb_stick(self):
        good, bad, other = self.dir / "good.gguf", self.dir / "bad.gguf", self.dir / "other"; good.write_bytes(DATA); bad.write_bytes(DATA[::-1]); other.write_bytes(b"no")
        for wrong in (bad, other):
            with self.assertRaises(ai.Problem): ai.bring(str(wrong))
            self.assertIsNone(ai.installed())
        self.assertEqual(ai.bring(str(good)), "light"); self.assertTrue(good.exists()); self.assertEqual(ai.installed()[0], "light")

    def test_the_administrators_model_is_found_and_not_removed(self):
        (self.dir / "shared").mkdir(); (self.dir / "shared/light.gguf").write_bytes(DATA); self.assertEqual(ai.installed()[1], str(self.dir / "shared/light.gguf"))
        with mock.patch.object(ai, "stop"): ai.remove()
        self.assertTrue(ai.installed())

    def test_the_pass_is_not_taken_to_another_site(self):
        follow = ai._Https(); request = urllib.request.Request("https://a.example/x", headers={"Authorization": "Bearer secret", "Range": "bytes=5-"})
        new = follow.redirect_request(request, None, 307, "", {}, "https://b.example/y"); self.assertNotIn("Authorization", new.headers); self.assertEqual(new.headers["Range"], "bytes=5-")
        with self.assertRaises(ai.Problem): follow.redirect_request(request, None, 307, "", {}, "http://b.example/y")

    def test_what_is_suggested(self):
        with mock.patch.dict(ai.MODELS, {"light": {**MODEL, "size": 1280835840, "least": 5.5}}):
            for (memory, cores, free), best in {(4, 4, 100): None, (8, 4, 100): "light", (16, 2, 100): "light", (16, 8, 100): "standard", (16, 8, 5): "light", (32, 16, 100): "strong", (32, 8, 100): "standard", (16, 8, 1): None}.items():
                self.assertEqual(ai.suggested(memory, cores, free), best, (memory, cores, free))


class Engine(unittest.TestCase):
    def test_is_locked_in(self):
        command = ai.locked_in("light", "/home/me/.local/share/paksa-ai/models/light.gguf", 4); shown = [command[i + 1] for i, c in enumerate(command) if c in ("--ro-bind", "--bind")]
        self.assertIn("--unshare-all", command); self.assertNotIn("--share-net", command); self.assertIn("--clearenv", command)
        self.assertEqual(shown, ["/usr", "/home/me/.local/share/paksa-ai/models/light.gguf", ai.meeting_place()])
        self.assertTrue(command[command.index("--host") + 1].endswith(".sock"))

    def test_is_installed_and_stays_out_of_backups(self):
        self.assertRegex((ROOT / "config/download.list").read_text(), r"(?m)^llama\.cpp-tools\b"); self.assertIn("llama.cpp-tools", (ROOT / "scripts/package.sh").read_text())
        self.assertIn("paksa-ai/models", (ROOT / "overlay/usr/bin/@OS_ID@-backup").read_text())
        self.assertIn("private_ai.py --serve", (ROOT / "overlay/usr/lib/systemd/user/@OS_ID@-private-ai.service").read_text())


class Conversation(unittest.TestCase):
    def test_pictures_and_notes(self):
        turns, note = ai.conversation([{"role": "user", "content": [{"type": "input_text", "text": "What is this?"}, {"type": "input_image", "image_url": "data:secret"}]}], lambda q: "- Backup: press the button")
        self.assertIn("cannot see pictures", turns[0]["content"]); self.assertIn("press the button", turns[0]["content"]); self.assertNotIn("data:secret", turns[0]["content"]); self.assertEqual(note, "")

    def test_long_conversations_fit_and_start_with_a_question(self):
        talk = [{"role": "user" if i % 2 == 0 else "assistant", "content": f"{i} " + "word " * 900} for i in range(41)]; starts = []
        for n in range(1, 42, 2):
            turns, _ = ai.conversation(talk[:n]); self.assertLessEqual(sum(ai.length(t["content"]) for t in turns), ai.ROOM); self.assertEqual(turns[0]["role"], "user"); self.assertEqual(turns[-1]["content"], talk[n - 1]["content"])
            starts.append(turns[0]["content"][:4])
        self.assertLess(len(set(starts)), 10)  # it does not forget a little with every question

    def test_one_text_that_is_too_long(self):
        for text in ("word " * 40000 + "What is this?", "لفظ " * 40000):
            turns, note = ai.conversation([{"role": "user", "content": text}]); self.assertLessEqual(ai.length(turns[0]["content"]), ai.ROOM); self.assertIn("too long", note); self.assertTrue(turns[0]["content"].endswith(text[-10:]))

    def test_the_answer_comes_through_the_socket(self):
        seen = {}
        class Handler(http.server.BaseHTTPRequestHandler):
            def address_string(self): return "x"
            def log_message(self, *_): pass
            def do_POST(self):
                seen.update(json.loads(self.rfile.read(int(self.headers["Content-Length"])))); self.send_response(200); self.end_headers()
                for event in seen["reply"] if "reply" in seen else [{"prompt_progress": {"total": 10, "processed": 5}}, {"choices": [{"delta": {"content": "Hel"}}]}, {"choices": [{"delta": {"content": "lo"}, "finish_reason": "stop"}]}]:
                    self.wfile.write(b"data: " + json.dumps(event).encode() + b"\n\n")
                if cut[0]: return
                self.wfile.write(b"data: [DONE]\n\n")
        cut = [False]
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"XDG_RUNTIME_DIR": d}):
            os.makedirs(ai.meeting_place()); server = socketserver.ThreadingUnixStreamServer(ai.door(), Handler); threading.Thread(target=server.serve_forever, daemon=True).start()
            said, read = [], []
            self.assertEqual(ai.ask([{"role": "user", "content": "Hi"}], "\nMore", said.append, read.append), "Hello"); self.assertEqual(said, ["Hel", "lo"]); self.assertEqual(read, [.5])
            self.assertEqual([m["role"] for m in seen["messages"]], ["system", "user"]); self.assertTrue(seen["messages"][0]["content"].endswith("More"))
            with self.assertRaises(ai.Stopped): ai.ask([{"role": "user", "content": "Hi"}], cancelled=lambda: True)
            cut[0] = True
            with self.assertRaisesRegex(ai.Problem, "in the middle"): ai.ask([{"role": "user", "content": "Hi"}])
            server.shutdown(); server.server_close()
            with self.assertRaisesRegex(ai.Problem, "stopped answering"): ai.ask([{"role": "user", "content": "Hi"}])


class PaksaAI(unittest.TestCase):
    TEXT = (ROOT / "overlay/usr/lib/paksa-ai/paksa_ai.py").read_text()

    def test_what_the_private_ai_heard_is_marked_and_a_cloud_is_never_a_fallback(self):
        send = self.TEXT[self.TEXT.index("    def send_message("):self.TEXT.index("    def on_chunk(")]
        self.assertIn("at_home = auth_type in ('private', 'ollama')", send); self.assertIn("'content': user_content, **({'local': True} if at_home else {})", send)
        self.assertRegex(send, r"elif provider == 'private':\n\s+pass"); self.assertLess(send.index("elif provider == 'private'"), send.index("auth_type = 'chatgpt'"))
        answer = self.TEXT[self.TEXT.index("    def on_success("):self.TEXT.index("    def on_failure(")]; self.assertIn("self.messages[-1].get('local')", answer)

    def test_the_cloud_never_gets_marked_messages(self):
        scope = {}; exec(self.TEXT[self.TEXT.index("def for_the_model"):self.TEXT.index("def _save_chat_session")], scope)
        self.assertEqual(scope["for_the_cloud"]([{"role": "user", "content": "secret", "local": True}, {"role": "user", "content": "hi"}]), [{"role": "user", "content": "hi"}])


if __name__ == "__main__": unittest.main()
