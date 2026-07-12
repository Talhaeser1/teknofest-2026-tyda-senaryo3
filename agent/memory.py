import os
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import config
from utils.helpers import setup_logger

logger = setup_logger("tva.agent.memory")

@dataclass
class AnalysisRecord:
    kayit_no: int
    video: str
    zaman: str                 # analiz saati (HH:MM:SS)
    risk: str
    ozet: str
    olaylar: List[Dict] = field(default_factory=list)   # {"time","event","type"?}
    aksiyonlar: List[str] = field(default_factory=list)

class AgentMemory:

    def __init__(self, max_records: int = None):
        self.max_records = max_records or config.AGENT_MEMORY_SIZE
        self._records: List[AnalysisRecord] = []
        self._counter = 0

    def add(self, video_path: str, output: Dict) -> int:
        self._counter += 1
        rec = AnalysisRecord(
            kayit_no=self._counter,
            video=os.path.basename(video_path),
            zaman=time.strftime("%H:%M:%S"),
            risk=output.get("risk", "Bilinmiyor"),
            ozet=output.get("summary", ""),
            olaylar=list(output.get("events", [])),
            aksiyonlar=list(output.get("actions", [])),
        )
        self._records.append(rec)
        if len(self._records) > self.max_records:
            self._records.pop(0)
        logger.info("Bellek kaydi #%d eklendi: %s (risk: %s)",
                    rec.kayit_no, rec.video, rec.risk)
        return rec.kayit_no

    def is_empty(self) -> bool:
        return not self._records

    def last(self) -> Optional[AnalysisRecord]:
        return self._records[-1] if self._records else None

    def all_records(self) -> List[AnalysisRecord]:
        return list(self._records)

    def context_text(self, max_events_per_record: int = 8) -> str:
        if not self._records:
            return "Bellekte analiz kaydi yok."
        parts = []
        for r in self._records:
            lines = [f"KAYIT #{r.kayit_no} | video: {r.video} | "
                     f"analiz saati: {r.zaman} | risk: {r.risk}",
                     f"  Ozet: {r.ozet}"]
            for ev in r.olaylar[:max_events_per_record]:
                tur = f" [{ev.get('type')}]" if ev.get("type") else ""
                lines.append(f"  Olay {ev.get('time', '?')}{tur}: {ev.get('event', '')}")
            if len(r.olaylar) > max_events_per_record:
                lines.append(f"  (+{len(r.olaylar) - max_events_per_record} olay daha)")
            if r.aksiyonlar:
                lines.append("  Onerilen aksiyonlar: " + "; ".join(r.aksiyonlar))
            parts.append("\n".join(lines))
        return "\n\n".join(parts)