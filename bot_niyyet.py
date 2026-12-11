"""
2. NİYYƏTƏ ƏSASLANAN CHATBOT (intent-based / NLU)

Necə işləyir:
1. NORMALLAŞDIRMA: mətn kiçik hərfə salınır, Azərbaycan hərfləri latın qarşılığına çevrilir
   (ə→e, ş→s, ç→c, ı→i, ö→o, ü→u, ğ→g). Belə ki, "sifarişim" və "sifarisim" eyni sayılır.
2. NİYYƏT TƏYİNİ: hər niyyətin açar sözləri (kök formada) var. Söz kökü ilə başlayırsa uyğun sayılır —
   bu, Azərbaycan dilinin şəkilçilərini nəzərə alır ("sifariş", "sifarişim", "sifarişimi", "sifarişlərim").
   Yazı səhvlərinə dözümlüdür ("sifaris" ≈ "sifarş"), danışıqda işlənən rus/türk sözləri də sinonim kimi
   verilib ("zakaz", "dostavka", "kargo", "iade"). Ən çox xal toplayan niyyət seçilir, əminlik hesablanır.
3. VARLIQ ÇIXARMA (entity): mətndən sifariş nömrəsi götürülür ("AZ-10012", "az 10012", "10012").
4. SLOT DOLDURMA: status üçün nömrə lazımdır — yazılmayıbsa bot soruşur.
5. OPERATORA ÖTÜRMƏ: müştəri istəsə, narazılıq bildirsə və ya bot 2 dəfə ardıcıl başa düşməsə.
Cavablar hazır şablonlardır — bot yeni mətn yaratmır, yalnız niyyəti tanıyır.
"""

import math
import re
from difflib import SequenceMatcher

import magaza

HERFLER = str.maketrans("əıöüşçğ", "eiouscg")


def normallasdir(metn):
    metn = metn.replace("İ", "i").replace("I", "ı").lower().translate(HERFLER)
    return re.sub(r"[^a-z0-9 ]+", " ", metn)


# niyyət -> açar sözlər (kök formada, normallaşdırılmış). Çoxsözlü ifadələr 2 xal verir.
NIYYETLER = {
    "salamlasma": ["salam", "slm", "hello", "hey", "sabahiniz xeyir", "gununuz xeyir", "gunortaniz xeyir",
                   "axsaminiz xeyir", "privet", "merhaba"],
    "tesekkur": ["tesekkur", "sagol", "sag ol", "minnetdar", "helelik", "gorusenedek", "spasibo", "merci"],
    "sifaris_statusu": ["sifaris", "zakaz", "siparis", "bagla", "posilka", "hardadir", "catmayib",
                        "gelmeyib", "gelmedi", "status", "izle", "nomre"],
    "catdirilma": ["catdir", "dostavka", "kuryer", "kargo", "nece gune", "nece gun", "rayon", "pulsuz catdir",
                   "catdirilma qiymet", "gelib catar"],
    "qaytarma": ["qaytar", "geri ver", "geri al", "geri gonder", "deyis", "vozvrat", "iade", "uygun gelmedi", "olcu",
                 "pulumu geri", "pulu qaytar", "zay", "xarab", "qusurlu"],
    "odenis": ["odenis", "odeme", "ode", "kart", "nagd", "oplata", "taksit", "hisse hisse", "kredit", "pos"],
    "naraziliq": ["narazi", "sikayet", "biabir", "rezil", "rezalet", "berbad", "eseb", "yaziq", "hormetsiz", "bezdim",
                  "bu ne xidmet", "gozleyirem", "ne vaxta qeder", "artiq bir hefte"],
    "operator": ["operator", "canli", "insan", "mutexessis", "menecer", "adam ile", "zeng edin"],
    "elaqe": ["elaqe", "telefon", "nomreniz", "is saat", "e poct", "unvan", "ofis", "magaziniz harda"],
    "bot_haqqinda": ["sen kimsen", "bot", "robot", "nece isleyirsen", "kimsen"],
}

# Narazılıq və qaytarma kimi niyyətlərdə "hardadır" sözü statusu üstələməsin deyə əlavə çəki
CEKI = {"naraziliq": 1.5}


def _soz_uygun(soz, kok):
    if len(kok) <= 3:
        return soz == kok or (soz.startswith(kok) and len(soz) <= len(kok) + 3)
    if soz.startswith(kok):
        return True
    # Yazı səhvi: ilk 2 hərf eyni olmalı və oxşarlıq ≥ 85% (1-ci turun nəticəsinə görə sərtləşdirilib)
    return (len(soz) >= 5 and soz[:2] == kok[:2]
            and SequenceMatcher(None, soz[:len(kok) + 1], kok).ratio() >= 0.85)


def niyyet_tap(metn):
    norm = " " + normallasdir(metn) + " "
    sozler = norm.split()
    xallar = {}
    for niyyet, koklar in NIYYETLER.items():
        xal = 0.0
        for kok in koklar:
            if " " in kok:
                if f" {kok}" in norm:
                    xal += 2
            elif any(_soz_uygun(s, kok) for s in sozler):
                xal += 1
        if xal:
            xallar[niyyet] = xal * CEKI.get(niyyet, 1)
    if not xallar:
        return None, 0.0, {}
    sira = sorted(xallar.items(), key=lambda x: -x[1])
    en, ikinci = sira[0][1], (sira[1][1] if len(sira) > 1 else 0)
    eminlik = (1 - math.exp(-1.2 * en)) * en / (en + ikinci)
    return sira[0][0], round(eminlik, 2), dict(sira[:3])


def varliq_cixar(metn):
    """Mətndən sifariş nömrəsini çıxarır."""
    nomre = magaza.nomre_normallasdir(metn)
    return {"sifaris_nomresi": nomre} if nomre else {}


SABIT_CAVABLAR = {
    "salamlasma": "Salam! Mən SmartMağazanın niyyətə əsaslanan köməkçisiyəm. Sualınızı sərbəst yazın, məsələn: "
                  "\"sifarişim hardadır?\", \"qaytarmaq olar?\" və ya \"kartla ödəmək olar?\"",
    "tesekkur": "Dəyməz! Başqa sualınız olsa, yazın.",
    "catdirilma": magaza.BILIK_BAZASI["catdirilma"],
    "qaytarma": magaza.BILIK_BAZASI["qaytarma"],
    "odenis": magaza.BILIK_BAZASI["odenis"],
    "elaqe": magaza.BILIK_BAZASI["elaqe"],
    "bot_haqqinda": "Mən niyyətə əsaslanan botam: yazdığınız cümlədən niyyətinizi (məsələn, \"sifariş statusu\") "
                    "və sifariş nömrəsini tanıyıram, sonra hazır cavab verirəm.",
}

_veziyyet = {}  # sessiya -> {"gozlenen": None|"nomre", "anlasilmadi": int, "tapilmadi": int}


def cavab_ver(sessiya, mesaj):
    v = _veziyyet.setdefault(sessiya, {"gozlenen": None, "anlasilmadi": 0, "tapilmadi": 0})
    niyyet, eminlik, xallar = niyyet_tap(mesaj)
    varliq = varliq_cixar(mesaj)

    # Nömrə yazılıb, amma başqa aydın niyyət yoxdur → status sorğusu sayılır
    if "sifaris_nomresi" in varliq and niyyet in (None, "sifaris_statusu", "salamlasma"):
        niyyet = "sifaris_statusu"
        eminlik = max(eminlik, 0.9)

    # Bot nömrə gözləyirdi, amma müştəri nömrəsiz cavab verdi (məs. "bilmirəm")
    if v["gozlenen"] == "nomre" and "sifaris_nomresi" not in varliq and niyyet in (None, "sifaris_statusu"):
        v["anlasilmadi"] += 1
        if v["anlasilmadi"] >= 2:
            v.update(gozlenen=None, anlasilmadi=0)
            n = _netice("Nömrəni tapa bilmirsinizsə, sizi operatora qoşa bilərəm — o, sifarişi adınıza görə "
                        "axtaracaq.", niyyet, eminlik, varliq, xallar)
            n["operator_teklif"] = True
            return n
        return _netice("Sifariş nömrəsini yazın (məsələn: AZ-10012). Nömrə SMS-də və e-poçtda göndərilib.",
                       niyyet, eminlik, varliq, xallar)

    if niyyet == "sifaris_statusu":
        v["anlasilmadi"] = 0
        if "sifaris_nomresi" not in varliq:
            v["gozlenen"] = "nomre"
            return _netice("Sifarişinizi yoxlayım. Sifariş nömrəsini yazın (məsələn: AZ-10012).",
                           niyyet, eminlik, varliq, xallar)
        v["gozlenen"] = None
        s = magaza.sifaris_tap(varliq["sifaris_nomresi"])
        if s:
            v["tapilmadi"] = 0
            return _netice(magaza.status_metni(s), niyyet, eminlik, varliq, xallar)
        v["tapilmadi"] += 1
        if v["tapilmadi"] >= 2:
            v["tapilmadi"] = 0
            n = _netice(f"{varliq['sifaris_nomresi']} nömrəli sifariş yenə tapılmadı. Sizi operatora qoşum? "
                        "O, sifarişi adınıza görə tapa bilər.", niyyet, eminlik, varliq, xallar)
            n["operator_teklif"] = True
            return n
        v["gozlenen"] = "nomre"
        return _netice(f"{varliq['sifaris_nomresi']} nömrəli sifariş tapılmadı. Nömrəni yoxlayıb yenidən yazın "
                       "(format: AZ- və 5 rəqəm).", niyyet, eminlik, varliq, xallar)

    if niyyet is None:
        v["anlasilmadi"] += 1
        if v["anlasilmadi"] >= 2:
            # 2 dəfə ardıcıl başa düşmədisə — operator təklif olunur
            v["anlasilmadi"] = 0
            n = _netice("Bağışlayın, sualınızı yenə başa düşmədim. İstəyirsinizsə, sizi canlı operatora qoşum.",
                        None, 0, varliq, xallar)
            n["operator_teklif"] = True
            return n
        return _netice("Bağışlayın, bu sualda kömək edə bilmirəm. Bunları soruşa bilərsiniz:\n"
                       "• \"Sifarişim hardadır?\"\n• \"Çatdırılma neçə günə olur?\"\n"
                       "• \"Məhsulu necə qaytarım?\"\n• \"Kartla ödəmək olar?\"",
                       None, 0, varliq, xallar)

    v.update(gozlenen=None, anlasilmadi=0)
    if niyyet in ("operator", "naraziliq"):
        metn = ("Narahatlığa görə üzr istəyirik. Sizi dərhal canlı operatora qoşuram, söhbətimiz ona ötürüləcək."
                if niyyet == "naraziliq" else
                "Sizi canlı operatora yönləndirirəm. Söhbətimiz operatora ötürüləcək.")
        n = _netice(metn, niyyet, eminlik, varliq, xallar)
        n["operator"] = True
        return n
    return _netice(SABIT_CAVABLAR[niyyet], niyyet, eminlik, varliq, xallar)


def _netice(metn, niyyet, eminlik, varliq, xallar):
    return {"cavab": metn, "niyyet": niyyet, "eminlik": eminlik, "varliqlar": varliq, "namizedler": xallar}


def sifirla(sessiya):
    _veziyyet.pop(sessiya, None)
