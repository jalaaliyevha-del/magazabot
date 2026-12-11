"""
3. GENERATİV CHATBOT (LLM — Google Gemini)

- API açarı varsa: Gemini cavabı özü yaradır, təbii danışır. Sifariş statusunu isə UYDURMUR —
  mağazanın bazasına müraciət edən `sifaris_statusu` funksiyasını çağırır. Qaydalar (çatdırılma,
  qaytarma, ödəniş) sistem təlimatında verilib — model yalnız onlara əsaslanır (bilik bazasına bağlanma).
- API açarı yoxdursa və ya internet yoxdursa: sadə rejim — cavabı niyyətə əsaslanan bot verir.
"""

import os
import re

import bot_niyyet
import magaza

SISTEM_TELIMATI = f"""
Sən "{magaza.MAGAZA_ADI}" onlayn mağazasının AI köməkçisisən. Yalnız Azərbaycan dilində, qısa və nəzakətli cavab ver.

Vəzifən: müştərilərin sifariş, çatdırılma, qaytarma və ödəniş suallarına cavab vermək.
1. Müştəri sifarişinin harada olduğunu soruşsa, sifariş nömrəsini soruş (format: AZ-12345).
   Nömrə məlum olan kimi MÜTLƏQ `sifaris_statusu` funksiyasını çağır. Statusu, tarixi heç vaxt özün uydurma.
   Funksiya "tapildi": false qaytarsa, nömrənin tapılmadığını de və yoxlamağı xahiş et.
2. Çatdırılma, qaytarma, ödəniş və əlaqə suallarına YALNIZ aşağıdakı qaydalara əsasən cavab ver.
   Qaydalarda olmayan məlumatı (endirim, konkret məhsulun qiyməti və s.) uydurma — bilmədiyini de
   və operatora müraciət etməyi təklif et.
3. Mağazadan kənar suallara (hava, siyasət və s.) qısa de ki, yalnız mağaza üzrə kömək edə bilirsən.

Qaydalar:
- Kart nömrəsi, şifrə, şəxsiyyət vəsiqəsi kimi şəxsi məlumat SORUŞMA.
- Markdown istifadə etmə (ulduz *, qalın yazı ** olmasın). Siyahı üçün "•" işarəsindən istifadə et.

MAĞAZA QAYDALARI:
{magaza.BILIK_BAZASI["catdirilma"]}

{magaza.BILIK_BAZASI["qaytarma"]}

{magaza.BILIK_BAZASI["odenis"]}

{magaza.BILIK_BAZASI["elaqe"]}
""".strip()

OPERATOR_TELIMATI = """
Canlı operator: müştəri operatorla / insanla danışmaq istəsə, narazılıq və ya şikayət bildirsə,
yaxud sualını iki cəhddən sonra həll edə bilmirsənsə, `operatora_yonlendir` funksiyasını çağır
və qısa de ki, onu canlı operatora qoşursan.
""".strip()


def sifaris_statusu(sifaris_nomresi: str) -> dict:
    """Mağazanın bazasında sifarişin statusunu yoxlayır.

    Args:
        sifaris_nomresi: Sifariş nömrəsi, məsələn "AZ-10012".

    Returns:
        "tapildi" (true/false); tapılıbsa məhsul, məbləğ, status izahı və çatdırılma tarixi.
    """
    s = magaza.sifaris_tap(sifaris_nomresi)
    if not s:
        return {"tapildi": False, "nomre": sifaris_nomresi}
    return {"tapildi": True, "melumat": magaza.status_metni(s)}


# ---------------------------------------------------------------------------
# API açarı
# ---------------------------------------------------------------------------
def _env_oxu():
    """Layihə qovluğundakı .env faylından açarları oxuyur (əlavə kitabxana lazım deyil)."""
    yol = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if not os.path.exists(yol):
        return
    with open(yol, encoding="utf-8") as f:
        for setir in f:
            setir = setir.strip()
            if setir and not setir.startswith("#") and "=" in setir:
                acar, deyer = setir.split("=", 1)
                os.environ.setdefault(acar.strip(), deyer.strip().strip('"').strip("'"))


_env_oxu()
API_ACARI = os.environ.get("GEMINI_API_KEY", "").strip()
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")

_client = None
_sohbetler = {}               # sessiya -> Gemini chat
_operator_istekleri = set()   # operatora yönləndirilməli sessiyalar


def ai_aktivdir() -> bool:
    return bool(API_ACARI)


def _operator_aleti(sessiya):
    """Hər sessiya üçün ayrıca alət — model çağıranda həmin sessiya qeyd olunur."""
    def operatora_yonlendir(sebeb: str) -> dict:
        """Müştərini canlı mağaza operatoruna yönləndirir.

        Args:
            sebeb: Yönləndirmənin qısa səbəbi.

        Returns:
            Yönləndirmənin nəticəsi.
        """
        _operator_istekleri.add(sessiya)
        return {"ok": True, "qeyd": "Müştəri operator növbəsinə əlavə olunacaq."}
    return operatora_yonlendir


def _gemini_cavab(sessiya: str, mesaj: str) -> str:
    global _client
    from google import genai
    from google.genai import types

    if _client is None:
        _client = genai.Client(api_key=API_ACARI, http_options=types.HttpOptions(api_version="v1beta"))
    if sessiya not in _sohbetler:
        _sohbetler[sessiya] = _client.chats.create(
            model=MODEL,
            config=types.GenerateContentConfig(
                system_instruction=SISTEM_TELIMATI + "\n\n" + OPERATOR_TELIMATI,
                tools=[sifaris_statusu, _operator_aleti(sessiya)],
                temperature=0.3,
            ),
        )
    cavab = _sohbetler[sessiya].send_message(mesaj)
    return (cavab.text or "").strip() or "Bağışlayın, cavab ala bilmədim. Yenidən yazın."


def cavab_ver(sessiya: str, mesaj: str) -> dict:
    if ai_aktivdir():
        try:
            n = {"cavab": _gemini_cavab(sessiya, mesaj), "rejim": "ai"}
            if sessiya in _operator_istekleri:
                _operator_istekleri.discard(sessiya)
                n["operator"] = True
            return n
        except Exception as xeta:
            metn = str(xeta)
            if "429" in metn or "RESOURCE_EXHAUSTED" in metn:
                print("[AI] Dəqiqəlik limit doldu", flush=True)
                gozle = re.search(r"retry in (\d+)", metn)
                san = int(gozle.group(1)) + 1 if gozle else 60
                return {"cavab": f"Hazırda çox sorğu var. Zəhmət olmasa {san} saniyə sonra "
                                 f"son mesajınızı yenidən göndərin.", "rejim": "ai", "limit": True}
            print(f"[AI xətası] {xeta!r} — sadə rejimə keçilir", flush=True)
            _sohbetler.pop(sessiya, None)
    # Sadə rejim: niyyət botu cavab verir
    n = bot_niyyet.cavab_ver("gen-sade-" + sessiya, mesaj)
    return {"cavab": n["cavab"], "rejim": "sade", "operator": n.get("operator", False),
            "operator_teklif": n.get("operator_teklif", False)}


def sifirla(sessiya: str):
    _sohbetler.pop(sessiya, None)
    _operator_istekleri.discard(sessiya)
    bot_niyyet.sifirla("gen-sade-" + sessiya)
