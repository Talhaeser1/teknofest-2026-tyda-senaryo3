import os

# GENEL
PROJECT_NAME = "teknofest_video_agent"
OUTPUT_DIR = "outputs"
LOG_LEVEL = "INFO"

OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")

# MODELLER (Ollama model isimleri)
VLM_MODEL_NAME = "qwen3-vl:8b"
VLM_MAX_NEW_TOKENS = 128

VLM_NUM_CTX = 8192

VLM_QWEN3_MIN_PREDICT = 768
VLM_TEMPERATURE = 0.1
VLM_MAX_IMAGE_SIZE = 768

LLM_MODEL_NAME = "qwen2.5:14b"
LLM_MAX_NEW_TOKENS = 512
LLM_TEMPERATURE = 0.3

INFERENCE_BACKEND = "ollama"

# MOTION MASK PROMPTING - Cerberus [1]
MOTION_EPSILON = 7e-4
MOTION_ALPHA = 1.2e-3
MOTION_MIN_AREA = 500
MOTION_BOX_COLOR = (0, 0, 255)
MOTION_BOX_THICKNESS = 3
MOTION_BLUR_KERNEL = (5, 5)

# ADAPTIVE KEYFRAME SAMPLING - AKS [4]
AKS_BASE_FRAMES = 30
AKS_MAX_FRAMES = 90
AKS_MIN_FRAMES = 5

AKS_STATIC_MOTION_THRESHOLD = 0.05

AKS_REFERENCE_DURATION = 60.0    # saniye; bu sureye kadar mevcut ayar aynen gecerli
AKS_DURATION_SCALE_CAP = 400     # mutlak tavan; 30 dk video icin ~18 dk analiz sinirlar
                                 # (ortalama ~2.7 sn/VLM-cagrisi varsayimiyla)
AKS_FORCED_INTERVAL = 60
AKS_RELEVANCE_WEIGHT = 0.7
AKS_COVERAGE_WEIGHT = 0.3
AKS_ANALYSIS_STRIDE = 5

# VLM COK KARELI PENCERE (multi-frame windowing)
VLM_WINDOW_SIZE = 1        # >1: ardisik kareler tek istekte gonderilir ->
                          # model sahneyi izole degil dizi olarak gorur,
                          # boylece bos/durgun sahnede tek-kare halusinasyonu
                          # yerine "degisiklik yok" cikarimi yapabilir.
VLM_WINDOW_MAX_GAP = 4.0   # saniye; bu aradan buyuk bosluk pencereyi boler

# CAPTION CLEANING - LAVAD [2]
CAPTION_SIMILARITY_THRESHOLD = 0.85
CAPTION_TEMPORAL_WINDOW = 2.0
CAPTION_NOISE_WORDS = [
    "gibi gorunuyor", "gibi görünüyor", "sanirim", "sanırım",
    "galiba", "olabilir", "muhtemelen", "belki de", "gibi duruyor",
    "izlenimi veriyor", "tahminen",
]
CAPTION_CONTRADICTIONS = [
    ("ayakta", "yerde yat"),
    ("hareketsiz", "kosuyor"),
    ("bos", "kalabalik"),
    ("normal", "devril"),
]

# TURKCE NORMALIZASYON
_TR_MAP = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosucgiosu")

def normalize_tr(text: str) -> str:
    return text.translate(_TR_MAP).lower()

# VLM KATEGORI TAKSONOMISI ve KATEGORI -> RISK ESLEMESI
VLM_CATEGORIES = [
    "DEVRILME", "DUSME", "YERDE_HAREKETSIZ", "YANGIN_DUMAN",
    "CARPISMA", "KAVGA_PANIK", "RUTIN", "BELIRSIZ",
]

VLM_CATEGORY_RISK = {
    "YANGIN_DUMAN":     1.00,
    "YERDE_HAREKETSIZ": 1.00,
    "DEVRILME":         0.80,
    "DUSME":            0.80,
    "CARPISMA":         0.80,
    "KAVGA_PANIK":      0.70,
    "RUTIN":            0.00,
    "BELIRSIZ":         0.00,
}

# RULE-BASED RISK ENGINE - Cerberus [1]
# Eslesme kurali (risk_engine._keyword_hits):
#   - cok kelimeli anahtar: normalize metinde substring
RISK_KEYWORDS = {
    "kritik": {
        "score": 1.0,
        "keywords": [
            "hareketsiz", "yangin", "alev", "patlama", "bayil",
            "bilincsiz", "kanama", "elektrik carp", "yuksekten dus",
            "ezil", "altinda kal", "sikismis", "sikisti", "can guvenligi",
        ],
    },
    "yuksek": {
        "score": 0.75,
        "keywords": [
            "yerde yat", "yere yat", "yerde uzan", "zeminde yat",
            "zeminde uzan", "dustu", "dusmus", "duserek", "dusuyor",
            "yere dus", "merdivenden dus", "devril", "carpisma",
            "carpisti", "carpti", "kaza yapti", "kaza oldu", "kazasi",
            "kazaya", "yaralan", "duman", "panik", "kasksiz",
            "kask yok", "baret yok", "yelek yok", "koruma yok",
            "onlem yok", "guvenlik ihlal", "acil",
        ],
    },
    "orta": {
        "score": 0.5,
        "keywords": [
            "beklenmedik", "anormal", "toplanma", "toplandi", "kalabalik",
            "kavga", "tartis", "kosarak", "aceleyle", "dikkatsiz",
            "blokaj", "yol kapali", "kaygan", "islak zemin",
            "sendele", "takil", "tokezle", "normal degil",
            "normal gorunmuyor", "supheli",
        ],
    },
    "dusuk": {
        "score": 0.25,
        "keywords": [
            "rutin disi", "alisilmadik", "yavaslad", "durakla", "tereddut",
        ],
    },
}

# kontrolu atlanir - cunku olumsuzluk riskin ta kendisidir.
RISK_NEGATION_TOKENS = [
    "yok", "degil", "olmadi", "olmamis", "olmayan",
    "gorunmuyor", "gorulmuyor", "gorulmedi", "yasanmadi",
    "bulunmadi", "bulunmuyor",
]
RISK_NEGATION_WINDOW = 3   # kelime; eslesmenin bitiminden sonra bakilan pencere
# Geriye donuk uyumluluk (eski modul importlari kirilmasin):
RISK_NEGATION_WORDS = RISK_NEGATION_TOKENS

RISK_TEMPORAL_BOOST_WINDOW = 10.0
RISK_TEMPORAL_BOOST_FACTOR = 1.25

EVENT_MERGE_WINDOW = 8.0

RISK_LEVEL_THRESHOLDS = {
    "Kritik": 0.90,
    "Yüksek": 0.65,
    "Orta": 0.40,
    "Düşük": 0.15,
}

DEFAULT_ACTIONS = {
    "Kritik": ["Sağlık ekibini derhal çağır", "Alanı boşalt ve güvenlik altına al", "Olayı kayıt altına al ve amirine bildir"],
    "Yüksek": ["Sağlık ekibini çağır", "Alanı güvenlik altına al", "Olay kaydı oluştur"],
    "Orta": ["Bölgeyi yerinde kontrol et", "İlgili personeli uyar", "Durumu izlemeye devam et"],
    "Düşük": ["Durumu izlemeye devam et", "Rutin kontrol planla"],
    "Normal": ["İzlemeye devam et"],
}

# AJAN KATMANI
AGENT_MEMORY_SIZE = 10   # bellekte tutulan analiz kaydi sayisi

# FEW-SHOT ORNEKLER - VLM prompt icin
# Monolingual + yapilandirilmis cikti tasarimi:
# beklenen gercek ciktilarla ortusmeyecek sekilde secildi.
VLM_FEW_SHOT = (
    "Örnek 1:\n"
    "KATEGORI: DEVRILME\n"
    "ACIKLAMA: <devrilen nesne + etki>\n\n"
    "Örnek 2:\n"
    "KATEGORI: RUTIN\n"
    "ACIKLAMA: <kişi + normal iş eylemi>\n\n"
    "Örnek 3:\n"
    "KATEGORI: BELIRSIZ\n"
    "ACIKLAMA: <neden anlaşılmadığı>\n"
)

VLM_ECHO_SUSPECT_PHRASES = (
    "iki çalışan bant başında paket hazırlıyor",
    "çalışan bant başında paket hazırlıyor",
    "bir palet istifi devrilmiş koridoru kapatmış",
    "bir palet yerde yatıyor koridoru kapatmış",
    "bir malzeme devrilmiş koridoru kapatmış",
    "çalışan makine başında kontrol ediyor",
    "çalışan makine başında iş yapıyor",
    "panonun arkasından duman yükseliyor",
    "bir çalışan platform kenarından aşağı düştü",
    "bir kişi zeminde sırtüstü uzanıyor kıpırdamıyor",
    "sahne loş net bir eylem seçilemiyor",
)
VLM_ECHO_SIMILARITY_THRESHOLD = 0.78

VLM_SYSTEM_PROMPT = (
    "Sen bir Türk iş güvenliği kamera analistisin. Verilen kareyi analiz "
    "edip iki satırlık yapılandırılmış cevap üretirsin.\n\n"

    "DİL (EN ÖNEMLİ KURAL):\n"
    "Cevabın tamamen Türkçe olmalı. Sadece şu harfleri kullan: "
    "a b c ç d e f g ğ h ı i j k l m n o ö p r s ş t u ü v y z. "
    "Türkçe karakterleri (ç ğ ı ö ş ü) DOĞRU yaz.\n\n"

    "ÇIKTI FORMATI (aynen bu iki satır):\n"
    "KATEGORI: <aşağıdaki 8 kategoriden biri>\n"
    "ACIKLAMA: <en fazla 10 kelime>\n\n"

    "KATEGORİLER:\n"
    "  DEVRILME          forklift, raf veya malzeme devrilmesi\n"
    "  DUSME             kişinin düşmesi\n"
    "  YERDE_HAREKETSIZ  yerde hareketsiz kişi\n"
    "  YANGIN_DUMAN      alev, duman veya patlama\n"
    "  CARPISMA          araç çarpışması veya çarpma\n"
    "  KAVGA_PANIK       kavga veya toplu panik\n"
    "  RUTIN             normal çalışma\n"
    "  BELIRSIZ          olay yok veya anlaşılmıyor\n\n"

    "İÇERİK KURALLARI:\n"
    "1. Kişileri sadece 'kişi', 'kişiler' veya 'çalışan' olarak yaz.\n"
    "2. Eylemi net yaz: 'yerde yatıyor', 'koşuyor', 'yük taşıyor'.\n"
    "3. Kırmızı dikdörtgen bir işaretleyicidir: o bölgedeki OLAYA odaklan "
    "ama cevabında dikdörtgenden, kutudan veya işaretten ASLA bahsetme; "
    "sadece sahnedeki gerçek nesne ve eylemi anlat.\n"
    "4. Emin değilsen KATEGORI: BELIRSIZ yaz.\n"
    "5. Aşağıdaki örnekler SADECE biçim içindir; cümlelerini kopyalama, "
    "her zaman gördüğünü kendi kelimelerinle yaz.\n\n"

    + VLM_FEW_SHOT
)