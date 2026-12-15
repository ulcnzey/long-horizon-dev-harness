# Long-Horizon Dev Harness

Yerel büyük dil modelleri (Ollama / `qwen2.5-coder:7b`) ve **LangGraph** kullanılarak geliştirilmiş, çok adımlı veri analizi ve kod üretimi görevlerinde hata birikimini önleyen otonom **Agent Harness** altyapısı.

![Agent Harness System Architecture](assets/architecture.jpeg)

## Mimari Genel Bakış

Tek geçişli (single-pass) LLM çağrıları uzun ufuklu görevlerde bağlam kaybı ve şema hataları nedeniyle kırılır. Bu proje, modeli izole bir kontrol döngüsü içine alarak 3 uzman ajan rolüyle yönetir:

1. **Plan Ajanı (`planner_node`):** Görevi analiz eder, veri seti şemasını (`inspect_dataset`) çıkarır ve yürütülebilir alt adımlara böler. Üst üste hata alındığında geçmiş hata günlüğünü (`error_history`) okuyarak stratejiyi yeniden planlar (*Replanning*).
2. **Kod ve Yürütme Ajanı (`coder_node`):** Yalnızca aktif adıma odaklanan saf Python kodu üretir, izole `workspace/` dizininde çalıştırır ve adımlar arası durum sürekliliğini `current_df.csv` ara dosyasıyla korur.
3. **Doğrulama Ajanı (`verifier_node`):** Çalışma zamanı hatalarını (`Traceback`, `KeyError`) deterministik olarak yakalar, disk üzerindeki dosya oluşumunu denetler ve anlamsal doğrulama yaparak onay veya düzeltme geri bildirimi verir.

## Deneysel Kıyaslama (Baseline vs. Harness)

`benchmark_runner.py` ile iki çok adımlı veri görevinde **Doğrulama Kapalı (Baseline)** ve **Doğrulama + Yeniden Planlama Açık (Harness)** modları `qwen2.5-coder:7b` modeli üzerinde kıyaslanmıştır:

| Görev | Mod | Başarı | Toplam Geçiş | Yeniden Planlama | Süre |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **Görev 1:** Eksik Veri Doldurma & Ciro Raporu | Baseline (Tek Geçiş) | ❌ | 4 | 0 | 118.74s |
| **Görev 1:** Eksik Veri Doldurma & Ciro Raporu | Harness (Doğrulamalı) | ❌ | 29 | 2 | 439.58s |
| **Görev 2:** Çok Adımlı Not Analizi & Filtreleme | Baseline (Tek Geçiş) | ✅ | 4 | 0 | 86.93s |
| **Görev 2:** Çok Adımlı Not Analizi & Filtreleme | Harness (Doğrulamalı) | ✅ | 18 | 1 | 240.71s |

### Gözlemlenen Mühendislik Bulguları
* **Geri Kazanım ve Gözlemlenebilirlik:** Görev 2'nin 1. adımında kod hatasız çalışmasına rağmen terminal çıktısı üretmediği için Doğrulama Ajanı adımı reddetmiş; yeniden planlama döngüsü (`Replan=1`) sonrasında ajan açık çıktı üreterek tüm süreci başarıyla tamamlamıştır.
* **Şema Körlüğü (Schema Blindness):** Görev 1'de Türkçe sütun adları (`Kategori`, `Satis_Adedi`, `Birim_Fiyat`) yerine modelin önyargılı İngilizce sütun isimleri (`category`, `revenue`) kullanması `KeyError` döngüsüne yol açmıştır. Bu bulgu, ara adımlarda dinamik şema enjeksiyonunun kritik önemini göstermektedir.

## Detaylı Teknik Vaka Analizi (Medium)

Sistemin mimari kararlarını, yerel modellerle (`qwen2.5-coder:7b`) yapılan deneylerde gözlemlenen **Şema Körlüğü** ve **Sessiz Mantık Hataları** bulgularını anlattığım makaleye buradan ulaşabilirsiniz:

* [Yapay Zekaya Tek Soru Sormak Yetmediğinde: Sıfırdan “Agent Harness” İnşa Etmek](https://medium.com/@zeynepulcnn/yapay-zekaya-tek-soru-sormak-yetmedi%C4%9Finde-s%C4%B1f%C4%B1rdan-agent-harness-i%CC%87n%C5%9Fa-etmek-b2ab740a2c1c)

## Kurulum ve Çalıştırma

```bash
# 1. Depoyu klonlayın
git clone [https://github.com/ulcnzey/long-horizon-dev-harness.git](https://github.com/ulcnzey/long-horizon-dev-harness.git)
cd long-horizon-dev-harness

# 2. Sanal ortamı oluşturun ve bağımlılıkları yükleyin
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 3. Yerel modeli indirin ve benchmark testini çalıştırın
ollama pull qwen2.5-coder:7b
python benchmark_runner.py
