import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import List, Optional, Tuple

import config
from utils.helpers import setup_logger

logger = setup_logger("tva.caption_cleaner")

_CJK_RE = re.compile(
    r"[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af"
    r"\u0400-\u04ff\u0370-\u03ff\u0600-\u06ff\u0590-\u05ff]"
)

# olmasa bile) yakalar.
_TURKISH_WHITELIST_RE = re.compile(
    r"[^a-zA-ZçğıöşüÇĞİÖŞÜâîûÂÎÛ0-9 \t\n.,;:!?()\-–—'\"’‘“”…%/\\&@#*+=<>\[\]{}°]"
)

@dataclass
class Caption:
    timestamp: float
    text: str
    motion_ratio: float = 0.0
    category: str = ""        # VLM taksonomisi: DEVRILME, RUTIN, ... ("" = yok)

# VLM CIKTI PARSER'I
def parse_vlm_output(raw_text: str) -> Tuple[str, str]:
    text = (raw_text or "").strip()
    if not text:
        return "", ""
    norm = config.normalize_tr(text)

    # --- kategori ---
    category = ""
    m = re.search(r"kategori\s*[:\-]?\s*([a-z_]+)", norm)
    token = m.group(1) if m else ""
    if not token:
        # Etiketsiz varyant: ilk kelime dogrudan kategori olabilir
        first = norm.split()[0].strip(".,:;") if norm.split() else ""
        token = first
    if token:
        for cat in config.VLM_CATEGORIES:
            if token.startswith(cat.lower()):
                category = cat
                break

    # --- aciklama ---
    desc = ""
    m = re.search(r"aciklama\s*[:\-]?\s*", norm)
    if m:
        desc = text[m.end():]
        cut = re.search(r"kategori\s*[:\-]", config.normalize_tr(desc))
        if cut:
            desc = desc[:cut.start()]
    else:
        lines = [ln for ln in text.splitlines()
                 if not re.match(r"\s*kategori\b", config.normalize_tr(ln))]
        desc = " ".join(lines)

    desc = " ".join(desc.split()).strip(" \"'`-")
    if not desc and category:
        desc = f"{category} kategorisinde olay tespit edildi"
    return category, desc

# TEMIZLEYICI
class CaptionCleaner:

    def __init__(self):
        self.absurd_patterns = [
            # halusinasyon kaliplari
            "biberi", "havada tut", "dans ed", "dans yap",
            "silah kullan", "tuvalet kapis", "banyo kapis",
            "odun yak", "mikrofonlu", "konferans ver", "konusma yap",
            "kirmizi kutu", "kirmizi dikdortgen", "hareket tespit",
            "isaretli bolge", "isaretlenmis bolge", "dikdortgen icinde",
        ]
        self.occupation_words = [
            "polis memuru", "guvenlik gorevlisi", "otobus soforu",
            "kamyon soforu", "polis", "jandarma", "asker",
            "sef", "asci", "garson", "komi", "sofor",
            "muhendis", "teknisyen", "memur",
            "doktor", "hemsire", "saglikci",
            "itfaiyeci", "bekci", "ogretmen", "ogrenci",
        ]

    @staticmethod
    def _similarity(a: str, b: str) -> float:
        return SequenceMatcher(None, a.lower(), b.lower()).ratio()

    @staticmethod
    def _is_echo(text: str) -> bool:
        norm = config.normalize_tr(text)
        thr = getattr(config, "VLM_ECHO_SIMILARITY_THRESHOLD", 0.80)
        for phrase in getattr(config, "VLM_ECHO_SUSPECT_PHRASES", ()):
            if SequenceMatcher(None, norm, config.normalize_tr(phrase)).ratio() >= thr:
                return True
        return False

    @staticmethod
    def _remove_noise(text: str) -> str:
        cleaned = text
        for noise in config.CAPTION_NOISE_WORDS:
            cleaned = cleaned.replace(noise, "")
        return " ".join(cleaned.split()).strip()

    @staticmethod
    def _phrase_in(phrase: str, text: str) -> bool:
        words = text.split()
        return all(any(w.startswith(token) for w in words)
                   for token in phrase.split())

    @classmethod
    def _has_contradiction(cls, a: str, b: str) -> bool:
        a_low, b_low = config.normalize_tr(a), config.normalize_tr(b)
        for k1, k2 in config.CAPTION_CONTRADICTIONS:
            if (cls._phrase_in(k1, a_low) and cls._phrase_in(k2, b_low)) or \
               (cls._phrase_in(k2, a_low) and cls._phrase_in(k1, b_low)):
                return True
        return False

    def _is_absurd(self, text: str) -> bool:
        text_norm = config.normalize_tr(text)
        for pattern in self.absurd_patterns:
            if pattern in text_norm:
                return True
        if _CJK_RE.search(text) or _TURKISH_WHITELIST_RE.search(text):
            return True
        if len(text) < 5:
            return True
        return False

    def _replace_occupations(self, text: str) -> str:
        words = [(m.group(), m.start(), m.end())
                 for m in re.finditer(r"\w+", text, re.UNICODE)]
        if not words:
            return text
        normw = [config.normalize_tr(w) for w, _, _ in words]

        occs = sorted((config.normalize_tr(o) for o in self.occupation_words),
                      key=lambda o: -len(o.split()))
        used = [False] * len(words)
        spans = []
        for occ in occs:
            toks = occ.split()
            L = len(toks)
            for i in range(len(words) - L + 1):
                if any(used[i:i + L]):
                    continue
                if all(normw[i + j].startswith(toks[j]) for j in range(L)):
                    spans.append((words[i][1], words[i + L - 1][2]))
                    for j in range(L):
                        used[i + j] = True
        if not spans:
            return text

        spans.sort()
        out, last = [], 0
        for s, e in spans:
            out.append(text[last:s])
            out.append("kişi")
            last = e
        out.append(text[last:])
        result = "".join(out)
        return re.sub(r"kişi(\s+kişi)+", "kişi", result)

    def clean(self, captions: List[Caption]) -> List[Caption]:
        if not captions:
            return []

        # 1. Gurultu filtresi + asiri uzun metin kirpma
        stage1: List[Caption] = []
        for c in captions:
            text = self._remove_noise(c.text)
            if len(text) < 5:
                continue
            if len(text) > 300:
                text = text[:300].rsplit(" ", 1)[0]
            stage1.append(Caption(c.timestamp, text, c.motion_ratio, c.category))

        # 2. Sacma / meta-sizinti / CJK cikti filtreleme
        stage1_5: List[Caption] = []
        dropped_absurd = 0
        for c in stage1:
            if self._is_absurd(c.text):
                dropped_absurd += 1
                continue
            stage1_5.append(c)

        neutralized_echo = 0
        stage1_6: List[Caption] = []
        for c in stage1_5:
            if c.category not in ("BELIRSIZ", "") and self._is_echo(c.text):
                neutralized_echo += 1
                stage1_6.append(Caption(c.timestamp,
                                        "Sahnede net bir olay ayirt edilemedi",
                                        c.motion_ratio, "BELIRSIZ"))
            else:
                stage1_6.append(c)

        # 3. Meslek degistirme
        stage1_7 = [Caption(c.timestamp, self._replace_occupations(c.text),
                            c.motion_ratio, c.category)
                    for c in stage1_6]

        # 4. Tekrar eleme
        stage2: List[Caption] = []
        prev: Optional[Caption] = None
        dropped_dup = 0
        for c in stage1_7:
            if prev and self._similarity(prev.text, c.text) > config.CAPTION_SIMILARITY_THRESHOLD:
                dropped_dup += 1
                continue
            stage2.append(c)
            prev = c

        # 5. Celiski kontrolu
        stage3: List[Caption] = []
        dropped_conflict = 0
        for c in stage2:
            conflict = None
            for kept in stage3:
                if abs(kept.timestamp - c.timestamp) <= config.CAPTION_TEMPORAL_WINDOW \
                        and self._has_contradiction(kept.text, c.text):
                    conflict = kept
                    break
            if conflict:
                if c.motion_ratio > conflict.motion_ratio:
                    stage3.remove(conflict)
                    stage3.append(c)
                dropped_conflict += 1
                continue
            stage3.append(c)

        logger.info(
            "Caption temizleme: %d girdi -> %d cikti (%d gurultu, %d sacma, %d echo->belirsiz, %d tekrar, %d celiski elendi)",
            len(captions), len(stage3),
            len(captions) - len(stage1),
            dropped_absurd,
            neutralized_echo,
            dropped_dup, dropped_conflict,
        )
        return sorted(stage3, key=lambda x: x.timestamp)