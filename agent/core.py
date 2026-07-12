from typing import Callable, Dict, List, Optional, Set, Tuple

import config
from utils.helpers import setup_logger
from agent.tools import ToolRegistry
from agent.memory import AgentMemory

logger = setup_logger("tva.agent")

_INSAN_RISKI = {"YERDE_HAREKETSIZ", "DUSME", "DEVRILME", "CARPISMA", "KAVGA_PANIK"}

class VideoAgent:

    def __init__(self, registry: ToolRegistry,
                 llm=None, memory: Optional[AgentMemory] = None):
        self.tools = registry
        self.llm = llm                      # LLMService veya None (offline mod)
        self.memory = memory or AgentMemory()
        logger.info("Ajan hazir. Kayitli araclar: %s",
                    [t["arac"] for t in registry.list_tools()])

    # 1. PLANLAMA
    def plan(self, video_path: str, user_query: str = "") -> List[Dict]:
        steps = [
            {"adim": 1, "eylem": "video_analiz",
             "aciklama": "Videoyu pipeline ile analiz et "
                         "(ornekleme -> hareket -> VLM -> temizlik -> risk -> LLM)"},
            {"adim": 2, "eylem": "arac_secimi",
             "aciklama": "Risk seviyesi ve olay kategorilerine gore "
                         "mudahale araclarini sec"},
            {"adim": 3, "eylem": "araclari_calistir",
             "aciklama": "Secilen mock aksiyon fonksiyonlarini cagir"},
            {"adim": 4, "eylem": "bellege_kaydet",
             "aciklama": "Analizi ajan bellegine isle (sonraki sorular icin)"},
        ]
        if user_query:
            steps.append({"adim": 5, "eylem": "soru_cevapla",
                          "aciklama": f"Kullanici sorusunu cevapla: {user_query[:80]}"})
        return steps

    # 2. ANA AKIS
    def analyze(self, video_path: str, user_query: str = "") -> Dict:
        plan = self.plan(video_path, user_query)
        logger.info("Plan olusturuldu: %d adim", len(plan))

        # --- Adim 1: analiz araci (hata islemeli) ---
        result = self.tools.execute("video_analiz", video_path=video_path)
        if result["durum"] != "basarili":
            logger.error("Analiz araci basarisiz: %s", result.get("hata"))
            return {
                "summary": "Video analizi tamamlanamadi; teknik bir hata olustu.",
                "events": [],
                "risk": "Belirlenemedi",
                "actions": ["Video dosyasini ve Ollama baglantisini kontrol et",
                            "Analizi tekrar baslat"],
                "_agent": {"plan": plan, "arac_cagrilari": [result],
                           "durum": "hata", "hata": result.get("hata", "")},
            }
        output: Dict = result["sonuc"]

        # --- Adim 2: dinamik arac secimi ---
        risk = output.get("risk", "Normal")
        categories = {ev.get("type") for ev in output.get("events", [])
                      if ev.get("type")}
        selections = self._select_actions(risk, categories, output, video_path)
        logger.info("Dinamik arac secimi (risk=%s, kategoriler=%s): %s",
                    risk, sorted(categories), [s[0] for s in selections])

        # --- Adim 3: secilen araclari calistir ---
        calls: List[Dict] = []
        for tool_name, kwargs, reason in selections:
            call = self.tools.execute(tool_name, **kwargs)
            call["gerekce"] = reason
            calls.append(call)

        # --- Adim 4: bellege kaydet ---
        kayit_no = self.memory.add(video_path, output)

        output["_agent"] = {
            "plan": plan,
            "risk_girdisi": {"risk": risk, "kategoriler": sorted(categories)},
            "arac_cagrilari": calls,
            "bellek_kayit_no": kayit_no,
            "durum": "basarili",
        }
        return output

    # 3. DINAMIK ARAC SECIMI
    def _select_actions(self, risk: str, categories: Set[str],
                        output: Dict, video_path: str
                        ) -> List[Tuple[str, Dict, str]]:
        ozet = output.get("summary", "")
        events = output.get("events", [])
        ilk_olay = events[0]["event"] if events else ""
        zamanlar = [ev.get("time", "") for ev in events if ev.get("time")]
        sel: List[Tuple[str, Dict, str]] = []

        insan_riski = bool(categories & _INSAN_RISKI)
        yangin = "YANGIN_DUMAN" in categories

        if risk == "Kritik":
            sel.append(("alarm_baslat", {"seviye": "kritik"},
                        "Kritik risk: saha alarmi tetiklenir"))
            sel.append(("guvenlik_birimi_bilgilendir",
                        {"olay": ilk_olay, "risk": risk},
                        "Kritik risk: guvenlik derhal bilgilendirilir"))
            if insan_riski:
                sel.append(("saglik_ekibi_cagir",
                            {"olay": ilk_olay, "aciliyet": "acil"},
                            "Insan yaralanmasi ihtimali olan kategori tespit edildi"))
            if yangin:
                sel.append(("itfaiye_bilgilendir", {"olay": ilk_olay},
                            "YANGIN_DUMAN kategorisi tespit edildi"))
                sel.append(("alan_tahliye_duyurusu", {},
                            "Yangin riski: bolge tahliye edilir"))
        elif risk == "Yüksek":
            sel.append(("guvenlik_birimi_bilgilendir",
                        {"olay": ilk_olay, "risk": risk},
                        "Yuksek risk: guvenlik sahaya yonlendirilir"))
            if insan_riski:
                sel.append(("saglik_ekibi_cagir",
                            {"olay": ilk_olay, "aciliyet": "hazirlik"},
                            "Olasi yaralanma: saglik ekibi hazir bekletilir"))
            if yangin:
                sel.append(("itfaiye_bilgilendir", {"olay": ilk_olay},
                            "Duman/yangin belirtisi"))
        elif risk == "Orta":
            sel.append(("vardiya_amiri_bilgilendir", {"ozet": ozet},
                        "Orta risk: amir bilgilendirilir, yerinde kontrol"))

        # Her analizde kayit olusturulur (izlenebilirlik)
        sel.append(("olay_kaydi_olustur",
                    {"video": video_path, "risk": risk,
                     "ozet": ozet, "olay_sayisi": len(events)},
                    "Her analiz kurumsal kayit sistemine islenir"))
        if zamanlar and risk in ("Kritik", "Yüksek", "Orta"):
            sel.append(("kamera_kaydi_isaretle",
                        {"video": video_path, "zamanlar": zamanlar},
                        "Olay zaman damgalari delil olarak isaretlenir"))
        return sel

    # 4. SORU-CEVAP / NIYET ANLAMA (Otonomi %20)
    @staticmethod
    def _detect_intent(question: str) -> str:
        q = config.normalize_tr(question)
        if any(k in q for k in ("risk", "tehlike", "seviye")):
            return "risk_sorgusu"
        if any(k in q for k in ("kac", "sayi", "toplam")):
            return "sayim_sorgusu"
        if any(k in q for k in ("aksiyon", "oner", "ne yap", "mudahale")):
            return "aksiyon_sorgusu"
        if any(k in q for k in ("ozet", "ne oldu", "anlat", "rapor")):
            return "ozet_sorgusu"
        return "genel_soru"

    def ask(self, question: str) -> str:
        question = (question or "").strip()
        if not question:
            return "Bir soru yazmalisin; ornegin: 'Son videoda risk neydi?'"

        # Beklenmedik durum: henuz analiz yapilmamis
        if self.memory.is_empty():
            return ("Bellekte henuz analiz edilmis video yok. Once bir video "
                    "analiz et (python main.py <video>), sonra soru sorabilirsin.")

        intent = self._detect_intent(question)
        logger.info("Soru alindi (niyet: %s): %s", intent, question[:80])
        context = self.memory.context_text()

        # --- LLM'li yol ---
        if self.llm is not None:
            system = (
                "Sen bir video guvenlik analiz ajanisin. Asagida bellegindeki "
                "analiz kayitlari var. Kullanicinin sorusunu SADECE bu kayitlara "
                "dayanarak, kisa ve net Turkce cevapla. Kayitlarda olmayan "
                "bilgiyi UYDURMA; bilmiyorsan 'kayitlarda bu bilgi yok' de.\n\n"
                "BELLEK KAYITLARI:\n" + context
            )
            user = f"Kullanici sorusu ({intent}): {question}"
            try:
                answer = self.llm.answer(system, user)
                if answer:
                    return answer
            except Exception as e:  # noqa: BLE001
                logger.warning("LLM soru-cevap hatasi, sablona dusuluyor: %s", e)

        # --- LLM'siz guvenli sablon (fallback) ---
        r = self.memory.last()
        if intent == "risk_sorgusu":
            return f"Son analiz ({r.video}) risk seviyesi: {r.risk}."
        if intent == "sayim_sorgusu":
            return (f"Son analizde ({r.video}) {len(r.olaylar)} olay tespit "
                    f"edildi; bellekte toplam {len(self.memory.all_records())} "
                    f"analiz kaydi var.")
        if intent == "aksiyon_sorgusu":
            return ("Onerilen aksiyonlar: " + "; ".join(r.aksiyonlar)
                    if r.aksiyonlar else "Kayitli aksiyon onerisi yok.")
        return (f"Son analiz ({r.video}, risk: {r.risk}): {r.ozet} "
                f"Detay icin cikti JSON dosyasina bakabilirsin.")