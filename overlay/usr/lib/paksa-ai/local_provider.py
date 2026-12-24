"""Optional loopback-only Ollama provider helpers for Paksa AI."""
import json
import urllib.request

OLLAMA_TAGS_URL = "http://127.0.0.1:11434/api/tags"

def parse_local_models(payload):
    if not isinstance(payload, dict) or not isinstance(payload.get("models"), list):
        raise ValueError("Ollama returned an unexpected model list.")
    names = []
    for item in payload["models"]:
        if isinstance(item, dict):
            name = item.get("name")
            if isinstance(name, str) and 0 < len(name) <= 160 and name not in names:
                names.append(name)
    return names

def list_local_models(timeout=5):
    request = urllib.request.Request(OLLAMA_TAGS_URL, headers={"Accept": "application/json"}, method="GET")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(request, timeout=timeout) as response:
        if response.status != 200:
            raise RuntimeError("Ollama did not return a successful model-list response.")
        payload = json.loads(response.read(1024 * 1024).decode("utf-8"))
    return parse_local_models(payload)

def recommend_local_model(total_ram_gb=None):
    if total_ram_gb is None:
        try:
            with open("/proc/meminfo", "r", encoding="utf-8") as source:
                line = next(line for line in source if line.startswith("MemTotal:"))
            total_ram_gb = int(line.split()[1]) / 1024 / 1024
        except (OSError, StopIteration, ValueError, IndexError):
            total_ram_gb = 8
    if total_ram_gb < 8:
        return "qwen2.5:3b (lightweight starting point; performance may be limited)"
    if total_ram_gb < 16:
        return "qwen2.5:3b or 7b (quantized)"
    if total_ram_gb < 32:
        return "qwen2.5:7b or 14b (quantized)"
    return "qwen2.5:14b or 32b (quantized; GPU memory also matters)"

def build_ollama_payload(model, messages, instructions):
    if not isinstance(model, str) or not model.strip() or len(model) > 160:
        raise ValueError("Choose a valid local Ollama model name.")
    if not isinstance(messages, list) or len(messages) > 1000:
        raise ValueError("The conversation is too large for the local model request.")
    converted = [{"role": "system", "content": str(instructions)[:120000]}]
    total = 0
    for item in messages:
        if not isinstance(item, dict) or item.get("role") not in ("user", "assistant"):
            continue
        content = item.get("content", "")
        if isinstance(content, list):
            parts = []
            for part in content:
                if not isinstance(part, dict):
                    continue
                if part.get("type") == "input_text" and isinstance(part.get("text"), str):
                    parts.append(part["text"])
                elif part.get("type") == "input_image":
                    parts.append("[Image attachment omitted: local Ollama image support is not enabled in this integration.]")
            content = "\n".join(parts)
        if not isinstance(content, str):
            content = str(content)
        total += len(content)
        if total > 500000:
            raise ValueError("Conversation text exceeds the local provider context limit.")
        converted.append({"role": item["role"], "content": content})
    return {"model": model.strip(), "messages": converted, "stream": True, "options": {"num_predict": 2048}}
