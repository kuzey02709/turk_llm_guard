# turk_llm_guard

`turk_llm_guard`, Türkçe odaklı LLM trafiğini modele gitmeden ve modelden döndükten sonra denetleyen, gizli anahtar ve kişisel verileri (PII) koruyan, yanıtları önbellekleyen ve sağlayıcılar arasında fallback ile maliyet/gecikme takibi yapan katmanlı bir koruma ve orkestrasyon kütüphanesidir.

## Temel Özellikler

- **Türkçe Guardrail ve PII Koruması:** API anahtarı/token sızıntılarını engeller; algoritma doğrulamalı TCKN, telefon numarası ve e-posta adreslerini tespit edip maskeler.
- **Akıllı Yönlendirme ve Fallback:** Model veya meta veriye göre birincil sağlayıcıyı seçer; hata veya zaman aşımında sıradaki sağlayıcıya otomatik geçiş yapar.
- **Önbellekleme (Caching):** Prompt, sistem talimatı, model ve üretim parametrelerinden deterministik anahtar üreterek tekrarlı istekleri TTL süresince önbellekten sunar.
- **Metrik ve Maliyet Takibi:** İstek sayısı, önbellek isabet oranı, engelleme ve fallback sayıları, token kullanımı, tahmini maliyet ve gecikme (`latency_ms`) metriklerini toplar.
- **Türkçe Değerlendirme (Evaluator):** Hazır test senaryoları üzerinden hem guardrail davranışını hem de yanıt kalitesini ölçer.

## Katmanlı Mimari

- `core/`: Ortak veri modelleri (`LLMRequest`, `LLMResponse`, `GuardrailResult`, `MetricsData`, `EvalCase`, `EvalResult`) ve özel hata sınıfları.
- `interfaces/`: Guardrail, Cache, Provider, Router, Metrics ve Evaluator için soyut temel sınıflar.
- `modules/`: Guardrail, önbellek, öncelikli yönlendirici ve değerlendirici iş mantığı.
- `infrastructure/`: Sağlayıcı adaptörleri ve metrik toplayıcı uygulamaları.
- `pipeline/`: Tüm adımları sırayla ve hata toleransıyla çalıştıran `LLMGuardOrchestrator`.
- `tests/`: Birim ve uçtan uca `pytest` test süiti.

## Kurulum

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"