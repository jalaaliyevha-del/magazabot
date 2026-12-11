"""
MağazaBot — onlayn mağaza üçün AI müştəri dəstəyi: 3 növ chatbot + canlı operator.

  1. Qaydaya əsaslanan  (bot_qayda.py)   — qərar ağacı, düymələr, ƏGƏR–ONDA qaydaları
  2. Niyyətə əsaslanan  (bot_niyyet.py)  — niyyət təyini + varlıq çıxarma (NLU)
  3. Generativ          (ai_chat.py)     — Google Gemini (LLM), statusu bazadan alır

Arxitektura (üç qat):
  Ön qat   — veb-səhifədəki çat pəncərəsi (templates/, static/)
  Orta qat — Flask API + bot məntiqi (bu fayl, bot_*.py, ai_chat.py)
  Arxa qat — SQLite: sifarişlər və müraciət tarixçəsi (magaza.py → magaza.db)

İşə salmaq:
    python magazabot.py
Brauzerdə:
    http://127.0.0.1:5002          (müştəri tərəfi)
    http://127.0.0.1:5002/operator (operator paneli)
"""

import os
import sys
import time

from flask import Flask, jsonify, render_template, request

import ai_chat
import bot_niyyet
import bot_qayda
import magaza
import operator_masasi

for axin in (sys.stdout, sys.stderr):
    try:
        axin.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

app = Flask(__name__)


def _girish():
    d = request.get_json(force=True) or {}
    return str(d.get("sessiya", "default"))[:64], str(d.get("mesaj", "")).strip()[:1000]


def _cavabla(bot, funksiya, sessiya, mesaj):
    """Botu çağırır, cavab müddətini ölçür və müraciəti bazaya yazır."""
    t0 = time.perf_counter()
    n = funksiya(sessiya, mesaj)
    ms = round((time.perf_counter() - t0) * 1000, 2)
    n["muddet_ms"] = ms
    if mesaj and mesaj not in ("başla",):
        magaza.qeyd_et(bot, sessiya, mesaj, n.get("cavab"), n.get("niyyet"), n.get("operator"), ms)
    return jsonify(n)


@app.route("/")
def index():
    return render_template("magazabot.html", ai_aktiv=ai_chat.ai_aktivdir())


@app.post("/api/bot/qayda")
def qayda():
    sessiya, mesaj = _girish()
    return _cavabla("qayda", bot_qayda.cavab_ver, sessiya, mesaj)


@app.post("/api/bot/niyyet")
def niyyet():
    sessiya, mesaj = _girish()
    if not mesaj:
        return jsonify({"cavab": bot_niyyet.SABIT_CAVABLAR["salamlasma"], "niyyet": None})
    return _cavabla("niyyet", bot_niyyet.cavab_ver, sessiya, mesaj)


@app.post("/api/bot/generativ")
def generativ():
    sessiya, mesaj = _girish()
    if not mesaj:
        return jsonify({"cavab": "Mesaj boşdur.", "rejim": "sade"})
    return _cavabla("generativ", lambda s, m: ai_chat.cavab_ver("gen-" + s, m), sessiya, mesaj)


@app.get("/api/analitika")
def analitika():
    """Analitika: bot üzrə müraciət sayı, operatora ötürülmə, orta cavab müddəti, niyyətlər."""
    return jsonify(magaza.analitika())


# ---------------------------------------------------------------------------
# Canlı operator
# ---------------------------------------------------------------------------
def _mid():
    d = request.get_json(silent=True) or {}
    try:
        return int(d.get("id") or request.args.get("id") or 0), d
    except (TypeError, ValueError):
        return 0, d


@app.route("/operator")
def operator_sehife():
    return render_template("operator.html")


@app.post("/api/operator/qosul")
def operator_qosul():
    """Müştəri botdan operatora keçir. Botla olan söhbət də operatora ötürülür."""
    d = request.get_json(force=True) or {}
    bot = str(d.get("bot", ""))
    if bot not in operator_masasi.BOT_ADLARI:
        return jsonify({"xeta": "Naməlum bot"}), 400
    mid = operator_masasi.yarat(bot, str(d.get("sessiya", ""))[:64], d.get("tarixce") or [])
    return jsonify({"id": mid, "novbe": operator_masasi.novbe_yeri(mid)})


@app.post("/api/operator/musteri")
def operator_musteri_mesaj():
    mid, d = _mid()
    metn = str(d.get("metn", "")).strip()[:1000]
    return jsonify({"ok": bool(metn) and operator_masasi.musteri_yazir(mid, metn)})


@app.get("/api/operator/veziyyet")
def operator_veziyyet():
    """Müştərinin pəncərəsi bunu hər 1,5 saniyədən bir soruşur."""
    mid, _ = _mid()
    m = operator_masasi.al(mid)
    if not m:
        return jsonify({"status": "yoxdur"})
    son = int(request.args.get("son", 0))
    return jsonify({"status": m["status"], "operator": m["operator"], "novbe": m["novbe"],
                    "mesajlar": m["mesajlar"][son:], "say": len(m["mesajlar"])})


@app.post("/api/operator/musteri-bitir")
def operator_musteri_bitir():
    mid, _ = _mid()
    return jsonify({"ok": operator_masasi.bitir(mid, "musteri")})


@app.get("/api/operator/siyahi")
def operator_siyahi():
    return jsonify(operator_masasi.siyahi())


@app.get("/api/operator/muraciet")
def operator_muraciet():
    mid, _ = _mid()
    m = operator_masasi.al(mid)
    if m:
        operator_masasi.oxundu(mid)
    return jsonify(m or {"xeta": "tapılmadı"})


@app.post("/api/operator/qebul")
def operator_qebul():
    mid, d = _mid()
    return jsonify({"ok": operator_masasi.qebul_et(mid, str(d.get("ad", "Operator"))[:40])})


@app.post("/api/operator/cavab")
def operator_cavab():
    mid, d = _mid()
    metn = str(d.get("metn", "")).strip()[:1000]
    return jsonify({"ok": bool(metn) and operator_masasi.operator_yazir(mid, metn, str(d.get("ad", "Operator"))[:40])})


@app.post("/api/operator/bitir")
def operator_bitir():
    mid, _ = _mid()
    return jsonify({"ok": operator_masasi.bitir(mid, "operator")})


@app.post("/api/bot/sifirla")
def sifirla():
    d = request.get_json(force=True) or {}
    sessiya = str(d.get("sessiya", "default"))[:64]
    {"qayda": bot_qayda.sifirla, "niyyet": bot_niyyet.sifirla,
     "generativ": lambda s: ai_chat.sifirla("gen-" + s)}.get(d.get("bot"), lambda s: None)(sessiya)
    return jsonify({"ok": True})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5002))
    print("Generativ bot:", "Gemini" if ai_chat.ai_aktivdir() else "API açarı yoxdur (sadə rejim)")
    print(f"MağazaBot: http://127.0.0.1:{port}")
    app.run(debug=os.environ.get("DEBUG", "1") == "1", port=port, threaded=True)
