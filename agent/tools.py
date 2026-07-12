import time
from dataclasses import dataclass, field
from typing import Callable, Dict, List

from utils.helpers import setup_logger

logger = setup_logger("tva.agent.tools")

@dataclass
class Tool:
    name: str
    description: str
    func: Callable
    kind: str = "aksiyon"   # "analiz" | "aksiyon" | "bilgi"

@dataclass
class ToolRegistry:
    _tools: Dict[str, Tool] = field(default_factory=dict)

    def register(self, tool: Tool):
        if tool.name in self._tools:
            logger.warning("Arac zaten kayitli, ustune yaziliyor: %s", tool.name)
        self._tools[tool.name] = tool
        logger.info("Arac kaydedildi: %s (%s)", tool.name, tool.kind)

    def has(self, name: str) -> bool:
        return name in self._tools

    def list_tools(self) -> List[Dict]:
        return [{"arac": t.name, "tur": t.kind, "aciklama": t.description}
                for t in self._tools.values()]

    def execute(self, name: str, **kwargs) -> Dict:
        if name not in self._tools:
            logger.error("Bilinmeyen arac cagrildi: %s", name)
            return {"arac": name, "durum": "hata",
                    "hata": f"'{name}' adinda kayitli arac yok"}

        tool = self._tools[name]
        t0 = time.time()
        try:
            result = tool.func(**kwargs)
            elapsed = time.time() - t0
            logger.info("Arac tamamlandi: %s (%.2f sn)", name, elapsed)
            return {"arac": name, "durum": "basarili",
                    "sure_sn": round(elapsed, 2), "sonuc": result}
        except Exception as e:  # noqa: BLE001 - ajan dusmemeli
            elapsed = time.time() - t0
            logger.error("Arac hatasi: %s -> %s", name, e)
            return {"arac": name, "durum": "hata",
                    "sure_sn": round(elapsed, 2), "hata": str(e)}