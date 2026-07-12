import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import config
from utils.helpers import setup_logger, seconds_to_mmss

logger = setup_logger("tva.risk_engine")

_PUNKT = ".,:;!?()\"'"

@dataclass
class DetectedEvent:
    timestamp: float
    text: str
    category: str                        # risk kovasi: kritik/yuksek/orta/dusuk
    base_score: float
    vlm_category: str = ""               # VLM taksonomisi: DEVRILME, DUSME...
    end_timestamp: float = 0.0           # birlesik olaylarda araligin sonu
    occurrences: int = 1                 # kac tespit birlestirildi
    boosted: bool = False
    final_score: float = 0.0
    matched_keywords: List[str] = field(default_factory=list)

    def __post_init__(self):
        if self.end_timestamp < self.timestamp:
            self.end_timestamp = self.timestamp

    @property
    def time_mmss(self) -> str:
        return seconds_to_mmss(self.timestamp)

    @property
    def time_range(self) -> str:
        if self.occurrences > 1 and self.end_timestamp > self.timestamp:
            return f"{seconds_to_mmss(self.timestamp)}-{seconds_to_mmss(self.end_timestamp)}"
        return self.time_mmss

@dataclass
class RiskAssessment:
    level: str                                   # Kritik/Yüksek/Orta/Düşük/Normal
    total_score: float
    events: List[DetectedEvent] = field(default_factory=list)
    explanation: List[str] = field(default_factory=list)  # aciklanabilirlik

class RiskEngine:

    def __init__(self):
        self.rules = config.RISK_KEYWORDS
        self.cat_risk = config.VLM_CATEGORY_RISK
        self.neg_tokens = set(config.RISK_NEGATION_TOKENS)
        self.neg_window = config.RISK_NEGATION_WINDOW

    # ANAHTAR KELIME ESLESTIRME
    @staticmethod
    def _tokens(text_norm: str) -> List[str]:
        return [t.strip(_PUNKT) for t in text_norm.split()]

    _NEG_SUFFIXES = (
        "madan", "meden",      # -meden/-madan: "yapmadan gecti"
        "mayacak", "meyecek",  # olumsuz gelecek
        "mamis", "memis",      # olumsuz -mis'li gecmis
        "miyor", "muyor",      # olumsuz simdiki zaman (ı/ü normalize sonrasi i/u)
        "madi", "medi",        # olumsuz -di'li gecmis (bufsuz, "-maydi" ile karismaz)
        "maz", "mez",          # olumsuz genis zaman
        "mayan", "meyen",      # olumsuz sifat-fiil
    )

    def _is_negated(self, tokens: List[str], end_token_idx: int) -> bool:
        window = tokens[end_token_idx + 1: end_token_idx + 1 + self.neg_window]
        return any(
            t in self.neg_tokens or t.endswith(self._NEG_SUFFIXES)
            for t in window
        )

    def _suffix_negated(self, text_norm: str, char_end: int, kw: str) -> bool:
        check_pos = char_end - 2 if kw.endswith(("ma", "me")) else char_end
        remainder = text_norm[check_pos:check_pos + 10]
        if not remainder or remainder[0] == " ":
            return False
        return remainder.startswith(self._NEG_SUFFIXES)

    def _keyword_hits(self, text_norm: str) -> List[Tuple[str, float, str]]:
        tokens = self._tokens(text_norm)
        hits: List[Tuple[str, float, str]] = []
        for bucket, rule in self.rules.items():
            for kw in rule["keywords"]:
                if " " in kw:
                    idx = text_norm.find(kw)
                    if idx == -1:
                        continue
                    char_end = idx + len(kw)
                    end_idx = len(text_norm[:char_end].split()) - 1
                    kw_has_neg = any(t in self.neg_tokens for t in kw.split())
                else:
                    m = re.search(r"\b" + re.escape(kw), text_norm)
                    if not m:
                        continue
                    char_end = m.end()
                    end_idx = len(text_norm[:char_end].split()) - 1
                    kw_has_neg = kw in self.neg_tokens
                # "kask yok" gibi kelimeler olumsuzlugu icinde tasir -> atla
                if not kw_has_neg and (
                    self._is_negated(tokens, end_idx)
                    or self._suffix_negated(text_norm, char_end, kw)
                ):
                    logger.debug("Negation ile dusuruldu: '%s' @ %s", kw, text_norm[:60])
                    continue
                hits.append((bucket, rule["score"], kw))
        return hits

    def _bucket_from_score(self, score: float) -> str:
        if score >= 0.90:
            return "kritik"
        if score >= 0.65:
            return "yuksek"
        if score >= 0.40:
            return "orta"
        return "dusuk"

    def _match(self, text: str, vlm_category: str = "") -> Optional[Dict]:
        text_norm = config.normalize_tr(text)

        cat_score = self.cat_risk.get(vlm_category, 0.0)
        hits = self._keyword_hits(text_norm)
        kw_score = max((s for _, s, _ in hits), default=0.0)
        kw_list = [kw for _, s, kw in hits if s == kw_score] if hits else []

        score = max(cat_score, kw_score)
        if score < 0.15:          # Dusuk esiginin de altinda -> olay degil
            return None

        sources = []
        if cat_score > 0:
            sources.append(f"kategori:{vlm_category}")
        sources.extend(kw_list[:3])

        return {
            "score": score,
            "bucket": self._bucket_from_score(score),
            "keywords": sources,
        }

    # OLAY BIRLESTIRME
    @staticmethod
    def _merge_events(events: List[DetectedEvent]) -> List[DetectedEvent]:
        merged: List[DetectedEvent] = []
        for ev in events:
            key = ev.vlm_category or ev.category
            if merged:
                last = merged[-1]
                last_key = last.vlm_category or last.category
                if key == last_key and \
                        0 <= ev.timestamp - last.end_timestamp <= config.EVENT_MERGE_WINDOW:
                    last.end_timestamp = max(last.end_timestamp, ev.timestamp)
                    last.occurrences += 1
                    last.final_score = max(last.final_score, ev.final_score)
                    last.boosted = last.boosted or ev.boosted
                    if len(ev.text) > len(last.text):
                        last.text = ev.text        # en bilgilendirici aciklamayi tut
                    for kw in ev.matched_keywords:
                        if kw not in last.matched_keywords:
                            last.matched_keywords.append(kw)
                    continue
            merged.append(ev)
        return merged

    def assess(self, captions) -> RiskAssessment:
        events: List[DetectedEvent] = []

        for c in captions:
            vlm_cat = getattr(c, "category", "") or ""
            match = self._match(c.text, vlm_cat)
            if not match:
                continue
            events.append(DetectedEvent(
                timestamp=c.timestamp,
                text=c.text,
                category=match["bucket"],
                base_score=match["score"],
                vlm_category=vlm_cat,
                matched_keywords=match["keywords"],
            ))

        for i, ev in enumerate(events):
            ev.final_score = ev.base_score
            for other in events[:i]:
                if other.category == ev.category and \
                   0 < ev.timestamp - other.timestamp <= config.RISK_TEMPORAL_BOOST_WINDOW:
                    ev.final_score = min(1.0, ev.base_score * config.RISK_TEMPORAL_BOOST_FACTOR)
                    ev.boosted = True
                    break

        events = self._merge_events(events)

        # Toplam skor: en yuksek olay skoru esas alinir
        total = max((ev.final_score for ev in events), default=0.0)

        level = "Normal"
        for lvl, threshold in config.RISK_LEVEL_THRESHOLDS.items():
            if total >= threshold:
                level = lvl
                break

        explanation: List[str] = []
        for ev in events:
            boost_note = " (tekrar->boost)" if ev.boosted else ""
            occ_note = f" x{ev.occurrences}" if ev.occurrences > 1 else ""
            explanation.append(
                f"{ev.time_range}{occ_note}: [{ev.category}] "
                f"skor={ev.final_score:.2f}{boost_note} "
                f"(kaynak: {', '.join(ev.matched_keywords[:4]) or '-'})"
            )

        logger.info("Risk değerlendirmesi: %s (skor=%.2f, %d olay)",
                    level, total, len(events))
        return RiskAssessment(level=level, total_score=total,
                              events=events, explanation=explanation)