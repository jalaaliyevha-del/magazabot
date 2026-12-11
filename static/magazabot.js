/* MağazaBot — 3 chatbot: qayda, niyyət, generativ */

const perde = document.getElementById("perde");
const yeniSessiya = () => Math.random().toString(36).slice(2);
const sessiyalar = { qayda: yeniSessiya(), niyyet: yeniSessiya(), generativ: yeniSessiya() };
const baslanib = {};
let aciqBot = null;
let animasiya = false;

const NIYYET_ADLARI = {
  salamlasma: "salamlaşma", tesekkur: "təşəkkür", sifaris_statusu: "sifariş statusu", catdirilma: "çatdırılma",
  qaytarma: "qaytarma", odenis: "ödəniş", naraziliq: "narazılıq", operator: "operator", elaqe: "əlaqə",
  bot_haqqinda: "bot haqqında",
};
const VARLIQ_ADLARI = { sifaris_nomresi: "sifariş nömrəsi" };

async function post(url, data) {
  const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });
  if (!r.ok) throw new Error(r.status);
  return r.json();
}

const chatEl = (bot) => document.getElementById("chat-" + bot);
const mesajlarEl = (bot) => chatEl(bot).querySelector(".mesajlar");
const duymeEl = (bot) => document.querySelector(`.bot-duyme[data-ac="${bot}"]`);

function asagiSurus(bot) { const m = mesajlarEl(bot); m.scrollTop = m.scrollHeight; }

function mesajYaz(bot, metn, kim) {
  const d = document.createElement("div");
  d.className = "msj " + kim;
  d.textContent = metn;
  mesajlarEl(bot).appendChild(d);
  asagiSurus(bot);
  return d;
}

function etiketYaz(bot, metn) {
  const d = document.createElement("div");
  d.className = "etiket";
  d.textContent = metn;
  mesajlarEl(bot).appendChild(d);
  asagiSurus(bot);
}

function secimlerYaz(bot, siyahi) {
  mesajlarEl(bot).querySelectorAll(".secimler").forEach((x) => x.remove());
  if (!siyahi || !siyahi.length) return;
  const qab = document.createElement("div");
  qab.className = "secimler";
  siyahi.forEach((s) => {
    const b = document.createElement("button");
    b.type = "button"; b.className = "secim"; b.textContent = s;
    b.addEventListener("click", () => {
      if (s === OP_QOSUL) { secimlerYaz(bot, null); mesajYaz(bot, s, "men"); operatoraQosul(bot); }
      else if (s === OP_IMTINA) { secimlerYaz(bot, null); mesajYaz(bot, "Yaxşı, davam edək. Sualınızı yazın.", "bot"); }
      else gonder(bot, s);
    });
    qab.appendChild(b);
  });
  mesajlarEl(bot).appendChild(qab);
  asagiSurus(bot);
}

function yazirGoster(bot) {
  const d = document.createElement("div");
  d.className = "msj bot yazir";
  d.innerHTML = "<i></i><i></i><i></i>";
  mesajlarEl(bot).appendChild(d);
  asagiSurus(bot);
  return d;
}

/* ---------- Mesaj göndərmək ---------- */
async function gonder(bot, metn, gizli = false) {
  metn = metn.trim();
  if (!gizli) {
    if (!metn) return;
    secimlerYaz(bot, null);
    mesajYaz(bot, metn, "men");
  }
  const yazir = yazirGoster(bot);
  const t0 = performance.now();
  try {
    const n = await post("/api/bot/" + bot, { sessiya: sessiyalar[bot], mesaj: metn });
    // qayda və niyyət botları ani cavab verir — "yazır..." görünsün deyə qısa gecikmə
    const qalan = 350 - (performance.now() - t0);
    if (qalan > 0) await new Promise((r) => setTimeout(r, qalan));
    yazir.remove();
    mesajYaz(bot, n.cavab, "bot");

    if (bot === "qayda") secimlerYaz(bot, n.duymeler);
    if (bot === "niyyet") {
      const ad = n.niyyet ? (NIYYET_ADLARI[n.niyyet] || n.niyyet) : "tanınmadı";
      let e = `🎯 Niyyət: ${ad}` + (n.niyyet ? ` · ${Math.round((n.eminlik || 0) * 100)}%` : "");
      const v = Object.entries(n.varliqlar || {});
      if (v.length) e += "  |  Varlıqlar: " + v.map(([k, x]) => `${VARLIQ_ADLARI[k] || k}=${x}`).join(", ");
      etiketYaz(bot, e);
    }
    if (bot === "generativ") {
      etiketYaz(bot, n.rejim === "ai"
        ? `✨ Gemini cavabı · ${((n.muddet_ms ?? (performance.now() - t0)) / 1000).toFixed(1)} san`
        : "⚙ AI əlçatan deyil — sadə rejim cavab verdi");
    }
    if (n.operator) operatoraQosul(bot);
    else if (n.operator_teklif) secimlerYaz(bot, [OP_QOSUL, OP_IMTINA]);
  } catch {
    yazir.remove();
    mesajYaz(bot, "Serverlə əlaqə yoxdur. Proqramın işlədiyini yoxlayın.", "bot");
  }
}

/* ---------- Canlı operator ---------- */
const OP_QOSUL = "👤 Operatora qoşul";
const OP_IMTINA = "Yox, botla davam edim";
const opRejim = {}; // bot -> { id, son, taymer, status }

function sistemYaz(bot, metn) {
  const d = document.createElement("div");
  d.className = "sistem";
  d.textContent = metn;
  mesajlarEl(bot).appendChild(d);
  asagiSurus(bot);
}

function operatorMesajYaz(bot, ad, metn) {
  const d = document.createElement("div");
  d.className = "msj operator";
  const b = document.createElement("b");
  b.textContent = "👤 " + ad;
  d.append(b, document.createTextNode(metn));
  mesajlarEl(bot).appendChild(d);
  asagiSurus(bot);
}

function zolaqYenile(bot, status, operator, novbe) {
  const el = chatEl(bot);
  const z = el.querySelector(".op-zolaq");
  if (!status) { z.hidden = true; el.classList.remove("op-rejim"); return; }
  z.hidden = false;
  el.classList.add("op-rejim");
  z.classList.toggle("gozleyir", status === "gozleyir");
  z.querySelector(".op-metn").textContent = status === "gozleyir"
    ? `⏳ Operator gözlənilir${novbe ? ` · növbədə ${novbe}-ci` : ""}`
    : `🟢 ${operator} ilə danışırsınız`;
}

function tarixce(bot) {
  return [...mesajlarEl(bot).querySelectorAll(".msj:not(.yazir)")].map((m) => ({
    kim: m.classList.contains("men") ? "musteri" : m.classList.contains("operator") ? "operator" : "bot",
    metn: m.innerText,
  }));
}

async function operatoraQosul(bot) {
  if (opRejim[bot]) return;
  secimlerYaz(bot, null);
  opRejim[bot] = { id: null, son: 0, taymer: null, status: "gozleyir" };
  try {
    const n = await post("/api/operator/qosul", { bot, sessiya: sessiyalar[bot], tarixce: tarixce(bot) });
    opRejim[bot].id = n.id;
    zolaqYenile(bot, "gozleyir", null, n.novbe);
    sistemYaz(bot, `Müraciət №${n.id} yaradıldı. Operator qoşulana qədər yazdıqlarınız ona çatacaq.`);
    opRejim[bot].taymer = setInterval(() => operatorYoxla(bot), 1500);
  } catch {
    delete opRejim[bot];
    sistemYaz(bot, "Operatora qoşulmaq alınmadı.");
  }
}

async function operatorYoxla(bot) {
  const r = opRejim[bot];
  if (!r || !r.id) return;
  let n;
  try {
    n = await fetch(`/api/operator/veziyyet?id=${r.id}&son=${r.son}`).then((x) => x.json());
  } catch { return; }
  if (n.status === "yoxdur") { operatorRejimiBitir(bot, "Müraciət tapılmadı (server yenidən başladı)."); return; }
  r.son = n.say;
  let yeni = false;
  for (const m of n.mesajlar) {
    if (m.kim === "operator") { operatorMesajYaz(bot, n.operator || "Operator", m.metn); yeni = true; }
    else if (m.kim === "sistem" && !m.metn.startsWith("Müştəri")) sistemYaz(bot, m.metn);
  }
  if (yeni && aciqBot !== bot) duymeEl(bot).classList.add("bildiris");
  if (n.status === "bitib") { operatorRejimiBitir(bot, "Bot yenidən aktivdir."); return; }
  if (n.status !== r.status || n.status === "gozleyir") zolaqYenile(bot, n.status, n.operator, n.novbe);
  r.status = n.status;
}

async function musteriBitir(bot) {
  const r = opRejim[bot];
  if (!r) return;
  if (r.id) await post("/api/operator/musteri-bitir", { id: r.id }).catch(() => {});
  operatorRejimiBitir(bot, "Operatorla söhbət bitdi. Bot yenidən aktivdir.");
}

function operatorRejimiBitir(bot, mesaj) {
  const r = opRejim[bot];
  if (r) clearInterval(r.taymer);
  delete opRejim[bot];
  zolaqYenile(bot, null);
  if (mesaj) sistemYaz(bot, mesaj);
  if (bot === "qayda") gonder("qayda", "başla", true);
}

/* ---------- Salamlama ---------- */
function salamla(bot) {
  mesajlarEl(bot).innerHTML = "";
  if (bot === "qayda") {
    gonder("qayda", "başla", true);
  } else if (bot === "niyyet") {
    mesajYaz(bot, "Salam! Mən niyyətə əsaslanan botam. Sualınızı sərbəst yazın — niyyətinizi və sifariş nömrəsini özüm tanıyacağam.", "bot");
    secimlerYaz(bot, ["Sifarişim hələ çatmayıb", "Çatdırılma neçə günə olur?", "Məhsulu necə qaytarım?", "Kartla ödəmək olar?"]);
  } else {
    mesajYaz(bot, "Salam! Mən generativ AI köməkçiyəm. Mənimlə adi insan kimi danışa bilərsiniz. Sizə necə kömək edim?", "bot");
    secimlerYaz(bot, ["Sifarişim hələ gəlməyib", "Ölçü uyğun gəlmədi, nə edim?", "Rayonlara çatdırırsınız?"]);
  }
}

/* ---------- Açılış / bağlanış animasiyası: düymədən ekranın ortasına sürüşür ---------- */
function yerDeyisme(bot) {
  const d = duymeEl(bot).getBoundingClientRect();
  const c = chatEl(bot).getBoundingClientRect();
  const dx = d.left + d.width / 2 - (c.left + c.width / 2);
  const dy = d.top + d.height / 2 - (c.top + c.height / 2);
  const olcu = d.width / c.width;
  return `translate(calc(-50% + ${dx}px), calc(-50% + ${dy}px)) scale(${olcu})`;
}
const MERKEZ = "translate(-50%, -50%) scale(1)";

async function ac(bot) {
  if (animasiya || aciqBot === bot) return;
  if (aciqBot) await bagla();
  animasiya = true;
  aciqBot = bot;
  const el = chatEl(bot);
  el.hidden = false;
  const bash = yerDeyisme(bot);
  perde.classList.add("acig");
  duymeEl(bot).classList.add("gizlen");
  duymeEl(bot).classList.remove("bildiris");
  if (!baslanib[bot]) { salamla(bot); baslanib[bot] = true; }
  await el.animate(
    [{ transform: bash, opacity: 0, borderRadius: "50%" },
     { opacity: 1, offset: 0.35 },
     { transform: MERKEZ, opacity: 1, borderRadius: "22px" }],
    { duration: 520, easing: "cubic-bezier(.2,.85,.25,1)" }
  ).finished;
  animasiya = false;
  el.querySelector("input").focus();
}

async function bagla() {
  if (!aciqBot || animasiya) return;
  animasiya = true;
  const bot = aciqBot;
  const el = chatEl(bot);
  perde.classList.remove("acig");
  const a = el.animate(
    [{ transform: MERKEZ, opacity: 1, borderRadius: "22px" },
     { opacity: 1, offset: 0.65 },
     { transform: yerDeyisme(bot), opacity: 0, borderRadius: "50%" }],
    { duration: 420, easing: "cubic-bezier(.5,0,.75,.3)", fill: "forwards" }
  );
  await a.finished;
  el.hidden = true;
  a.cancel();
  duymeEl(bot).classList.remove("gizlen");
  aciqBot = null;
  animasiya = false;
}

/* ---------- Nümayiş rejimi: ?ac=niyyet&yaz=mesaj1&yaz=mesaj2 ---------- */
window.addEventListener("load", async () => {
  const p = new URLSearchParams(location.search);
  const bot = p.get("ac");
  if (p.get("ekran")) document.body.classList.add("ekran");
  if (!["qayda", "niyyet", "generativ"].includes(bot)) return;
  ac(bot);
  await new Promise((r) => setTimeout(r, 900));
  for (const m of p.getAll("yaz")) {
    await new Promise((r) => setTimeout(r, 500));
    await gonder(bot, m);
  }
  await new Promise((r) => setTimeout(r, 1500));
});

/* ---------- Hadisələr ---------- */
document.querySelectorAll("[data-ac]").forEach((b) => b.addEventListener("click", () => ac(b.dataset.ac)));
perde.addEventListener("click", bagla);
document.addEventListener("keydown", (e) => { if (e.key === "Escape") bagla(); });

["qayda", "niyyet", "generativ"].forEach((bot) => {
  const el = chatEl(bot);
  el.querySelector(".bagla").addEventListener("click", bagla);
  el.querySelector(".yeni").addEventListener("click", async () => {
    if (opRejim[bot]) { await musteriBitir(bot); }
    await post("/api/bot/sifirla", { bot, sessiya: sessiyalar[bot] }).catch(() => {});
    sessiyalar[bot] = yeniSessiya();
    salamla(bot);
  });
  el.querySelector(".op-duyme").addEventListener("click", () => {
    if (opRejim[bot]) return;
    mesajYaz(bot, OP_QOSUL, "men");
    operatoraQosul(bot);
  });
  el.querySelector(".op-bitir").addEventListener("click", () => musteriBitir(bot));
  el.querySelector(".chat-forma").addEventListener("submit", (e) => {
    e.preventDefault();
    const input = el.querySelector("input");
    const metn = input.value.trim();
    input.value = "";
    if (!metn) return;
    if (opRejim[bot] && opRejim[bot].id) {
      // Operator rejimi: mesaj bota yox, operatora gedir
      mesajYaz(bot, metn, "men");
      post("/api/operator/musteri", { id: opRejim[bot].id, metn }).catch(() => sistemYaz(bot, "Mesaj göndərilmədi."));
    } else {
      gonder(bot, metn);
    }
  });
});
