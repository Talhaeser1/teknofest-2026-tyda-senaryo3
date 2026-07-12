# GitHub'a Yükleme Rehberi — TEKNOFEST 2026 Şartnamesine Uygun

## 1. GitHub Hesabı ve Repo Oluşturma

### 1.1 GitHub'da Yeni Repo Aç
1. https://github.com/new adresine git
2. **Repository name**: `teknofest-2026-tyda-senaryo3` (veya takım adınız)
3. **Description**: "TEKNOFEST 2026 Yapay Zeka Dil Ajanları Yarışması - Senaryo 3: Video Analiz ve Karar Destek Ajanı"
4. **Public** seç (açık kaynak zorunlu — şartname madde 12)
5. **Add a README file**: İŞARETLEME (kendi README.md'miz var)
6. **Add .gitignore**: İŞARETLEME (kendi .gitignore'umuz var)
7. **Choose a license**: İŞARETLEME (kendi LICENSE dosyamız var — Apache 2.0)
8. **Create repository**

---

## 2. Projeyi Yükleme (3 Yöntem)

### Yöntem A: Komut Satırı (Önerilen)

```bash
# 1. ZIP'i çıkar
cd ~/Downloads
unzip teknofest_video_agent.zip -d teknofest-2026-tyda-senaryo3
cd teknofest-2026-tyda-senaryo3

# 2. Git başlat
git init
git add .
git commit -m "Initial commit: TEKNOFEST 2026 TYDA Senaryo 3 - Video Analiz Ajanı"

# 3. GitHub repo URL'sini ekle (KENDİ URL'NİZİ YAZIN)
git remote add origin https://github.com/KULLANICI_ADI/teknofest-2026-tyda-senaryo3.git

# 4. Yükle
git branch -M main
git push -u origin main
```

### Yöntem B: GitHub Desktop (Kolay)

1. GitHub Desktop indir: https://desktop.github.com
2. "Create a New Repository on your local drive..." → klasör seç
3. ZIP içeriğini o klasöre çıkar
4. GitHub Desktop'ta değişiklikleri gör, "Commit to main"
5. "Publish repository" → GitHub hesabını seç → Public

### Yöntem C: GitHub Web Üzerinden Manuel (Acil Durum)

1. Repo oluştur (Yöntem A'daki gibi)
2. Her dosyayı tek tek "Add file" → "Upload files" ile yükle
3. Klasör yapısını korumak için: `agent/core.py` gibi path'leri kullan

---

## 3. Şartname Gerekliliklerini Kontrol Et

### A. Açık Kaynak Lisansı ✅
- `LICENSE` dosyası **Apache 2.0** olarak ekli
- Şartname: "Apache License 2.0 ile lisanslanarak... paylaşılacağını kabul eder"

### B. README.md İçeriği ✅
README.md şunları içermeli:
- Proje açıklaması
- Kurulum adımları (Ollama, pip install)
- Çalıştırma talimatları
- Proje yapısı (dosya/dizin listesi)
- Kullanılan teknolojiler

### C. Gereksinimler (requirements.txt) ✅
- Tüm bağımlılıklar listeli
- Açık kaynak kütüphaneler (opencv-python, numpy, requests)

### D. Etiketler (Tags) — Yüklemeden Sonra Ekle

GitHub repo sayfasında sağ tarafta "Releases" bölümünden:

```
Tag: v1.0.0
Release title: TEKNOFEST 2026 TYDA - İlk Teslim
Description: Video analiz ve karar destek ajanı - tam pipeline
```

**Mutlaka eklenecek etiketler:**
- `BilisimVadisi2026` (şartname madde 10 — zorunlu)
- `teknofest-2026`
- `yapay-zeka-ajani`
- `video-analiz`

### E. GitHub Topics (Konular)

Repo ana sayfasında sağ üstte "About" kısmında "⚙️" (dişli) ikonuna tıkla:

```
Topics: teknofest, teknofest-2026, yapay-zeka, video-analiz, 
        ollama, qwen, turkce-nlp, ajan-mimarisi
```

---

## 4. Şartname Madde 10 — Ek Gereklilikler

### A. Kurulum ve Çalıştırma Talimatları

README.md'de şu bölümler **zorunlu**:

```markdown
## Kurulum

### Ollama Sunucusu
```bash
ollama pull qwen3-vl:8b
ollama pull qwen2.5:14b
ollama serve
```

### Proje
```bash
git clone https://github.com/KULLANICI_ADI/teknofest-2026-tyda-senaryo3.git
cd teknofest-2026-tyda-senaryo3
pip install -r requirements.txt
export OLLAMA_HOST=http://192.168.1.X:11434
python main.py video.mp4
```
```

### B. Veri Seti Bağlantısı (Varsa)

Eğer kendi veri setiniz varsa, README'ye ekle:

```markdown
## Veri Seti
Test videoları: [Google Drive / HuggingFace linki]
```

Yoksa: "Test için herhangi bir MP4 video dosyası kullanılabilir."

### C. Haftalık Güncelleme (Şartname)

```bash
# Her hafta (veya önemli değişiklikte)
git add .
git commit -m "Hafta X: [yapılan değişiklik]"
git push origin main
```

---

## 5. GitHub Repo Ayarları

### A. Repo Visibility
- **Public** olmalı (şartname zorunlu)
- Settings → General → Danger Zone → "Change visibility" → Public

### B. README Görünürlüğü
- Ana sayfada README.md otomatik görünür
- Eğer görünmüyorsa: Settings → General → "Default branch" = `main`

### C. GitHub Pages (Opsiyonel)

Dokümantasyon için:
1. Settings → Pages → Source: Deploy from a branch → `main` / `root`
2. README.md otomatik olarak sayfa oluşturur

---

## 6. Teslim Kontrol Listesi

Şartname madde 10'a göre GitHub reposunda şunlar olmalı:

| Gereklilik | Durum | Dosya |
|-----------|-------|-------|
| Kaynak kodlar | ✅ | Tüm `.py` dosyaları |
| Bağımlılık listesi | ✅ | `requirements.txt` |
| Kurulum adımları | ✅ | `README.md` |
| Veri seti linki | ✅/⚠️ | `README.md` içinde (varsa) |
| Apache 2.0 Lisans | ✅ | `LICENSE` |
| `BilisimVadisi2026` etiketi | ✅ | GitHub Releases/Topics |
| Açık kaynak | ✅ | Public repo |

---

## 7. Son Kontrol Komutları

```bash
# Git log kontrolü
git log --oneline

# Tüm dosyaların yüklendiğini kontrol et
git ls-files

# Repo boyutu (max 100MB önerilir)
du -sh .git
```

---

## 8. Sık Karşılaşılan Hatalar

### Hata: "remote: Permission denied"
```bash
# Çözüm: GitHub token kullan veya SSH anahtarı ekle
git remote set-url origin https://TOKEN@github.com/KULLANICI_ADI/REPO.git
```

### Hata: "fatal: refusing to merge unrelated histories"
```bash
git pull origin main --allow-unrelated-histories
git push origin main
```

### Hata: Büyük dosya yükleme
```bash
# 100MB+ dosyalar için Git LFS kullan
# VEYA video dosyalarını .gitignore'a ekle (zaten eklendi)
```

---

## 9. Örnek GitHub Repo URL'si

```
https://github.com/takim-adi/teknofest-2026-tyda-senaryo3
```

**Juüri ve mentorların erişimi için:** Public olduğu için doğrudan erişilebilir.

---

## 10. Teslim Sonrası

1. Repo URL'sini KYS sistemine kaydet
2. TEKNOFEST Discord/iletisim grubundan duyuruları takip et
3. Mentor geri bildirimlerini GitHub Issues üzerinden yönet (opsiyonel)

**Başarılar!**
