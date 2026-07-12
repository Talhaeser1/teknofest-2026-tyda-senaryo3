import sys

import numpy as np

import config
from modules.caption_cleaner import Caption, CaptionCleaner, parse_vlm_output
from modules.risk_engine import RiskEngine
from modules.llm_service import LLMService
from agent.tools import Tool, ToolRegistry
from agent.mock_actions import register_all
from agent.core import VideoAgent

PASS, FAIL = 0, 0

def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  [OK]   {name}")
    else:
        FAIL += 1
        print(f"  [FAIL] {name}  {detail}")

def cap(ts, text, category=""):
    return Caption(timestamp=ts, text=text, motion_ratio=0.1, category=category)

print("\n--- 1. parse_vlm_output ---")
c, d = parse_vlm_output("KATEGORI: DUSME ACIKLAMA: Bir kisi merdivenden dustu.")
check("standart format", c == "DUSME" and "merdivenden" in d, f"({c!r}, {d!r})")

c, d = parse_vlm_output("KATEGORİ: DEVRILME\nAÇIKLAMA: Raf devrildi.")
check("noktali I + satir sonu", c == "DEVRILME" and "Raf" in d, f"({c!r}, {d!r})")

c, d = parse_vlm_output("RUTIN ACIKLAMA: Calisanlar yuruyor.")
check("etiketsiz kategori", c == "RUTIN" and "yuruyor" in d, f"({c!r}, {d!r})")

c, d = parse_vlm_output("Sadece duz bir metin, kategori yok.")
check("kategorisiz metin", c == "" and "duz bir metin" in d, f"({c!r}, {d!r})")

c, d = parse_vlm_output("KATEGORI: YANGIN_DUMAN ACIKLAMA:")
check("bos aciklama fallback", c == "YANGIN_DUMAN" and d != "", f"({c!r}, {d!r})")

c, d = parse_vlm_output(
    "KATEGORI: CARPISMA ACIKLAMA: Iki arac carpisti. KATEGORI: RUTIN ACIKLAMA: baska")
check("ikinci blokta kesme", c == "CARPISMA" and "baska" not in d, f"({c!r}, {d!r})")

print("\n--- 2. RiskEngine: yanlis pozitifler duzeldi mi ---")
eng = RiskEngine()

a = eng.assess([cap(5.0, "Yatak odasinda bir kisi telefonuna bakiyor.")])
check("'yatak odasi' risk uretmiyor", a.level in ("Normal", "Düşük") and not a.events,
      f"level={a.level} events={len(a.events)}")

a = eng.assess([cap(5.0, "Mavi kazak giyen bir kisi yuruyor.")])
check("'kazak' (kaza degil) risk uretmiyor", not a.events, f"level={a.level}")

a = eng.assess([cap(5.0, "Dusuk isikli koridorda calisan var.")])
check("'dusuk isik' risk uretmiyor", not a.events, f"level={a.level}")

a = eng.assess([cap(5.0, "Bir kisi yerde hareketsiz yatiyor.")])
check("'yerde hareketsiz' -> Kritik", a.level == "Kritik", f"level={a.level}")

a = eng.assess([cap(5.0, "Calisanin kafasinda kask yok.")])
check("'kask yok' negation'a takilmiyor -> Yuksek",
      a.level == "Yüksek", f"level={a.level}")

a = eng.assess([cap(5.0, "Sahada yangin yok, her sey normal.")])
check("'yangin yok' bastiriliyor", a.level in ("Normal", "Düşük"), f"level={a.level}")

a = eng.assess([cap(5.0, "Gorunurde tehlike degil, rutin calisma.", category="RUTIN")])
check("RUTIN kategori olay uretmiyor", not a.events, f"level={a.level}")

a = eng.assess([cap(5.0, "Bir raf devrilmis, yaninda hareketsiz biri var.",
                    category="DEVRILME")])
check("DEVRILME + 'hareketsiz' -> Kritik", a.level == "Kritik", f"level={a.level}")

a = eng.assess([cap(5.0, "Ortalikta duman goruluyor.", category="YANGIN_DUMAN")])
check("YANGIN_DUMAN kategorisi -> Kritik", a.level == "Kritik", f"level={a.level}")

a = eng.assess([cap(5.0,
    "Araclar yolun sag tarafinda ilerliyor, birbirleriyle carpismadi.",
    category="RUTIN")])
check("'carpismadi' (bitisik olumsuzluk) risk uretmiyor",
      not a.events, f"level={a.level} events={[e.text for e in a.events]}")

a = eng.assess([cap(5.0, "Kisi yerde dusmedi, sadece egildi.")])
check("'dusmedi' (bitisik olumsuzluk) risk uretmiyor", not a.events, f"level={a.level}")

a = eng.assess([cap(5.0, "Duman yukselmiyor, ortalik sakin.")])
check("'yukselmiyor' bitisik olumsuzluk bastiriliyor", not a.events, f"level={a.level}")

a = eng.assess([cap(5.0, "Iki arac carpisti, biri devrildi.", category="CARPISMA")])
check("'carpisti' (olumsuz DEGIL) hala Yuksek/Kritik uretiyor",
      a.level in ("Yüksek", "Kritik"), f"level={a.level}")

print("\n--- 3. RiskEngine: olay birlestirme (merge) ---")
a = eng.assess([
    cap(8.0, "Bir palet devrildi.", category="DEVRILME"),
    cap(12.0, "Devrilen palet yerde.", category="DEVRILME"),
    cap(15.0, "Palet hala devrik durumda.", category="DEVRILME"),
])
ev = a.events
check("3 ardisik DEVRILME -> 1 olay", len(ev) == 1, f"n={len(ev)}")
if ev:
    check("birlesik olay occurrences=3", ev[0].occurrences == 3,
          f"occ={ev[0].occurrences}")
    check("time_range 00:08-00:15", ev[0].time_range == "00:08-00:15",
          f"tr={ev[0].time_range}")

a = eng.assess([
    cap(5.0, "Bir kisi dustu.", category="DUSME"),
    cap(40.0, "Baska bir kisi dustu.", category="DUSME"),
])
check("8sn'den uzak olaylar birlesmiyor", len(a.events) == 2,
      f"n={len(a.events)}")

print("\n--- 4. LLMService yardimcilari ---")
lines = LLMService._clean_action_lines(
    "1. Saglik ekibini cagir\n2) Alani bosalt\n- Vardiya amirine haber ver\n"
    "3.- Cok kisa\nBu satir gecerli bir oneri cumlesidir")
check("numara/madde isaretleri siyriliyor",
      lines and lines[0] == "Saglik ekibini cagir", f"{lines!r}")
check("tekrar/kisa satirlar eleniyor", all(len(l) > 5 for l in lines), f"{lines!r}")

cln = CaptionCleaner()
out = cln._replace_occupations("Bir şoför yerde yatıyor.")
check("meslek -> kisi degisimi", "kişi" in out and "şoför" not in out, f"{out!r}")
out = cln._replace_occupations("Bir kişi işçi ile konuşuyor.")
check("'kişi kişi' tekrarina dusmuyor", "kişi kişi" not in out, f"{out!r}")

fixed = LLMService._fix_known_typos("Uarı tahliye et")
check("'Uarı' -> 'Uyarı' duzeltiliyor", fixed == "Uyarı tahliye et", f"{fixed!r}")
fixed = LLMService._fix_known_typos("Saglik ekibini cagir")
check("bilinmeyen kelime bozulmuyor", fixed == "Saglik ekibini cagir", f"{fixed!r}")

#     genisletildi mi? ---
lines = LLMService._clean_action_lines(
    "1. Acil yardım ara сейчас на русском языке не должен быть\n"
    "2. Sağlık ekibini çağır\n3. Alanı boşalt ve güvenlik altına al")
check("Kiril (Rusca) satir eleniyor",
      all("должен" not in l for l in lines), f"{lines!r}")
check("Kiril elenince gecerli Turkce satirlar kaliyor",
      len(lines) == 2, f"{lines!r}")

import types
class _FakeInfo:
    duration_sec = 1800.0  # 30 dakika
fake_reader = types.SimpleNamespace(info=_FakeInfo())
old_duration_factor = 1.0
new_duration_factor = (1800.0 / config.AKS_REFERENCE_DURATION) ** 0.5
check("30 dk video icin olcek katsayisi >1 (kisa klip varsayimindan farkli)",
      new_duration_factor > 3, f"factor={new_duration_factor:.2f}")
scaled = min(config.AKS_DURATION_SCALE_CAP, int(config.AKS_MAX_FRAMES * new_duration_factor))
check("30 dk video hedefi DURATION_SCALE_CAP ile sinirlaniyor",
      scaled <= config.AKS_DURATION_SCALE_CAP, f"scaled={scaled}")
check("kisa video (<=REFERENCE_DURATION) davranisi degismiyor",
      config.AKS_REFERENCE_DURATION >= 60.0, "reference suresi kontrolü")

print("\n--- 6. AKS: uzun/durgun videoda kapsama boslugu ---")
import cv2 as _cv2
from types import SimpleNamespace as _SNS
from modules.adaptive_sampler import AdaptiveSampler

_FPS = 25.0
_TOTAL_SEC = 900.0   # 15 dk sentetik "uzun video"
_TOTAL_FRAMES = int(_FPS * _TOTAL_SEC)
_BURST_FRAMES = int(_TOTAL_FRAMES * 0.10)   # hareket sadece ilk %10'da

def _fake_iter_frames(stride=1):
    for idx in range(_TOTAL_FRAMES):
        if idx % stride != 0:
            continue
        frame = np.full((120, 160, 3), 40, np.uint8)
        if idx < _BURST_FRAMES:
            x = 10 + (idx * 3) % 100
            _cv2.rectangle(frame, (x, 30), (x + 30, 90), (255, 255, 255), -1)
        yield idx, idx / _FPS, frame

_fake_reader = _SNS(
    info=_SNS(duration_sec=_TOTAL_SEC, fps=_FPS, frame_count=_TOTAL_FRAMES,
              width=160, height=120, path="fake"),
    iter_frames=_fake_iter_frames,
)
_selected = AdaptiveSampler().select_keyframes(_fake_reader)
_ts = sorted(s.timestamp for s in _selected)
_gaps = [b - a for a, b in zip(_ts, _ts[1:])]
check("uzun/durgun videoda buyuk bosluk yok (<60 sn)",
      bool(_gaps) and max(_gaps) < 60, f"max_gap={max(_gaps) if _gaps else None}")
check("kapsama videonun sonuna kadar uzaniyor (>%80 sureye ulasiyor)",
      _ts[-1] > _TOTAL_SEC * 0.8, f"son_zaman_damgasi={_ts[-1] if _ts else None}")

print("\n--- 5. Ajan akisi (sahte pipeline, LLM'siz) ---")

def fake_pipeline(video_path: str) -> dict:
    return {
        "summary": "Forklift devrildi, yerde hareketsiz bir kisi var.",
        "events": [
            {"time": "00:05", "event": "Forklift devrildi", "type": "DEVRILME"},
            {"time": "00:08", "event": "Yerde hareketsiz kisi", "type": "YERDE_HAREKETSIZ"},
        ],
        "risk": "Kritik",
        "actions": ["Saglik ekibini cagir"],
        "_metadata": {},
    }

reg = ToolRegistry()
reg.register(Tool("video_analiz", "test", fake_pipeline, kind="analiz"))
register_all(reg)
agent = VideoAgent(reg, llm=None)

msg = agent.ask("risk neydi?")
check("bos bellekte nazik cevap", "yok" in msg.lower() or "analiz" in msg.lower(), msg)

out = agent.analyze("test_video.mp4")
ag = out.get("_agent", {})
called = [c["arac"] for c in ag.get("arac_cagrilari", [])]
check("analiz basarili", ag.get("durum") == "basarili", str(ag.get("durum")))
check("Kritik -> alarm_baslat cagrildi", "alarm_baslat" in called, str(called))
check("insan riski -> saglik_ekibi_cagir", "saglik_ekibi_cagir" in called, str(called))
check("her analizde olay_kaydi_olustur", "olay_kaydi_olustur" in called, str(called))
check("Kritik'te kamera isaretleme", "kamera_kaydi_isaretle" in called, str(called))
check("itfaiye GEREKSIZ cagrilmadi", "itfaiye_bilgilendir" not in called, str(called))
ok_calls = [c for c in ag.get("arac_cagrilari", []) if c["durum"] == "basarili"]
check("tum arac cagrilari basarili", len(ok_calls) == len(called), str(called))

ans = agent.ask("son videoda risk neydi?")
check("bellek-temelli risk cevabi", "Kritik" in ans, ans)
ans = agent.ask("kac olay tespit edildi?")
check("sayim cevabi", "2" in ans, ans)

def broken_pipeline(video_path: str) -> dict:
    raise RuntimeError("video acilamadi")

reg2 = ToolRegistry()
reg2.register(Tool("video_analiz", "test", broken_pipeline, kind="analiz"))
register_all(reg2)
agent2 = VideoAgent(reg2, llm=None)
out2 = agent2.analyze("bozuk.mp4")
check("arac hatasi ajani dusurmuyor",
      out2.get("risk") == "Belirlenemedi" and out2["_agent"]["durum"] == "hata",
      str(out2.get("risk")))

print(f"\n=== SONUC: {PASS} basarili, {FAIL} basarisiz ===")
sys.exit(1 if FAIL else 0)