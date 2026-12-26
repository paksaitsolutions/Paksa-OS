"""Turns text into a natural voice, on this computer. Runs locked in (see private_voice.py): text comes in, sound goes out, one sentence after the other.

  voice_engine.py VOICE.onnx VOICE.json SPEED     text on standard input, each line is said as soon as it is there; 16-bit sound (one channel) on standard output
  voice_engine.py --basic LANGUAGE SPEED          the same with the simple voice of espeak-ng, which knows over 100 languages

espeak-ng says how the words are pronounced, and a small neural network (a Piper voice) makes the sound. Both libraries are Ubuntu's own."""
import array, ctypes, json, os, re, sys, unicodedata

ESPEAK, ONNX = "libespeak-ng.so.1", "libonnxruntime.so.1.23"
RATE = 22050
PAUSES = {"،": ",", "؛": ";", "؟": "?", "۔": ".", "।": ".", "。": ".", "、": ",", "，": ",", "？": "?", "！": "!", "：": ":", "；": ";", "…": "."}


def sentences(text):
    """The text in pieces that are said in one go: [[(words, pause), …], …]"""
    found = []
    for line in "".join(PAUSES.get(c, c) + (" " if c in PAUSES else "") for c in text).splitlines():
        parts = re.split(r"([.,;:!?]+)(?=[\s\"'”’»)\]]|$)", line); now, size = [], 0
        for words, pause in zip(parts[::2], parts[1::2] + ["."]):
            if not any(c.isalnum() for c in words): continue
            now.append((words.strip(), pause[0])); size += len(words)
            if pause[0] in ".!?" or size > 240: found.append(now); now, size = [], 0
        if now: found.append(now)
    return found


class Speech:
    """How words are pronounced."""
    def __init__(self, language):
        self.lib = ctypes.CDLL(ESPEAK); self.lib.espeak_TextToPhonemes.restype = ctypes.c_char_p; self.lib.espeak_TextToPhonemes.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_int, ctypes.c_int]
        self.rate = self.lib.espeak_Initialize(2, 200, None, 0)  # 2: gives the sound to us and plays nothing
        if self.rate <= 0 or self.lib.espeak_SetVoiceByName(language.encode()): raise SystemExit("This language is not there.")

    def phonemes(self, words):
        text = ctypes.create_string_buffer(words.encode()); place = ctypes.c_void_p(ctypes.addressof(text)); parts = []
        while place.value:
            parts.append((self.lib.espeak_TextToPhonemes(ctypes.byref(place), 1, 2) or b"").decode(errors="ignore"))
        return re.sub(r"\([a-z-]+\)", "", " ".join(parts)).strip()  # “(en)” only says that a word is English

    def basic(self, text, speed, write):
        """The simple voice."""
        heard = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.POINTER(ctypes.c_short), ctypes.c_int, ctypes.c_void_p)
        def got(sound, count, _event):
            if sound and count: write(ctypes.string_at(sound, count * 2))
            return 0
        self.keep = heard(got); self.lib.espeak_SetSynthCallback(self.keep); self.lib.espeak_SetParameter(1, round(165 * speed), 0); data = text.encode() + b"\0"
        self.lib.espeak_Synth(data, ctypes.c_size_t(len(data)), 0, 1, 0, 1, None, None); self.lib.espeak_Synchronize()


class Network:
    """The few functions of ONNX Runtime that a voice needs. Their places in its table never change (onnxruntime_c_api.h)."""
    PLACES = {"message": 2, "env": 3, "session": 7, "run": 9, "options": 10, "threads": 24, "tensor": 49, "data": 51, "count": 64, "shape": 65, "memory": 69, "free_status": 93, "free_value": 96, "free_shape": 99}

    def __init__(self, path, threads):
        class Base(ctypes.Structure): _fields_ = [("api", ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_uint32)), ("version", ctypes.c_void_p)]
        library = ctypes.CDLL(ONNX); library.OrtGetApiBase.restype = ctypes.POINTER(Base); table = library.OrtGetApiBase().contents.api(17)
        if not table: raise SystemExit("ONNX Runtime does not fit.")
        self.table = ctypes.cast(table, ctypes.POINTER(ctypes.c_void_p)); self.env, self.memory, self.session = self.new("env", 3, b"voice"), self.new("memory", 0, 0), None
        options = self.new("options"); self.call("threads", options, threads); self.session = self.new("session", self.env, path.encode(), options)

    def call(self, name, *values):
        given = [ctypes.c_void_p(v) if isinstance(v, int) and v > 0xffff else v for v in values]
        status = ctypes.CFUNCTYPE(ctypes.c_void_p)(self.table[self.PLACES[name]])
        status.restype = ctypes.c_void_p
        if wrong := status(*given): text = ctypes.CFUNCTYPE(ctypes.c_char_p, ctypes.c_void_p)(self.table[self.PLACES["message"]])(wrong); raise SystemExit(f"{name}: {(text or b'').decode(errors='replace')[:300]}")

    def new(self, name, *values): made = ctypes.c_void_p(); self.call(name, *values, ctypes.byref(made)); return made.value
    def free(self, name, value): ctypes.CFUNCTYPE(None, ctypes.c_void_p)(self.table[self.PLACES[name]])(value)

    def say(self, ids, scales):
        """The numbers of the sounds in, the sound out (from -1 to 1)."""
        INT64, FLOAT = 7, 1; tensors = []
        for data, shape, kind in ((array.array("q", ids), (1, len(ids)), INT64), (array.array("q", [len(ids)]), (1,), INT64), (array.array("f", scales), (3,), FLOAT)):
            size = len(data) * data.itemsize; buffer = (ctypes.c_char * size).from_buffer(data); dims = (ctypes.c_int64 * len(shape))(*shape)
            tensors.append((self.new("tensor", self.memory, buffer, ctypes.c_size_t(size), dims, ctypes.c_size_t(len(shape)), kind), buffer))
        names = (ctypes.c_char_p * 3)(b"input", b"input_lengths", b"scales"); given = (ctypes.c_void_p * 3)(*(t for t, _ in tensors)); wanted = (ctypes.c_char_p * 1)(b"output"); out = (ctypes.c_void_p * 1)()
        self.call("run", self.session, None, names, given, ctypes.c_size_t(3), wanted, ctypes.c_size_t(1), out)
        shape = self.new("shape", out[0]); count = ctypes.c_size_t(); self.call("count", shape, ctypes.byref(count)); data = self.new("data", out[0]); sound = array.array("f", ctypes.string_at(data, count.value * 4))
        self.free("free_shape", shape); self.free("free_value", out[0]); [self.free("free_value", t) for t, _ in tensors]
        return sound


def numbers(clauses, phonemes, table):
    """The sounds of a sentence as the numbers that the network knows. Sounds that it does not know are left out."""
    ids = [*table["^"], *table["_"]]
    for place, (words, pause) in enumerate(clauses):
        for sound in unicodedata.normalize("NFD", (" " if place else "") + phonemes(words) + pause):
            if sound in table: ids += [*table[sound], *table["_"]]
    return ids + table["$"]


def as_sound(samples):
    loudest = max(max(samples, default=0), -min(samples, default=0), .01); scale = 30000 / loudest
    return array.array("h", (int(s * scale) for s in samples)).tobytes()


def main():
    out = sys.stdout.buffer; lines = (line.decode(errors="replace").replace("\0", " ") for line in iter(sys.stdin.buffer.readline, b""))
    def write(data): out.write(data); out.flush()
    try:
        if sys.argv[1] == "--basic":
            speech = Speech(sys.argv[2])
            for line in lines:
                for clauses in sentences(line): speech.basic(" ".join(words + pause for words, pause in clauses), float(sys.argv[3]), write)
            return
        with open(sys.argv[2], encoding="utf-8") as f: about = json.load(f)
        speech, network = Speech(about["espeak"]["voice"]), Network(sys.argv[1], max(1, min(4, len(os.sched_getaffinity(0)))))
        made = about["inference"]; scales = [made["noise_scale"], made["length_scale"] / float(sys.argv[3]), made["noise_w"]]
        for line in lines:
            for clauses in sentences(line): write(as_sound(network.say(numbers(clauses, speech.phonemes, about["phoneme_id_map"]), scales)) + bytes(RATE // 5 * 2))
    except BrokenPipeError: os.dup2(os.open(os.devnull, os.O_WRONLY), 1)  # the listener stopped it


if __name__ == "__main__": main()
