import re
from typing import List, Optional
import requests

import config
from utils.helpers import setup_logger, strip_think

logger = setup_logger("tva.llm")

_CJK_PATTERN = re.compile(
    r"[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af"  # Cince/Japonca/Korece
    r"\u0400-\u04ff"                              # Kiril (Rusca vb.)
    r"\u0370-\u03ff"                              # Yunanca
    r"\u0600-\u06ff\u0590-\u05ff]"                # Arapca / Ibranice
)
_FOREIGN_CHAR_RE = _CJK_PATTERN

# alfabeye karsi kor kalir, beyaz liste kalmaz.
# dusurulmesine yol aciyordu ("hâlâ", "personel’in" vb.).
_TURKISH_WHITELIST_RE = re.compile(
    r"[^a-zA-ZçğıöşüÇĞİÖŞÜâîûÂÎÛ0-9 \t\n.,;:!?()\-–—'\"’‘“”…%/\\&@#*+=<>\[\]{}°]"
)

def _has_non_turkish_output(text: str) -> bool:
    return bool(_TURKISH_WHITELIST_RE.search(text))

_LANG_LOCK = (
    "\n\nDİL KURALI (EN ÖNEMLİ):\n"
    "Cevabın tamamen Türkçe olmalı. Sadece şu harfleri kullan: "
    "a b c ç d e f g ğ h ı i j k l m n o ö p r s ş t u ü v y z "
    "ve büyükleri. Çince, İngilizce, Korece, Rusça karakter ASLA "
    "kullanma. Emin değilsen basit Türkçe yaz."
)

class LLMService:

    def __init__(self):
        self.ollama_url = config.OLLAMA_HOST
        logger.info("LLM (Ollama uzak) hazır: %s", self.ollama_url)

    def load(self):
        logger.info("LLM load() - uzak Ollama kullanılıyor, yerel yükleme yok.")

    def unload(self):
        logger.info("LLM unload() - uzak Ollama kullanılıyor, yerel boşaltma yok.")

    def _generate(self, system: str, user: str, max_retries: int = 3) -> Optional[str]:
        
        current_system = system
        current_user = user
        
        for attempt in range(max_retries):
            try:
                payload = {
                    "model": config.LLM_MODEL_NAME,
                    "system": current_system,
                    "prompt": current_user,
                    "stream": False,
                    "options": {
                        "temperature": config.LLM_TEMPERATURE,
                        "num_predict": config.LLM_MAX_NEW_TOKENS,
                    }
                }

                r = requests.post(
                    f"{self.ollama_url}/api/generate",
                    json=payload,
                    timeout=120
                )
                r.raise_for_status()
                result_text = strip_think(r.json()["response"].strip())

                # Katman 2: [12] Ji vd. 2025 - post-hoc language validation
                # (beyaz liste: Turkce disi HERHANGI bir karakter -> retry)
                if _has_non_turkish_output(result_text):
                    logger.warning(
                        "LLM cevabında Türkçe dışı karakter tespit edildi (deneme %d/%d). "
                        "İlk 80 karakter: %s", attempt + 1, max_retries, result_text[:80]
                    )
                    
                    # Retry: daha agresif dil kilidi ekle
                    current_system = system + (
                        "\n\nKESİNLİKLE ÇİNCE YAZMA! "
                        "Sadece Türkçe harfler kullan. "
                        "Bu son uyarıdır."
                    )
                    current_user = user + (
                        "\n\nUYARI: Önceki cevabın Çinceydi. "
                        "Şimdi sadece TÜRKÇE yaz."
                    )
                    continue  # bir sonraki denemeye geç
                
                # Başarılı - CJK yok
                logger.info("LLM başarılı yanıt (deneme %d)", attempt + 1)
                return result_text
                
            except Exception as e:
                logger.warning("LLM üretim hatası (deneme %d): %s", attempt + 1, e)
                if attempt == max_retries - 1:
                    return None
                continue
        
        # Tüm denemeler başarısız
        logger.error("LLM %d denemede de CJK karakter üretti, fallback devrede", max_retries)
        return None

    def answer(self, system: str, user: str) -> Optional[str]:
        return self._generate(system, user)

    _KNOWN_MODEL_TYPOS = {
        "uarı": "uyarı",
    }

    @classmethod
    def _fix_known_typos(cls, text: str) -> str:
        words = text.split(" ")
        if words and words[0].lower() in cls._KNOWN_MODEL_TYPOS:
            fixed = cls._KNOWN_MODEL_TYPOS[words[0].lower()]
            if words[0].isupper() or words[0][:1].isupper():
                fixed = fixed.capitalize()
            words[0] = fixed
        return " ".join(words)

    @staticmethod
    def _clean_action_lines(raw_text: str) -> List[str]:
        clean: List[str] = []
        for line in raw_text.split("\n"):
            a = line.strip()
            if not a:
                continue
            a = a.strip("-•*·—>→ \t")
            a = re.sub(r"^\d+\s*[.)\-:]?\s*", "", a).strip()
            if not a:
                continue
            a = LLMService._fix_known_typos(a)
            if _has_non_turkish_output(a):
                logger.warning("Action Türkçe dışı karakter içeriyor, atlandı: %s", a[:60])
                continue
            if not (5 < len(a) < 100):
                continue
            if any(a.lower() == c.lower() for c in clean):
                continue
            clean.append(a)
        return clean[:4]

    def summarize(self, events, risk_level: str) -> str:
        if not events:
            return "Videoda kayda değer bir olay tespit edilmemiştir; sahne normal seyrindedir."

        event_lines = "\n".join(
            f"- {getattr(ev, 'time_range', ev.time_mmss)}"
            + (f" [{ev.vlm_category}]" if getattr(ev, "vlm_category", "") else "")
            + f": {ev.text}"
            for ev in events
        )
        system = (
            "Sen bir iş güvenliği operatör asistanısın. Sana zaman damgalı "
            "olay listesi verilecek. Bunları 2-3 cümlelik, sade ve net bir "
            "Türkçe paragrafta özetle. Yeni bilgi EKLEME, sadece verilenleri "
            "özetle. Operatörün hızlı karar almasını sağlayacak şekilde yaz."
            + _LANG_LOCK
        )
        user = f"Risk seviyesi: {risk_level}\nOlaylar:\n{event_lines}\n\nÖzet paragrafı yaz:"

        result = self._generate(system, user)
        if result:
            return result

        # Fallback
        first = events[0]
        return (f"Videoda {first.time_mmss} itibarıyla başlayan olay dizisi tespit edilmiştir. "
                f"Toplam {len(events)} olay kaydedilmiş olup risk seviyesi {risk_level} "
                f"olarak değerlendirilmiştir.")

    def suggest_actions(self, events, risk_level: str) -> List[str]:
        if risk_level == "Normal" or not events:
            return config.DEFAULT_ACTIONS["Normal"]

        event_lines = "\n".join(
            f"- {getattr(ev, 'time_range', ev.time_mmss)}"
            + (f" [{ev.vlm_category}]" if getattr(ev, "vlm_category", "") else "")
            + f": {ev.text}"
            for ev in events[:5]
        )
        system = (
            "Sen bir Türk iş güvenliği karar destek sistemisin. "
            "Verilen olay listesine bakıp operatöre 2-4 kısa aksiyon "
            "önerisi üretirsin.\n\n"
            "BİÇİM KURALLARI:\n"
            "- Her satıra tek öneri.\n"
            "- Emir kipinde: çağır, uyar, izle, kapat, tahliye et.\n"
            "- Numara, madde işareti, tire kullanma.\n"
            "- Her öneri 3-8 kelime arası."
            + _LANG_LOCK
        )
        user = f"Risk seviyesi: {risk_level}\nOlaylar:\n{event_lines}\n\nAksiyon önerileri:"

        result = self._generate(system, user)
        if result:
            clean_actions = self._clean_action_lines(result)

            if len(clean_actions) >= 2:
                return clean_actions

            logger.warning(
                "Yeterli temiz Türkçe action üretilemedi (%d), fallback aktif",
                len(clean_actions)
            )

        return config.DEFAULT_ACTIONS.get(risk_level, config.DEFAULT_ACTIONS["Orta"])