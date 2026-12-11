# MağazaBot — AI customer support for an online store

**English** · [Azərbaycanca](#azərbaycanca)

MağazaBot compares **three types of customer-support chatbots** built on the same store backend, with a live
human-operator handoff. It answers order-status, delivery, returns and payment questions in **Azerbaijani**
and was built as the practical part of the "AI Smart Customer Support" project (UNEC, MBA).

<p align="center">
  <img src="netice/sekiller/qayda_tapilmadi_kesik.png" width="270" alt="Rule-based bot">
  <img src="netice/sekiller/niyyet_status_kesik.png" width="270" alt="Intent-based bot">
  <img src="netice/sekiller/generativ_operator_kesik.png" width="270" alt="Generative bot">
</p>

| Bot | How it works |
|---|---|
| **Rule-based** | Menu buttons and IF–THEN rules; validates the order-number format, offers an operator after two failed lookups |
| **Intent-based (NLU)** | Keyword stems + fuzzy matching; recognises intents and extracts the order number ("AZ-10012", "az 10012", "10012") |
| **Generative** | Google Gemini with function calling: never invents an order status, always fetches it from the database |

**Azerbaijani-language handling:** text normalisation (ə→e, ş→s, ç→c…), stem matching that tolerates suffixes
(sifariş / sifarişim / sifarişlərim), typo tolerance, and common Russian/Turkish loanwords (zakaz, dostavka, kargo).

**Stack:** Python, Flask, SQLite, HTML/JavaScript, Google Gemini API.
Three layers: chat UI → Flask API with bot logic → SQLite (test orders + full message log for analytics).

### Test results (automated, `testler.py`)

| Metric | Rule-based | Intent-based | Generative |
|---|---|---|---|
| Intent accuracy on 47 unseen sentences | — | 87.2% (macro F1 0.859) | — |
| Scenarios passed (13 dialogues) | 9/13 | 13/13 | 13/13 |
| Resolved without an operator | 70% | 100% | 100% |
| Correct operator handoffs | 2/3 | 3/3 | 3/3 |
| Average response time | 0.03 s | 0.03 s | 0.97 s |

- The first test round scored 86.1%: the confusion matrix showed "returns" questions misread as "order status".
  After error analysis the bot was improved and re-tested on a **new** sentence set, so the 87.2% is not inflated.
- 20 simultaneous customers all received their own correct order status.
- User-satisfaction testing with real users has not been run yet.

### Run it
```
pip install -r requirements.txt
python magazabot.py        # http://127.0.0.1:5002  (operator panel: /operator)
python testler.py          # with the server running
```
The generative bot needs `GEMINI_API_KEY` in a `.env` file (see `.env.example`); without it, it falls back to the
intent-based bot. "SmartMağaza" is a fictional store and all orders are test data.

---

## Azərbaycanca

"AI Smart Customer Support" (UNEC MBA) layihəsinin praktiki hissəsi. Quruluşu KreditBot ilə eynidir,
yalnız arxa tərəf kredit yox, mağazadır ("SmartMağaza" — şərti, tədris məqsədli mağaza).

## İşə salmaq
```
python -m pip install -r requirements.txt
python magazabot.py
```
- Müştəri tərəfi: http://127.0.0.1:5002
- Operator paneli: http://127.0.0.1:5002/operator
- Analitika (JSON): http://127.0.0.1:5002/api/analitika

Generativ bot üçün `.env` faylında `GEMINI_API_KEY` olmalıdır (nümunə: `.env.example`). Açar yoxdursa,
generativ bot niyyət botunun cavabına keçir.

| Fayl | Nə edir |
|---|---|
| `magaza.py` | Arxa qat: SQLite bazası (21 sınaq sifarişi, müraciət tarixçəsi), mağaza qaydaları |
| `bot_qayda.py` | Qaydaya əsaslanan bot: düymələr, ƏGƏR–ONDA qaydaları |
| `bot_niyyet.py` | Niyyətə əsaslanan bot: normallaşdırma (ə→e…), açar söz kökləri, sifariş nömrəsi |
| `ai_chat.py` | Generativ bot: Gemini, statusu `sifaris_statusu` funksiyası ilə bazadan alır |
| `operator_masasi.py` | Canlı operator növbəsi (KreditBot-dan) |
| `magazabot.py` | Flask serveri (API), cavab müddətini ölçüb bazaya yazır |
| `testler.py` | 3.3 üçün testlər |

## Testlər
Server işləyərkən:
```
python testler.py
```
Nəticələr `netice/` qovluğuna yazılır: `neticeler.json` (son tur), `neticeler_1ci_tur.json`
(təkmilləşdirmədən əvvəl), qarışıqlıq matrisləri və `sekiller/` (ekran şəkilləri).
Sınaq cümlələri: `data/test_nlu.json` (A dəsti, 101 cümlə), `data/test_nlu_yeni.json` (B dəsti, 47 yeni cümlə).

Ekran şəkli rejimi: `http://127.0.0.1:5002/?ekran=1&ac=niyyet&yaz=Salam&yaz=AZ-10012`
