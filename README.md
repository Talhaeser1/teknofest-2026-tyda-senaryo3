# Video Analysis and Decision-Support Agent (TEKNOFEST 2026, AI Language Agents Competition, Scenario 3)

An agent-based video analysis system that runs entirely on local hardware. The pipeline:
1. Samples keyframes adaptively and applies motion masking.
2. Describes the scenes with a vision-language model (Qwen3-VL).
3. Rates the risk with a deterministic, rule-based engine.
4. Uses an LLM agent (Qwen2.5) to choose response tools dynamically. The 8 tools are simulated (alarm, medical, fire services, etc.).
5. Writes Turkish summaries and a structured JSON output.

The models are served through Ollama; no external APIs are used.

**Technology:** Python, Ollama, Qwen3-VL, Qwen2.5, OpenCV.

The detailed documentation below is in Turkish.

---

# TEKNOFEST 2026 — Yapay Zeka Dil Ajanları Yarışması (Senaryo 3)

## Video Analiz ve Karar Destek Ajanı

Tamamen yerel çalışan, ajan tabanlı video analiz sistemi. Kamera görüntüsünü analiz eder, riski deterministik kodla derecelendirir, riske göre müdahale araçlarını dinamik olarak çağırır ve analiz belleği üzerinden Türkçe soru-cevap yapar.

## Özellikler

- **Video Analiz**: Adaptive keyframe sampling + motion mask + VLM (Qwen3-VL)
- **Risk Değerlendirmesi**: Kategori tabanlı + anahtar kelime eşleşmeli deterministik motor
- **Ajan Katmanı**: Dinamik araç seçimi, bellek yönetimi, soru-cevap
- **Mock Aksiyonlar**: 8 adet simülasyon aracı (alarm, sağlık, itfaiye, vb.)
- **Tam Yerel Çalışma**: Ollama üzerinden yerel model servisi, dış API yok
- **Türkçe Çıktı**: Özet, aksiyon önerileri ve raporlama tamamen Türkçe

## Mimari

```
Video ─► Adaptive Sampler ─► Motion Mask ─► VLM (Qwen3-VL)
      ─► Caption Cleaner ─► Risk Engine ─► LLM (Qwen2.5)
      ─► JSON Çıktı + Ajan Aksiyonları
```

## Kurulum

### 1. Ollama Kurulumu

```bash
# Ollama'yı kur (https://ollama.com/download)
curl -fsSL https://ollama.com/install.sh | sh

# Modelleri indir
ollama pull qwen3-vl:8b
ollama pull qwen2.5:14b

# Ollama'yı başlat
ollama serve
```

### 2. Proje Kurulumu

```bash
git clone <repo-url>
cd teknofest-2026-tyda-senaryo3
pip install -r requirements.txt
```

## Kullanım

```bash
# Tek video analizi
python main.py video.mp4

# Klasördeki tüm videolar
python main.py videolar/

# Özel çıktı yolu
python main.py video.mp4 --output analiz.json

# Analiz + soru
python main.py video.mp4 --soru "Risk seviyesi neydi?"

# İnteraktif mod
python main.py video.mp4 --interaktif
```

## Çıktı Formatı

```json
{
  "summary": "Videoda forklift kazası gözlenmiştir.",
  "events": [
    {"time": "00:15", "event": "Forklift devrildi", "type": "DEVRILME"},
    {"time": "00:20", "event": "Yerde hareketsiz kişi", "type": "YERDE_HAREKETSIZ"}
  ],
  "risk": "Kritik",
  "actions": ["Sağlık ekibini derhal çağır", "Alanı boşalt"],
  "_metadata": {
    "vlm_calls": 12,
    "pipeline_seconds": 45.2,
    "effective_fps": 15.4
  },
  "_agent": {
    "plan": [...],
    "arac_cagrilari": [...]
  }
}
```

## Proje Yapısı

```
teknofest_video_agent/
├── config.py               # Merkezi ayarlar
├── main.py                 # CLI + pipeline + ajan kurulumu
├── requirements.txt        # Bağımlılıklar
├── agent/
│   ├── core.py             # VideoAgent: plan, araç seçimi, soru-cevap
│   ├── tools.py            # ToolRegistry
│   ├── memory.py           # AgentMemory
│   └── mock_actions.py     # 8 mock aksiyon aracı
├── modules/
│   ├── video_reader.py     # OpenCV video okuyucu
│   ├── motion_mask.py      # Hareket tespiti + bölge işaretleme
│   ├── adaptive_sampler.py # Akıllı kare seçimi
│   ├── vlm_service.py      # VLM (Ollama) servisi
│   ├── caption_cleaner.py  # Açıklama temizliği + KATEGORI ayrıştırma
│   ├── risk_engine.py      # Deterministik risk motoru
│   ├── llm_service.py      # Türkçe özet + aksiyon + soru-cevap
│   └── output_formatter.py # JSON çıktı formatlayıcı
├── utils/
│   └── helpers.py          # Log + Ollama telemetri
└── tests/
    └── test_logic.py       # Offline mantık testleri
```

## Test

```bash
python -m tests.test_logic
```

## Yapılandırma

`config.py` içinde ayarlanabilir:
- `OLLAMA_HOST`: Ollama sunucu adresi (varsayılan: http://127.0.0.1:11434)
- `VLM_MODEL_NAME`: Kullanılan VLM modeli
- `LLM_MODEL_NAME`: Kullanılan LLM modeli
- `VLM_WINDOW_SIZE`: Multi-frame pencere boyutu (1=tek kare)
- `RISK_KEYWORDS`: Risk anahtar kelimeleri ve skorları
- `DEFAULT_ACTIONS`: Risk seviyelerine göre varsayılan aksiyonlar

## Gereksinimler

- Python 3.9+
- OpenCV, NumPy, Requests
- Ollama (GPU önerilir)

## Lisans

Apache 2.0 — TEKNOFEST şartnamesi gereği açık kaynak.
