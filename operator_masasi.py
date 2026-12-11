"""
Canlı operatora yönləndirmə (handoff).

Bot problemi həll edə bilmədikdə və ya müştəri istədikdə söhbət növbəyə düşür.
Operator /operator səhifəsində növbəni görür, müraciəti qəbul edir və müştəri ilə
real vaxtda yazışır. Operator botun əvvəlki söhbətini də görür (kontekst itmir).
Məlumatlar yaddaşda saxlanılır (server yenidən başlayanda silinir).
"""

import itertools
import threading
import time

BOT_ADLARI = {"qayda": "Qaydaya əsaslanan", "niyyet": "Niyyətə əsaslanan", "generativ": "Generativ"}

_kilid = threading.Lock()
_sayac = itertools.count(1)
_muracietler = {}  # id -> dict


def _indi():
    return time.time()


def _mesaj(m, kim, metn):
    m["mesajlar"].append({"kim": kim, "metn": metn, "vaxt": _indi()})
    m["yenilenib"] = _indi()


def yarat(bot, sessiya, tarixce):
    with _kilid:
        # Eyni söhbət üçün açıq müraciət varsa, onu qaytar
        for m in _muracietler.values():
            if m["bot"] == bot and m["sessiya"] == sessiya and m["status"] != "bitib":
                return m["id"]
        mid = next(_sayac)
        m = {"id": mid, "bot": bot, "bot_adi": BOT_ADLARI.get(bot, bot), "sessiya": sessiya,
             "status": "gozleyir", "operator": None, "yaradilib": _indi(), "yenilenib": _indi(),
             "tarixce": [{"kim": str(x.get("kim", "")), "metn": str(x.get("metn", ""))[:2000]}
                         for x in (tarixce or [])][-40:],
             "mesajlar": [], "oxunmamis": 0}
        _mesaj(m, "sistem", "Müştəri operatorla əlaqə istədi. Növbədə gözləyir.")
        _muracietler[mid] = m
        return mid


def novbe_yeri(mid):
    gozleyen = sorted((m for m in _muracietler.values() if m["status"] == "gozleyir"), key=lambda m: m["yaradilib"])
    for i, m in enumerate(gozleyen, 1):
        if m["id"] == mid:
            return i
    return 0


def musteri_yazir(mid, metn):
    with _kilid:
        m = _muracietler.get(mid)
        if not m or m["status"] == "bitib":
            return False
        _mesaj(m, "musteri", metn)
        m["oxunmamis"] += 1
        return True


def operator_yazir(mid, metn, ad):
    with _kilid:
        m = _muracietler.get(mid)
        if not m or m["status"] == "bitib":
            return False
        if m["status"] == "gozleyir":
            _qebul(m, ad)
        _mesaj(m, "operator", metn)
        m["oxunmamis"] = 0
        return True


def _qebul(m, ad):
    m["status"] = "aktiv"
    m["operator"] = ad or "Operator"
    _mesaj(m, "sistem", f"{m['operator']} söhbətə qoşuldu.")


def qebul_et(mid, ad):
    with _kilid:
        m = _muracietler.get(mid)
        if m and m["status"] == "gozleyir":
            _qebul(m, ad)
        return bool(m)


def bitir(mid, kim):
    with _kilid:
        m = _muracietler.get(mid)
        if m and m["status"] != "bitib":
            m["status"] = "bitib"
            _mesaj(m, "sistem", "Operator söhbəti bitirdi." if kim == "operator" else "Müştəri söhbəti bitirdi.")
        return bool(m)


def oxundu(mid):
    with _kilid:
        if mid in _muracietler:
            _muracietler[mid]["oxunmamis"] = 0


def al(mid):
    m = _muracietler.get(mid)
    if not m:
        return None
    return {**m, "novbe": novbe_yeri(mid)}


def siyahi():
    with _kilid:
        sira = {"gozleyir": 0, "aktiv": 1, "bitib": 2}
        return [{k: m[k] for k in ("id", "bot", "bot_adi", "status", "operator", "yaradilib", "yenilenib", "oxunmamis")}
                | {"son": (m["mesajlar"][-1]["metn"] if m["mesajlar"] else "")}
                for m in sorted(_muracietler.values(), key=lambda m: (sira[m["status"]], -m["yenilenib"]))]
