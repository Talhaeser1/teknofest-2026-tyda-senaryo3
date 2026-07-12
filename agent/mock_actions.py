import time
import uuid
from typing import Dict, List, Optional

from utils.helpers import setup_logger
from agent.tools import Tool, ToolRegistry

logger = setup_logger("tva.agent.mock")

def _now() -> str:
    return time.strftime("%H:%M:%S")

def _ok(mesaj: str, **extra) -> Dict:
    out = {"simulasyon": True, "zaman": _now(), "mesaj": mesaj}
    out.update(extra)
    return out

# MOCK FONKSIYONLAR
def guvenlik_birimi_bilgilendir(olay: str = "", risk: str = "",
                                konum: str = "kamera sahasi") -> Dict:
    logger.info("[MOCK] Guvenlik bilgilendirildi | risk=%s | %s", risk, olay[:60])
    return _ok(f"Guvenlik birimi bilgilendirildi (risk: {risk}, konum: {konum})",
               olay=olay)

def saglik_ekibi_cagir(olay: str = "", aciliyet: str = "acil") -> Dict:
    logger.info("[MOCK] Saglik ekibi cagrildi | aciliyet=%s", aciliyet)
    return _ok(f"Saglik ekibi cagrildi (aciliyet: {aciliyet})", olay=olay)

def itfaiye_bilgilendir(olay: str = "", konum: str = "kamera sahasi") -> Dict:
    logger.info("[MOCK] Itfaiye bilgilendirildi | %s", olay[:60])
    return _ok(f"Itfaiye ekibi bilgilendirildi (konum: {konum})", olay=olay)

def alarm_baslat(seviye: str = "yuksek") -> Dict:
    logger.info("[MOCK] Alarm baslatildi | seviye=%s", seviye)
    return _ok(f"Saha alarmi baslatildi (seviye: {seviye})")

def alan_tahliye_duyurusu(bolge: str = "kamera sahasi") -> Dict:
    logger.info("[MOCK] Tahliye duyurusu | bolge=%s", bolge)
    return _ok(f"Tahliye duyurusu yapildi (bolge: {bolge})")

def vardiya_amiri_bilgilendir(ozet: str = "") -> Dict:
    logger.info("[MOCK] Vardiya amiri bilgilendirildi")
    return _ok("Vardiya amiri bilgilendirildi", ozet=ozet[:200])

def olay_kaydi_olustur(video: str = "", risk: str = "",
                       ozet: str = "", olay_sayisi: int = 0) -> Dict:
    kayit_id = f"OLY-{uuid.uuid4().hex[:8].upper()}"
    logger.info("[MOCK] Olay kaydi olusturuldu: %s | risk=%s", kayit_id, risk)
    return _ok(f"Olay kaydi olusturuldu (no: {kayit_id})",
               kayit_id=kayit_id, video=video, risk=risk,
               olay_sayisi=olay_sayisi, ozet=ozet[:200])

def kamera_kaydi_isaretle(video: str = "",
                          zamanlar: Optional[List[str]] = None) -> Dict:
    zamanlar = zamanlar or []
    logger.info("[MOCK] Kamera kaydi isaretlendi: %s @ %s", video, zamanlar[:5])
    return _ok(f"{len(zamanlar)} zaman damgasi delil olarak isaretlendi",
               video=video, zamanlar=zamanlar)

# KAYIT YARDIMCISI
_MOCK_TOOLS = [
    ("guvenlik_birimi_bilgilendir", "Guvenlik birimine bildirim gonderir (mock)", guvenlik_birimi_bilgilendir),
    ("saglik_ekibi_cagir",          "Saglik ekibini olay yerine yonlendirir (mock)", saglik_ekibi_cagir),
    ("itfaiye_bilgilendir",         "Itfaiyeyi bilgilendirir (mock)", itfaiye_bilgilendir),
    ("alarm_baslat",                "Saha alarmini baslatir (mock)", alarm_baslat),
    ("alan_tahliye_duyurusu",       "Tahliye anonsu yapar (mock)", alan_tahliye_duyurusu),
    ("vardiya_amiri_bilgilendir",   "Vardiya amirine ozet iletir (mock)", vardiya_amiri_bilgilendir),
    ("olay_kaydi_olustur",          "Olayi kayit sistemine isler (mock)", olay_kaydi_olustur),
    ("kamera_kaydi_isaretle",       "Delil zaman damgalarini isaretler (mock)", kamera_kaydi_isaretle),
]

def register_all(registry: ToolRegistry):
    for name, desc, fn in _MOCK_TOOLS:
        registry.register(Tool(name=name, description=desc, func=fn, kind="aksiyon"))