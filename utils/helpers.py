import logging
import sys
import requests

import config

try:
    import torch
    _TORCH_OK = True
except ImportError:
    _TORCH_OK = False

def setup_logger(name="tva", level="INFO"):
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    h = logging.StreamHandler(sys.stdout)
    h.setFormatter(logging.Formatter(
        "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%H:%M:%S"))
    logger.addHandler(h)
    logger.propagate = False   # ust logger'a yukselme -> cift satir basma
    return logger

def seconds_to_mmss(seconds):
    seconds = max(0, int(round(seconds)))
    return f"{seconds // 60:02d}:{seconds % 60:02d}"

def _ollama_ps():
    try:
        r = requests.get(f"{config.OLLAMA_HOST}/api/ps", timeout=5)
        if r.status_code == 200:
            return r.json().get("models", [])
    except Exception:
        pass
    return []

def get_gpu_name():
    models = _ollama_ps()
    if models:
        names = ", ".join(m.get("name", "?") for m in models)
        return f"Ollama backend (yuklu: {names})"
    if _TORCH_OK and torch.cuda.is_available():
        return torch.cuda.get_device_name(0)
    return "bilinmiyor (Ollama sunucusuna erisilemedi)"

def get_gpu_memory_mb():
    models = _ollama_ps()
    if models:
        total_bytes = sum(m.get("size_vram", 0) for m in models)
        if total_bytes > 0:
            return total_bytes / (1024 ** 2)
    if _TORCH_OK and torch.cuda.is_available():
        return torch.cuda.max_memory_allocated(0) / (1024 ** 2)
    return 0.0

# QWEN3 / THINKING MODEL UYUMLULUGU
import re as _re

_THINK_BLOCK_RE = _re.compile(r"<think>.*?</think>", _re.DOTALL)
_THINK_OPEN_RE = _re.compile(r"<think>.*\Z", _re.DOTALL)

def strip_think(text: str) -> str:
    if not text:
        return text
    cleaned = _THINK_BLOCK_RE.sub("", text)
    cleaned = _THINK_OPEN_RE.sub("", cleaned)
    return cleaned.strip()