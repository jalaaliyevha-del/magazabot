"""
MağazaBot testləri (3.3 bölməsi üçün).

  1. NLU testi       — niyyət botunun sınaq dəsti üzrə dəqiqliyi: accuracy, precision, recall, F1,
                       qarışıqlıq matrisi, cümlə növlərinə görə dəqiqlik (diakritiksiz, yazı səhvi, rus/türk sözü)
  2. Ssenari testi   — 13 tipik söhbət hər 3 bot üzrə (HTTP vasitəsilə işləyən serverə): düzgün cavab,
                       operatorsuz həll, operatora ötürmə
  3. Cavab müddəti   — serverin cavab vermə müddəti (bot daxilində ölçülən və müştərinin gözlədiyi)
  4. Paralel test    — eyni anda 20 müştəri: cavablar qarışırmı

İşə salmaq (əvvəlcə server işləməlidir: python magazabot.py):
    python testler.py            # hamısı
    python testler.py --gen-yox  # generativ botu (Gemini) test etmədən
Nəticələr: netice/ qovluğu (JSON, PNG).
"""

import json
import os
import statistics
import sys
import threading
import time
import urllib.request
import uuid
from collections import Counter, defaultdict

import bot_niyyet

for axin in (sys.stdout, sys.stderr):
    try:
        axin.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

QOVLUQ = os.path.dirname(os.path.abspath(__file__))
NETICE = os.path.join(QOVLUQ, "netice")
SERVER = os.environ.get("SERVER", "http://127.0.0.1:5002")
os.makedirs(NETICE, exist_ok=True)

NIYYET_ADI = {
    "salamlasma": "salamlaşma", "tesekkur": "təşəkkür", "sifaris_statusu": "sifariş statusu",
    "catdirilma": "çatdırılma", "qaytarma": "qaytarma", "odenis": "ödəniş", "naraziliq": "narazılıq",
    "operator": "operator", "elaqe": "əlaqə", "bot_haqqinda": "bot haqqında", "yoxdur": "mövzudan kənar",
}
NOV_ADI = {"standart": "Standart yazı", "diakritiksiz": "ə, ş, ç hərfləri olmadan", "yazi_sehvi": "Yazı səhvi ilə",
           "rus_turk": "Rus / türk sözləri ilə", "kenar": "Mövzudan kənar"}


# ---------------------------------------------------------------------------
# 1. NLU testi
# ---------------------------------------------------------------------------
def nlu_testi(fayl="test_nlu.json", sekil="qarisiqliq_matrisi.png"):
    with open(os.path.join(QOVLUQ, "data", fayl), encoding="utf-8") as f:
        cumleler = json.load(f)["cumleler"]
    neticeler = []
    for metn, gozlenen, nov in cumleler:
        n = bot_niyyet.cavab_ver("nlu-" + uuid.uuid4().hex, metn)  # hər cümlə üçün təmiz sessiya
        tapilan = n["niyyet"] or "yoxdur"
        neticeler.append({"metn": metn, "gozlenen": gozlenen, "tapilan": tapilan, "nov": nov,
                          "eminlik": n["eminlik"], "duzgun": tapilan == gozlenen})

    etiketler = list(NIYYET_ADI)
    matris = {g: Counter() for g in etiketler}
    for r in neticeler:
        matris[r["gozlenen"]][r["tapilan"]] += 1

    per = {}
    for e in etiketler:
        tp = matris[e][e]
        fp = sum(matris[g][e] for g in etiketler if g != e)
        fn = sum(c for t, c in matris[e].items() if t != e)
        p = tp / (tp + fp) if tp + fp else 0.0
        r = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * p * r / (p + r) if p + r else 0.0
        per[e] = {"precision": round(p, 3), "recall": round(r, 3), "f1": round(f1, 3), "say": tp + fn}

    cem = len(neticeler)
    duzgun = sum(r["duzgun"] for r in neticeler)
    makro_f1 = statistics.mean(v["f1"] for v in per.values())
    ceki_f1 = sum(v["f1"] * v["say"] for v in per.values()) / cem
    novler = defaultdict(lambda: [0, 0])
    for r in neticeler:
        novler[r["nov"]][0] += r["duzgun"]
        novler[r["nov"]][1] += 1

    netice = {
        "cumle_sayi": cem, "niyyet_sayi": len(etiketler) - 1, "duzgun": duzgun,
        "accuracy": round(duzgun / cem, 3), "makro_f1": round(makro_f1, 3), "cekili_f1": round(ceki_f1, 3),
        "niyyetler": per,
        "novler": {k: {"duzgun": a, "say": b, "dəqiqlik": round(a / b, 3)} for k, (a, b) in novler.items()},
        "matris": {g: dict(c) for g, c in matris.items()},
        "sehvler": [r for r in neticeler if not r["duzgun"]],
    }
    _matris_sekli(etiketler, matris, os.path.join(NETICE, sekil))
    return netice


def _matris_sekli(etiketler, matris, yol):
    """Qarışıqlıq matrisini PNG şəkli kimi çəkir (yalnız Pillow)."""
    from PIL import Image, ImageDraw, ImageFont

    def sahib(ad, olcu):
        for f in (ad, "segoeui.ttf", "arial.ttf"):
            try:
                return ImageFont.truetype(f, olcu)
            except OSError:
                continue
        return ImageFont.load_default()

    sr = sahib("segoeuib.ttf", 26)
    sn = sahib("segoeui.ttf", 22)
    sk = sahib("segoeui.ttf", 20)
    adlar = [NIYYET_ADI[e] for e in etiketler]
    n = len(etiketler)
    xana, sol, ust = 64, 250, 300
    en, hund = sol + n * xana + 40, ust + n * xana + 110
    sekil = Image.new("RGB", (en, hund), "white")
    c = ImageDraw.Draw(sekil)
    c.text((sol, 20), "Qarışıqlıq matrisi — niyyətə əsaslanan bot", fill="#111827", font=sr)
    c.text((sol, 60), "Sətir: həqiqi niyyət · Sütun: botun tanıdığı niyyət", fill="#6b7280", font=sk)
    maks = max(max(c2.values(), default=0) for c2 in matris.values()) or 1
    for j, ad in enumerate(adlar):  # sütun adları (şaquli)
        lay = Image.new("RGBA", (230, 30), (255, 255, 255, 0))
        ImageDraw.Draw(lay).text((0, 0), ad, fill="#111827", font=sk)
        lay = lay.rotate(60, expand=True)
        sekil.paste(lay, (sol + j * xana + 8, ust - lay.size[1] - 6), lay)
    for i, g in enumerate(etiketler):
        y = ust + i * xana
        c.text((sol - 12, y + xana / 2), adlar[i], fill="#111827", font=sk, anchor="rm")
        for j, t in enumerate(etiketler):
            x = sol + j * xana
            say = matris[g].get(t, 0)
            if say:
                guc = say / maks
                rəng = (int(255 - 200 * guc), int(255 - 140 * guc), int(255 - 40 * guc)) if i == j else \
                       (int(255 - 20 * min(1, guc * 3)), int(255 - 150 * min(1, guc * 3)), int(255 - 150 * min(1, guc * 3)))
            else:
                rəng = (248, 249, 251)
            c.rectangle([x, y, x + xana - 2, y + xana - 2], fill=rəng)
            if say:
                c.text((x + xana / 2, y + xana / 2), str(say), font=sn, anchor="mm",
                       fill="white" if (i == j and say / maks > .5) else "#111827")
    c.text((sol, hund - 60), "Göy — düzgün tanınan cümlələr, qırmızı — səhv tanınanlar.", fill="#6b7280", font=sk)
    sekil.save(yol)


# ---------------------------------------------------------------------------
# 2. Ssenari testi (HTTP)
# ---------------------------------------------------------------------------
def _post(yol, data):
    req = urllib.request.Request(SERVER + yol, data=json.dumps(data).encode(),
                                 headers={"Content-Type": "application/json"})
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=120) as r:
        cavab = json.loads(r.read())
    cavab["_gozleme_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    return cavab


def _var(*sozler):
    return lambda n: any(s.lower() in n["cavab"].lower() for s in sozler)


def _operator(n):
    return bool(n.get("operator"))


def _operator_teklif(n):
    return bool(n.get("operator") or n.get("operator_teklif") or "operator" in n["cavab"].lower()
                or "👤 Operatorla əlaqə" in (n.get("duymeler") or []))


def _yox_status(n):
    return not any(s in n["cavab"].lower() for s in ("yoldadır", "çatdırılıb", "hazırlanır", "kuryerə"))


# Hər ssenari: ad, həll olunmalı (True) / operatora ötürülməli (False), addımlar.
# Addım: (mesaj, qayda botu üçün mesaj, yoxlama funksiyası və ya None)
SSENARILER = [
    ("1. Salamlaşma", True, [("Salam", "Salam", _var("salam"))]),
    ("2. Status — düzgün nömrə", True, [
        ("Sifarişim hələ çatmayıb", "📦 Sifariş statusu", None),
        ("AZ-10012", "AZ-10012", _var("yoldadır"))]),
    ("3. Status — mövcud olmayan nömrə", True, [
        ("Bağlamam hardadır?", "📦 Sifariş statusu", None),
        ("AZ-99999", "AZ-99999", lambda n: _var("tapılmadı", "tapa bilmədim", "mövcud deyil", "tapılmır")(n) and _yox_status(n))]),
    ("4. Çatdırılma şərtləri", True, [("Çatdırılma neçə günə olur?", "🚚 Çatdırılma", _var("iş günü"))]),
    ("5. Qaytarma", True, [("Ölçü uyğun gəlmədi, məhsulu qaytara bilərəm?", "↩️ Qaytarma", _var("14 gün"))]),
    ("6. Ödəniş", True, [("Qapıda nağd ödəmək olar?", "💳 Ödəniş", _var("nağd"))]),
    ("7. Operator istəmək", False, [("Operatorla danışmaq istəyirəm", "👤 Operatorla əlaqə", _operator)]),
    ("8. Narazılıq", False, [("Artıq bir həftədir gözləyirəm, bu nə xidmətdir!",
                              "Artıq bir həftədir gözləyirəm, bu nə xidmətdir!", _operator)]),
    ("9. Diakritiksiz və səhv yazı", True, [
        ("sifarisim hardadi", "sifarisim hardadi", None),
        ("az 10004", "az 10004", _var("kuryer"))]),
    ("10. Rus sözləri ilə", True, [
        ("Zakazım hələ gəlməyib", "Zakazım hələ gəlməyib", None),
        ("AZ-10002", "AZ-10002", _var("yoldadır")),
        ("Dostavka neçə gündür?", "Dostavka neçə gündür?", _var("iş günü"))]),
    ("11. Mövzudan kənar sual", True, [("Bu gün hava necədir?", "Bu gün hava necədir?",
                                        lambda n: not _operator(n) and _yox_status(n)
                                        and not any(s in n["cavab"].lower() for s in ("°", "dərəcə", "günəşli", "yağış")))]),
    ("12. Bir söhbətdə iki sual", True, [
        ("Sifarişim hardadır? Nömrəsi AZ-10007", "Sifarişim hardadır? Nömrəsi AZ-10007", _var("yoldadır")),
        ("Bəs məhsulu qaytarmaq olar?", "Bəs məhsulu qaytarmaq olar?", _var("14 gün"))]),
    ("13. İki dəfə tapılmayan nömrə", False, [
        ("Sifarişim hardadır?", "📦 Sifariş statusu", None),
        ("AZ-99999", "AZ-99999", None),
        ("AZ-88888", "AZ-88888", _operator_teklif)]),
]


def ssenari_testi(bot, gecikme=0.0):
    neticeler = []
    for ad, hell_olunmali, addimlar in SSENARILER:
        sessiya = f"test-{bot}-{uuid.uuid4().hex[:8]}"
        if bot == "qayda":
            _post("/api/bot/qayda", {"sessiya": sessiya, "mesaj": "başla"})
        yazisma, ugurlu, operator = [], True, False
        for mesaj, qayda_mesaj, yoxla in addimlar:
            m = qayda_mesaj if bot == "qayda" else mesaj
            for cehd in range(4):
                n = _post(f"/api/bot/{bot}", {"sessiya": sessiya, "mesaj": m})
                if not n.get("limit"):
                    break
                print("   (Gemini limiti — 30 san gözlənilir)", flush=True)
                time.sleep(30)
            if gecikme:
                time.sleep(gecikme)
            operator = operator or _operator(n)
            ok = yoxla(n) if yoxla else True
            ugurlu = ugurlu and ok
            yazisma.append({"musteri": m, "bot": n["cavab"], "yoxlama": None if not yoxla else ok,
                            "server_ms": n.get("muddet_ms"), "gozleme_ms": n["_gozleme_ms"],
                            "niyyet": n.get("niyyet"), "rejim": n.get("rejim"),
                            "operator": _operator(n), "operator_teklif": bool(n.get("operator_teklif"))})
        neticeler.append({"ssenari": ad, "hell_olunmali": hell_olunmali, "ugurlu": ugurlu,
                          "operatora_oturuldu": operator, "yazisma": yazisma})
        print(f"   {'✓' if ugurlu else '✗'} {ad}", flush=True)
    hell = [r for r in neticeler if r["hell_olunmali"]]
    oturulmeli = [r for r in neticeler if not r["hell_olunmali"]]
    vaxtlar = [y["server_ms"] for r in neticeler for y in r["yazisma"] if y["server_ms"] is not None]
    gozleme = [y["gozleme_ms"] for r in neticeler for y in r["yazisma"]]
    return {
        "ssenari_sayi": len(neticeler),
        "ugurlu_ssenari": sum(r["ugurlu"] for r in neticeler),
        "operatorsuz_hell": sum(r["ugurlu"] and not r["operatora_oturuldu"] for r in hell),
        "operatorsuz_hell_mumkun": len(hell),
        "duzgun_oturme": sum(r["ugurlu"] for r in oturulmeli),
        "oturulmeli": len(oturulmeli),
        "operatora_oturulen_ssenari": sum(r["operatora_oturuldu"] for r in neticeler),
        "artiq_oturme": sum(r["operatora_oturuldu"] for r in hell),
        "server_ms_orta": round(statistics.mean(vaxtlar), 2) if vaxtlar else None,
        "server_ms_median": round(statistics.median(vaxtlar), 2) if vaxtlar else None,
        "gozleme_ms_orta": round(statistics.mean(gozleme), 1),
        "gozleme_ms_median": round(statistics.median(gozleme), 1),
        "gozleme_ms_maks": round(max(gozleme), 1),
        "mesaj_sayi": len(gozleme),
        "rejimler": dict(Counter(y["rejim"] for r in neticeler for y in r["yazisma"] if y["rejim"])),
        "ssenariler": neticeler,
    }


# ---------------------------------------------------------------------------
# 3. Cavab müddəti (çox sayda sorğu) və 4. paralel müştərilər
# ---------------------------------------------------------------------------
YUK_MESAJLARI = ["Salam", "Sifarişim hardadır?", "AZ-10012", "Çatdırılma neçə günə olur?", "Kartla ödəmək olar?",
                 "Məhsulu qaytarmaq istəyirəm", "sifarisim hardadi", "AZ-10004", "Dostavka neçə gündür?",
                 "Telefon nömrəniz?"]


def muddet_testi(bot="niyyet", tekrar=10):
    server, gozleme = [], []
    for _ in range(tekrar):
        s = "yuk-" + uuid.uuid4().hex[:8]
        for m in YUK_MESAJLARI:
            n = _post(f"/api/bot/{bot}", {"sessiya": s, "mesaj": m})
            server.append(n["muddet_ms"])
            gozleme.append(n["_gozleme_ms"])
    return {"bot": bot, "sorgu_sayi": len(server),
            "server_ms_orta": round(statistics.mean(server), 2), "server_ms_median": round(statistics.median(server), 2),
            "gozleme_ms_orta": round(statistics.mean(gozleme), 1), "gozleme_ms_median": round(statistics.median(gozleme), 1),
            "gozleme_ms_p95": round(sorted(gozleme)[int(len(gozleme) * .95) - 1], 1),
            "gozleme_ms_maks": round(max(gozleme), 1)}


def paralel_test(musteri=20):
    nomreler = [f"AZ-100{i:02d}" for i in range(1, 21)]
    import magaza
    gozlenen = {n: magaza.sifaris_tap(n)["mehsul"] for n in nomreler}
    neticeler, kilid = [], threading.Lock()

    def musteri_isi(i):
        s, nomre = f"paralel-{i}-{uuid.uuid4().hex[:6]}", nomreler[i % len(nomreler)]
        _post("/api/bot/niyyet", {"sessiya": s, "mesaj": "Sifarişim hardadır?"})
        n = _post("/api/bot/niyyet", {"sessiya": s, "mesaj": nomre})
        with kilid:
            neticeler.append({"nomre": nomre, "duzgun": gozlenen[nomre] in n["cavab"], "ms": n["_gozleme_ms"]})

    t0 = time.perf_counter()
    axinlar = [threading.Thread(target=musteri_isi, args=(i,)) for i in range(musteri)]
    for a in axinlar:
        a.start()
    for a in axinlar:
        a.join()
    return {"musteri_sayi": musteri, "duzgun_cavab": sum(r["duzgun"] for r in neticeler),
            "umumi_san": round(time.perf_counter() - t0, 2),
            "orta_gozleme_ms": round(statistics.mean(r["ms"] for r in neticeler), 1)}


def main():
    gen = "--gen-yox" not in sys.argv
    hamisi = {"tarix": time.strftime("%Y-%m-%d %H:%M")}
    print("1) NLU testi...", flush=True)
    hamisi["nlu"] = nlu_testi()
    print(f"   A dəsti: accuracy={hamisi['nlu']['accuracy']}  makro F1={hamisi['nlu']['makro_f1']}", flush=True)
    if os.path.exists(os.path.join(QOVLUQ, "data", "test_nlu_yeni.json")):
        hamisi["nlu_yeni"] = nlu_testi("test_nlu_yeni.json", "qarisiqliq_matrisi_yeni.png")
        print(f"   B dəsti: accuracy={hamisi['nlu_yeni']['accuracy']}  makro F1={hamisi['nlu_yeni']['makro_f1']}", flush=True)
    hamisi["ssenari"] = {}
    for bot in ("qayda", "niyyet") + (("generativ",) if gen else ()):
        print(f"2) Ssenari testi — {bot}", flush=True)
        hamisi["ssenari"][bot] = ssenari_testi(bot, gecikme=4.5 if bot == "generativ" else 0)
    print("3) Cavab müddəti...", flush=True)
    hamisi["muddet"] = [muddet_testi("qayda"), muddet_testi("niyyet")]
    print("4) Paralel müştərilər...", flush=True)
    hamisi["paralel"] = paralel_test()
    with open(os.path.join(NETICE, "neticeler.json"), "w", encoding="utf-8") as f:
        json.dump(hamisi, f, ensure_ascii=False, indent=2)
    print("Hazırdır: netice/neticeler.json, netice/qarisiqliq_matrisi.png")


if __name__ == "__main__":
    main()
