"""
Mağazanın arxa tərəfi (backend): SQLite verilənlər bazası və mağaza qaydaları.

KreditBot-dakı qaydalar.py-ın yerini tutur. Hər üç bot eyni məlumatdan istifadə edir:
  - sifarisler   — sınaq üçün yaradılmış sifarişlər (real müştəri məlumatı YOXDUR)
  - muracietler  — botlara yazılan bütün mesajların tarixçəsi (analitika üçün)

Mağaza ("SmartMağaza") uydurulmuş tədris nümunəsidir, real şirkət deyil.
"""

import os
import sqlite3
import threading
from datetime import date, datetime, timedelta

DB_YOLU = os.path.join(os.path.dirname(os.path.abspath(__file__)), "magaza.db")
MAGAZA_ADI = "SmartMağaza"
_kilid = threading.Lock()

# ---------------------------------------------------------------------------
# Mağaza qaydaları (bilik bazası)
# ---------------------------------------------------------------------------
PULSUZ_CATDIRILMA_HEDDI = 50      # AZN
CATDIRILMA_QIYMETI_BAKI = 3       # AZN
CATDIRILMA_QIYMETI_RAYON = 6      # AZN
QAYTARMA_GUN = 14
GERI_ODEME_IS_GUNU = "3–5"

BILIK_BAZASI = {
    "catdirilma": (
        f"Çatdırılma: Bakı daxilində 1–2 iş günü, rayonlara 3–5 iş günü.\n"
        f"• {PULSUZ_CATDIRILMA_HEDDI} AZN-dən yuxarı sifarişlərdə pulsuzdur.\n"
        f"• Daha az olduqda: Bakı {CATDIRILMA_QIYMETI_BAKI} AZN, rayonlar {CATDIRILMA_QIYMETI_RAYON} AZN.\n"
        "• Kuryer çatdırmadan 1 saat əvvəl zəng edir."
    ),
    "qaytarma": (
        f"Qaytarma: məhsulu aldığınız gündən {QAYTARMA_GUN} gün ərzində qaytara bilərsiniz.\n"
        "• Məhsul istifadə olunmamış, etiketi qopmamış olmalıdır.\n"
        f"• Pul {GERI_ODEME_IS_GUNU} iş günü ərzində ödəniş etdiyiniz karta qaytarılır.\n"
        "• Alt paltarı, kosmetika və gigiyena məhsulları qaytarılmır."
    ),
    "odenis": (
        "Ödəniş üsulları:\n"
        "• Saytda bank kartı ilə (Visa, Mastercard)\n"
        "• Qapıda nağd və ya kartla (kuryerdə POS-terminal var)\n"
        "• Taksit kartları ilə 3 və 6 aya faizsiz hissə-hissə ödəniş"
    ),
    "elaqe": (
        "Əlaqə: hər gün 09:00–21:00, qısa nömrə *0000 (nümunə), e-poçt: destek@smartmagaza.az (nümunə).\n"
        "Çatbot isə 24/7 işləyir."
    ),
}

STATUS_IZAHI = {
    "hazirlanir": "Sifarişiniz anbarda hazırlanır.",
    "yoldadir": "Sifarişiniz yoldadır.",
    "kuryerde": "Sifarişiniz bu gün kuryerə verilib, gün ərzində çatdırılacaq.",
    "catdirilib": "Sifarişiniz çatdırılıb.",
    "legv": "Sifarişiniz ləğv edilib. Ödəniş edilmişdisə, pul 3–5 iş günü ərzində karta qaytarılır.",
}

# ---------------------------------------------------------------------------
# Sınaq sifarişləri (uydurulmuş). Tarixlər bazanın yaradıldığı günə görə hesablanır.
# (nömrə, məhsul, məbləğ, status, çatdırılma günü fərqi, şəhər)
# ---------------------------------------------------------------------------
SINAQ_SIFARISLERI = [
    ("AZ-10001", "Simsiz qulaqlıq", 89.90, "catdirilib", -3, "Bakı"),
    ("AZ-10002", "Qadın idman ayaqqabısı", 119.00, "yoldadir", 2, "Gəncə"),
    ("AZ-10003", "Elektrik çaydanı", 45.50, "hazirlanir", 3, "Bakı"),
    ("AZ-10004", "Uşaq kitabı dəsti", 32.00, "kuryerde", 0, "Bakı"),
    ("AZ-10005", "Kişi pencəyi", 210.00, "legv", None, "Sumqayıt"),
    ("AZ-10006", "Telefon üçün qab", 12.90, "catdirilib", -10, "Bakı"),
    ("AZ-10007", "Masaüstü lampa", 38.00, "yoldadir", 1, "Bakı"),
    ("AZ-10008", "Yataq dəsti", 74.00, "hazirlanir", 4, "Şəki"),
    ("AZ-10009", "Smart saat", 249.00, "yoldadir", 3, "Lənkəran"),
    ("AZ-10010", "Qəhvə maşını", 329.00, "kuryerde", 0, "Bakı"),
    ("AZ-10011", "Bel çantası", 54.00, "catdirilib", -1, "Bakı"),
    ("AZ-10012", "Saç qurudan", 67.00, "yoldadir", 1, "Bakı"),
    ("AZ-10013", "Oyuncaq konstruktor", 59.90, "hazirlanir", 2, "Bakı"),
    ("AZ-10014", "Mətbəx bıçaq dəsti", 48.00, "legv", None, "Bakı"),
    ("AZ-10015", "Noutbuk çantası", 41.00, "yoldadir", 4, "Mingəçevir"),
    ("AZ-10016", "Qış kurtkası", 185.00, "catdirilib", -6, "Bakı"),
    ("AZ-10017", "Bluetooth dinamik", 79.00, "kuryerde", 0, "Xırdalan"),
    ("AZ-10018", "Yoqa xalçası", 29.00, "hazirlanir", 3, "Bakı"),
    ("AZ-10019", "Ütü", 95.00, "yoldadir", 2, "Quba"),
    ("AZ-10020", "Günəş eynəyi", 64.00, "catdirilib", -2, "Bakı"),
    ("AZ-10482", "Kişi idman kostyumu", 98.00, "yoldadir", 1, "Bakı"),
]


def _baglanti():
    b = sqlite3.connect(DB_YOLU, check_same_thread=False)
    b.row_factory = sqlite3.Row
    return b


def baza_yarat(sifirdan=False):
    """Baza yoxdursa yaradır və sınaq sifarişləri ilə doldurur."""
    with _kilid:
        if sifirdan and os.path.exists(DB_YOLU):
            os.remove(DB_YOLU)
        with _baglanti() as b:
            b.execute("""CREATE TABLE IF NOT EXISTS sifarisler (
                nomre TEXT PRIMARY KEY, mehsul TEXT, mebleg REAL, status TEXT,
                catdirilma_tarixi TEXT, seher TEXT)""")
            b.execute("""CREATE TABLE IF NOT EXISTS muracietler (
                id INTEGER PRIMARY KEY AUTOINCREMENT, vaxt TEXT, bot TEXT, sessiya TEXT,
                mesaj TEXT, cavab TEXT, niyyet TEXT, operator INTEGER, muddet_ms REAL)""")
            if b.execute("SELECT COUNT(*) FROM sifarisler").fetchone()[0] == 0:
                bugun = date.today()
                b.executemany(
                    "INSERT INTO sifarisler VALUES (?,?,?,?,?,?)",
                    [(n, m, q, s, (bugun + timedelta(days=g)).isoformat() if g is not None else None, sh)
                     for n, m, q, s, g, sh in SINAQ_SIFARISLERI])


def nomre_normallasdir(metn):
    """'az 10012', 'AZ10012', '10012' → 'AZ-10012'. Tapılmasa None."""
    import re
    m = re.search(r"(?i)\baz\s*-?\s*(\d{5})\b", metn) or re.search(r"\b(\d{5})\b", metn)
    return f"AZ-{m.group(1)}" if m else None


def sifaris_tap(nomre):
    """Sifarişi nömrəyə görə tapır. Tapılmasa None qaytarır."""
    nomre = nomre_normallasdir(nomre or "") or (nomre or "").upper()
    with _baglanti() as b:
        r = b.execute("SELECT * FROM sifarisler WHERE nomre = ?", (nomre,)).fetchone()
    return dict(r) if r else None


def _tarix_metni(iso):
    t = date.fromisoformat(iso)
    ferq = (t - date.today()).days
    ayler = ["yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avqust",
             "sentyabr", "oktyabr", "noyabr", "dekabr"]
    gun = f"{t.day} {ayler[t.month - 1]}"
    if ferq == 0:
        return f"bu gün ({gun})"
    if ferq == 1:
        return f"sabah ({gun})"
    return gun


def status_metni(s):
    """Sifariş qeydindən müştəri üçün cavab mətni hazırlayır."""
    metn = f"{s['nomre']} — {s['mehsul']} ({s['mebleg']:.2f} AZN, {s['seher']}).\n{STATUS_IZAHI[s['status']]}"
    if s["status"] in ("hazirlanir", "yoldadir", "kuryerde") and s["catdirilma_tarixi"]:
        metn += f"\nGözlənilən çatdırılma: {_tarix_metni(s['catdirilma_tarixi'])}."
    elif s["status"] == "catdirilib" and s["catdirilma_tarixi"]:
        metn += f"\nÇatdırılma tarixi: {_tarix_metni(s['catdirilma_tarixi'])}."
    return metn


def qeyd_et(bot, sessiya, mesaj, cavab, niyyet=None, operator=False, muddet_ms=None):
    """Müraciəti tarixçəyə yazır (analitika üçün)."""
    try:
        with _kilid, _baglanti() as b:
            b.execute("INSERT INTO muracietler (vaxt, bot, sessiya, mesaj, cavab, niyyet, operator, muddet_ms) "
                      "VALUES (?,?,?,?,?,?,?,?)",
                      (datetime.now().isoformat(timespec="seconds"), bot, sessiya, mesaj[:1000],
                       (cavab or "")[:2000], niyyet, int(bool(operator)), muddet_ms))
    except sqlite3.Error as xeta:
        print("[DB xətası]", xeta, flush=True)


def analitika():
    """Sadə analitika: bot üzrə müraciət sayı, operatora ötürülmə və orta cavab müddəti."""
    with _baglanti() as b:
        setirler = b.execute("""SELECT bot, COUNT(*) say, SUM(operator) operator,
                                ROUND(AVG(muddet_ms), 1) orta_ms FROM muracietler GROUP BY bot""").fetchall()
        niyyetler = b.execute("""SELECT COALESCE(niyyet, 'tanınmadı') niyyet, COUNT(*) say FROM muracietler
                                 WHERE bot = 'niyyet' GROUP BY niyyet ORDER BY say DESC""").fetchall()
    return {"botlar": [dict(r) for r in setirler], "niyyetler": [dict(r) for r in niyyetler]}


baza_yarat()
