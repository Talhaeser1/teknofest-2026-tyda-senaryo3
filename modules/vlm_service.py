import base64
from typing import List, Optional
import cv2
import numpy as np
import requests

import config
from utils.helpers import setup_logger

logger = setup_logger("tva.vlm")

class VLMService:

    def __init__(self):
        self.ollama_url = config.OLLAMA_HOST
        self._multi_frame_ok: Optional[bool] = None  # lazy test sonucu
        logger.info("VLM (Ollama uzak) hazır: %s", self.ollama_url)

    def load(self):
        logger.info("VLM load() - uzak Ollama kullanılıyor, yerel yükleme yok.")

    def unload(self):
        logger.info("VLM unload() - uzak Ollama kullanılıyor, yerel boşaltma yok.")

    @staticmethod
    def _resize_frame(frame_bgr: np.ndarray) -> np.ndarray:
        h, w = frame_bgr.shape[:2]
        long_side = max(h, w)
        if long_side <= config.VLM_MAX_IMAGE_SIZE:
            return frame_bgr
        scale = config.VLM_MAX_IMAGE_SIZE / long_side
        return cv2.resize(frame_bgr, (int(w * scale), int(h * scale)))

    def preprocess(self, frame_bgr: np.ndarray) -> np.ndarray:
        return self._resize_frame(frame_bgr)

    @staticmethod
    def _encode_b64(frame_bgr: np.ndarray) -> str:
        ok, buf = cv2.imencode(".jpg", frame_bgr, [cv2.IMWRITE_JPEG_QUALITY, 85])
        if not ok:
            raise RuntimeError("Kare JPEG'e çevrilemedi")
        return base64.b64encode(buf.tobytes()).decode()

    def _build_single_prompt(self, motion_hint: str) -> str:
        prompt = "Bu karede ne görüyorsun? Talimatlardaki formatta cevap ver."
        if motion_hint:
            prompt = motion_hint + "\n\n" + prompt
        return prompt

    def _build_window_prompt(self, n_frames: int, start_ts: float,
                             end_ts: float, motion_hint: str,
                             prior_context: str = "") -> str:
        start_mm = f"{int(start_ts)//60:02d}:{int(start_ts)%60:02d}"
        end_mm = f"{int(end_ts)//60:02d}:{int(end_ts)%60:02d}"
        prompt = (
            f"Sana bir olay dizisinden {n_frames} ardışık kare gösteriyorum. "
            f"Kareler {start_mm}-{end_mm} arasından. "
            f"Bu süre içinde ne olduğunu talimatlardaki formatta özetle."
        )
        if prior_context:
            prompt = (
                f"BAĞLAM (az önce, {prior_context}). Bu bilgiyi hikayenin "
                f"akışını anlamak için kullan, ama kararını SADECE şimdi "
                f"gösterilen karelerdeki görsel kanıta göre ver - az önceki "
                f"olayı burada tekrar etme, sahne değişmiş olabilir.\n\n"
                + prompt
            )
        if motion_hint:
            prompt = motion_hint + "\n\n" + prompt
        return prompt

    # PUBLIC API
    def describe_frame(self, frame_bgr: np.ndarray, motion_hint: str = "") -> Optional[str]:
        frame_bgr = self._resize_frame(frame_bgr)
        try:
            return self._describe_single(frame_bgr, motion_hint)
        except Exception as e:
            logger.warning("VLM hatası (kare atlanıyor): %s", e)
            return None

    def describe_window(self, frames_bgr: List[np.ndarray], start_ts: float,
                        end_ts: float, motion_hint: str = "",
                        prior_context: str = "") -> Optional[str]:
        if not frames_bgr:
            return None
        if self._multi_frame_ok is None:
            self._multi_frame_ok = self._test_multi_frame_support()
        if not self._multi_frame_ok:
            logger.warning("Multi-frame desteklenmiyor; pencere atlanıyor.")
            return None
        frames_bgr = [self._resize_frame(f) for f in frames_bgr]
        try:
            return self._describe_multi(frames_bgr, start_ts, end_ts, motion_hint,
                                        prior_context)
        except Exception as e:
            logger.warning("VLM multi-frame hatası (pencere atlanıyor): %s", e)
            return None

    # OLLAMA İSTEKLERİ
    def _describe_single(self, frame_bgr: np.ndarray, motion_hint: str) -> str:
        b64 = self._encode_b64(frame_bgr)
        prompt = self._build_single_prompt(motion_hint)

        payload = {
            "model": config.VLM_MODEL_NAME,
            "system": config.VLM_SYSTEM_PROMPT,   # sistem talimatı ayrı role
            "prompt": prompt,
            "images": [b64],
            "stream": False,
            "options": {
                "temperature": config.VLM_TEMPERATURE,
                "num_predict": config.VLM_MAX_NEW_TOKENS,
            }
        }

        r = requests.post(
            f"{self.ollama_url}/api/generate",
            json=payload,
            timeout=120
        )
        r.raise_for_status()
        return r.json()["response"].strip()

    def _describe_multi(self, frames_bgr: List[np.ndarray], start_ts: float,
                        end_ts: float, motion_hint: str,
                        prior_context: str = "") -> str:
        b64_list = [self._encode_b64(f) for f in frames_bgr]
        prompt = self._build_window_prompt(len(b64_list), start_ts, end_ts,
                                           motion_hint, prior_context)

        payload = {
            "model": config.VLM_MODEL_NAME,
            "system": config.VLM_SYSTEM_PROMPT,   # sistem talimatı ayrı role
            "prompt": prompt,
            "images": b64_list,
            "stream": False,
            "options": {
                "temperature": config.VLM_TEMPERATURE,
                "num_predict": config.VLM_MAX_NEW_TOKENS,
            }
        }

        payload_mb = sum(len(b) for b in b64_list) / (1024 * 1024)
        logger.info("VLM multi-frame isteği: %d kare, ~%.2f MB payload",
                    len(b64_list), payload_mb)

        r = requests.post(
            f"{self.ollama_url}/api/generate",
            json=payload,
            timeout=300  # çok kare = daha uzun inference
        )
        r.raise_for_status()
        return r.json()["response"].strip()

    def _test_multi_frame_support(self) -> bool:
        try:
            tiny = np.zeros((64, 64, 3), dtype=np.uint8)
            b64 = self._encode_b64(tiny)
            payload = {
                "model": config.VLM_MODEL_NAME,
                "prompt": "test",
                "images": [b64, b64],
                "stream": False,
                "options": {"num_predict": 8},
            }
            r = requests.post(f"{self.ollama_url}/api/generate",
                              json=payload, timeout=60)
            r.raise_for_status()
            logger.info("Multi-frame destek testi: BAŞARILI")
            return True
        except Exception as e:
            logger.warning("Multi-frame destek testi başarısız: %s", e)
            return False