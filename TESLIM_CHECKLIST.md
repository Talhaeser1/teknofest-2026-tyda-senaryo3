# TEKNOFEST 2026 Teslim Kontrol Listesi

## Şartname Madde 10 Gereklilikleri

### GitHub Repo İçeriği
- [ ] Tüm kaynak kodlar yüklendi (`agent/`, `modules/`, `utils/`, `tests/`)
- [ ] `requirements.txt` eksiksiz
- [ ] `README.md` kurulum + çalıştırma talimatları içeriyor
- [ ] `LICENSE` dosyası Apache 2.0 olarak ekli
- [ ] `.gitignore` dosyası var
- [ ] Repo **Public** (açık kaynak)
- [ ] `BilisimVadisi2026` etiketi/topic ekli
- [ ] "Türkiye Açık Kaynak Platformu" etiketlendi

### Kod Kalitesi
- [ ] Kod çalıştırılabilir (hatasız)
- [ ] Yerel ortamda çalışıyor (dış API yok)
- [ ] vLLM/Ollama entegrasyonu var
- [ ] Mock fonksiyonlar ajan aracı olarak kullanılıyor
- [ ] JSON çıktı formatı şartnameye uygun

### Dokümantasyon
- [ ] Sistem mimarisi açıklaması (README veya ayrı dosya)
- [ ] Kullanılan modeller belirtilmiş (Qwen3-VL, Qwen2.5)
- [ ] Implemente edilen senaryolar listeli
- [ ] Kurulum adımları adım adım yazılı
- [ ] Karşılaşılan zorluklar ve çözümler (README'de kısaca)

### Performans Metrikleri
- [ ] `effective_fps` raporlanıyor
- [ ] `vlm_calls` sayısı raporlanıyor
- [ ] `pipeline_seconds` raporlanıyor
- [ ] Risk açıklaması (`risk_explanation`) mevcut

### Ajan Katmanı
- [ ] Dinamik araç seçimi var
- [ ] Bellek yönetimi var
- [ ] Soru-cevap özelliği var
- [ ] Hata işleme var (ajan çökmez)

### Haftalık Güncelleme
- [ ] İlk yükleme tamamlandı
- [ ] Haftalık commit'ler planlandı
- [ ] Final teslim tarihine kadar güncel tutulacak

---

## Teslim Tarihleri

| Aşama | Tarih | Durum |
|-------|-------|-------|
| İlk Yükleme | 2026-... | [ ] |
| Haftalık Güncelleme 1 | ... | [ ] |
| Haftalık Güncelleme 2 | ... | [ ] |
| Final Teslim | 2026-... | [ ] |

---

## Önemli Hatırlatmalar

1. **Etiket**: `BilisimVadisi2026` mutlaka ekle
2. **Lisans**: Apache 2.0 (başka lisans KABUL EDİLMEZ)
3. **Public**: Private repo değerlendirmeye alınmaz
4. **Video**: Demo videosu ayrıca hazırlanacak (max 10 dk)
5. **Sunum**: 4 dk sunum + 1 dk demo videosu

---

## İletişim
- TEKNOFEST Discord: [Yarışma grubu linki]
- E-posta: iletisim@teknofest.org
- KYS: https://www.t3kys.com
