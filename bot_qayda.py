"""
1. QAYDAYA ƏSASLANAN CHATBOT (rule-based)

Necə işləyir:
- Əvvəlcədən yazılmış "qərar ağacı" (ssenari) üzrə gedir: müştəri menyudan düymə seçir.
- Sərbəst mətni başa düşmür — yalnız düymələri və gözlənilən cavabı (sifariş nömrəsi) qəbul edir.
- Hər addımda ƏGƏR … ONDA … qaydası işləyir: məsələn, ƏGƏR nömrə formatı düzgün deyilsə,
  ONDA yenidən soruşulur; ƏGƏR 2 dəfə tapılmasa, ONDA operator təklif olunur.
"""

import re

import magaza

STATUS = "📦 Sifariş statusu"
CATDIRILMA = "🚚 Çatdırılma"
QAYTARMA = "↩️ Qaytarma"
ODENIS = "💳 Ödəniş"
OPERATOR = "👤 Operatorla əlaqə"
EVVELE = "🔁 Əvvələ qayıt"
MENYU = [STATUS, CATDIRILMA, QAYTARMA, ODENIS, OPERATOR]

_veziyyet = {}  # sessiya -> {"addim": None|"nomre", "sehv": int}


def _duyme(ml):
    """Mətn menyu düymələrindən birinin eynisidirsə, həmin düyməni qaytarır."""
    for d in MENYU:
        if ml == d.lower() or ml == d.split(" ", 1)[1].lower():
            return d
    return None


def _cavab(metn, duymeler=None):
    return {"cavab": metn, "duymeler": duymeler or []}


def cavab_ver(sessiya, mesaj):
    v = _veziyyet.setdefault(sessiya, {"addim": None, "sehv": 0})
    m = mesaj.strip()
    ml = m.lower()

    if ml in ("başla", "basla", "salam", "menyu", EVVELE.lower(), "əvvələ qayıt", ""):
        v.update(addim=None, sehv=0)
        return _cavab("Salam! Mən SmartMağazanın qaydaya əsaslanan köməkçisiyəm. Aşağıdakı düymələrdən birini seçin.",
                      MENYU)

    # QAYDA: "operator" sözü və ya düyməsi → canlı operatora yönləndir (istənilən addımda)
    if "operator" in ml:
        v.update(addim=None, sehv=0)
        return {"cavab": "Sizi canlı operatora yönləndirirəm. Botla olan söhbətiniz operatora ötürüləcək.",
                "duymeler": [], "operator": True}

    # --- Sifariş nömrəsi gözlənilir ---
    if v["addim"] == "nomre":
        # QAYDA: yalnız "AZ-12345" formatı qəbul olunur
        if not re.fullmatch(r"(?i)az-?\d{5}", m.replace(" ", "")):
            return _cavab("Qaydaya görə burada yalnız sifariş nömrəsi qəbul olunur. Formatı: AZ-12345.",
                          [EVVELE])
        nomre = "AZ-" + m.replace(" ", "")[-5:]
        s = magaza.sifaris_tap(nomre)
        if s:
            v.update(addim=None, sehv=0)
            return _cavab(magaza.status_metni(s), MENYU)
        v["sehv"] += 1
        if v["sehv"] >= 2:
            # QAYDA: 2 dəfə tapılmadısa → operator təklif olunur
            v.update(addim=None, sehv=0)
            return _cavab(f"{nomre} nömrəli sifariş yenə tapılmadı. Operator sifarişi adınıza görə tapa bilər.",
                          [OPERATOR, EVVELE])
        return _cavab(f"{nomre} nömrəli sifariş tapılmadı. Nömrəni yoxlayıb yenidən yazın.", [EVVELE])

    # --- Menyu: yalnız düymənin mətni qəbul olunur (emojisiz yazılsa da) ---
    secim = _duyme(ml)
    if secim == STATUS:
        v.update(addim="nomre", sehv=0)
        return _cavab("Sifariş nömrənizi yazın (məsələn: AZ-10012).", [EVVELE])
    if secim == CATDIRILMA:
        return _cavab(magaza.BILIK_BAZASI["catdirilma"], MENYU)
    if secim == QAYTARMA:
        return _cavab(magaza.BILIK_BAZASI["qaytarma"], MENYU)
    if secim == ODENIS:
        return _cavab(magaza.BILIK_BAZASI["odenis"], MENYU)

    return _cavab("Bağışlayın, mən yalnız düymələrdəki seçimləri başa düşürəm. Zəhmət olmasa birini seçin.", MENYU)


def sifirla(sessiya):
    _veziyyet.pop(sessiya, None)
