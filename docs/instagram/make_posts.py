"""Almas feed posts for Instagram and the Facebook Page: 34 portrait images (1080x1350) with French captions.

    python docs/instagram/make_posts.py        (needs the network: live till prices, Google Fonts)

Writes docs/instagram/posts/NN-<slug>.jpg and posts/posts.json ({file, kind, caption_ig, caption_fb, link}) in
posting order: the 24 products first (the 3 best sellers of each of the 8 shelves, by the till's own ranking, live
prices), then the 10 information posts, the welcome post last so it ends up first on the profile grid.
Same look and facts as the stories (make_instagram.py): Arabic first on the image, French under it; captions in
French. Nothing is invented: prices from the till, descriptions from site/descriptions.json, delivery, payment and
points from site/config.json and the back office rules.
"""
import json, re, unicodedata
from pathlib import Path
from playwright.sync_api import sync_playwright

import make_instagram as mi

HERE = Path(__file__).parent
OUT = HERE / "posts"
ROOT = HERE.parent.parent
DESC = json.loads((ROOT / "site" / "descriptions.json").read_text(encoding="utf-8"))
CFG = mi.CFG
e = mi.e
PER = 3
WA = mi.WA
HOURS = f"{CFG['hours']['open'].replace(':00', 'h')} à {CFG['hours']['close'].replace(':00', 'h')}"

CSS = f"""
html,body{{margin:0;width:1080px;height:1350px;overflow:hidden}}
body{{background:radial-gradient(ellipse at 50% 38%, {mi.PAPER} 0, #f9eedd 52%, #ecd6b5 100%);font-family:Cairo,sans-serif;color:{mi.INK};position:relative}}
.lat{{font-family:"Cormorant Garamond",serif}}
.brand{{position:absolute;top:56px;left:0;right:0;text-align:center;font-weight:700;font-size:30px;letter-spacing:.06em;color:{mi.BODY}}}
.brand b{{color:{mi.TERRA}}}
.foot{{position:absolute;bottom:52px;left:60px;right:60px;text-align:center;font-weight:700;font-size:30px;color:{mi.BODY}}}
.foot b{{color:{mi.INK}}}
.disc{{border-radius:50%;background:#fff;display:grid;place-items:center;box-shadow:0 30px 60px -30px rgba(80,40,10,.45), 0 0 0 10px rgba(211,154,48,.18)}}
"""
FOOT = f'<div class="foot" dir="rtl">اطلب على <b dir="ltr">{mi.SITE}</b> · واتساب <b dir="ltr">{WA}</b></div>'


def page(body, extra=""):
    return f'<!doctype html><html><head><meta charset="utf-8">{mi.FONTS}<style>{CSS}{extra}</style></head><body>{body}</body></html>'


def product_post(key, p, cat):
    unit_ar, unit_fr = ("درهم للكيلو", "MAD / kg") if p["unit"] == "kg" else ("درهم للقطعة", "MAD / pièce")
    src = mi.photo_of(p)
    pic = (f'<img src="{e(src)}" style="width:600px;height:600px;object-fit:cover;border-radius:40px;box-shadow:0 40px 70px -30px rgba(70,35,10,.6)">'
           if src else mi.bowl(mi.colour_of(p), 560))
    return page(f"""<div class="brand">{mi.svg(key, 34, mi.TERRA, 2.4)} &nbsp;<b dir="rtl">{e(cat['ar'])}</b> · {e(cat['fr'])}</div>
<div style="position:absolute;top:130px;left:0;right:0;display:flex;flex-direction:column;align-items:center;text-align:center">
  {pic}
  <div style="font-weight:800;font-size:{80 if len(p['ar']) < 16 else 64}px;line-height:1.15;margin-top:34px;padding:0 60px" dir="rtl">{e(p['ar'])}</div>
  <div class="lat" style="font-weight:700;font-size:50px;color:#3a2a20;padding:0 60px">{e(p['fr'])}</div>
  <div style="margin-top:22px;display:inline-flex;align-items:baseline;gap:16px;padding:12px 36px;border-radius:999px;background:{mi.INK};color:#fff" dir="rtl">
    <span style="font-weight:800;font-size:58px">{e(fmt(p['price']))}</span><span style="font-weight:700;font-size:32px">{unit_ar}</span>
    <span class="lat" style="font-weight:600;font-size:28px;opacity:.8" dir="ltr">· {unit_fr}</span></div>
</div>{FOOT}""", mi.BOWL_CSS)


def info_post(key, title_ar, title_fr, text_ar, text_fr):
    return page(f"""<div class="brand">ALMAS · <b>معشبة ألماس</b></div>
<div style="position:absolute;top:190px;left:0;right:0;display:flex;flex-direction:column;align-items:center;text-align:center;padding:0 70px">
  <div class="disc" style="width:300px;height:300px">{mi.svg(key, 170)}</div>
  <div style="font-weight:800;font-size:74px;line-height:1.2;margin-top:48px" dir="rtl">{e(title_ar)}</div>
  <div class="lat" style="font-weight:700;font-size:50px;color:#3a2a20;margin-top:4px">{e(title_fr)}</div>
  <div style="font-weight:700;font-size:38px;line-height:1.5;color:{mi.TERRA};margin-top:30px" dir="rtl">{mi.ltr(text_ar)}</div>
  <div class="lat" style="font-weight:600;font-size:34px;line-height:1.35;color:{mi.BODY};margin-top:10px">{e(text_fr)}</div>
</div>{FOOT}""")


def welcome_post(logo):
    return page(f"""<div style="position:absolute;top:120px;left:0;right:0;display:flex;flex-direction:column;align-items:center;text-align:center;padding:0 70px">
  <img src="{logo}" style="height:400px">
  <div style="font-weight:800;font-size:84px;line-height:1.15;margin-top:24px" dir="rtl">توابل وأعشاب بالكيلو</div>
  <div class="lat" style="font-weight:700;font-size:54px;color:#3a2a20">Épices &amp; herbes au kilo</div>
  <div style="font-weight:700;font-size:38px;color:{mi.TERRA};margin-top:26px" dir="rtl">من متجرنا في القصر الصغير قرب طنجة، بأسعار المتجر</div>
  <div class="lat" style="font-weight:600;font-size:34px;color:{mi.BODY};margin-top:8px">Depuis notre boutique de Ksar Sghir, près de Tanger, aux prix du magasin</div>
  <div style="margin-top:36px;padding:18px 44px;border-radius:999px;background:{mi.INK};color:#fff;font-weight:800;font-size:44px" dir="ltr">{mi.SITE}</div>
</div>{FOOT}""")


def fmt(x):
    x = float(x)
    return str(int(x)) if x == int(x) else ("%.2f" % x).rstrip("0").rstrip(".")


def tag(s):
    s = unicodedata.normalize("NFKD", s.split("(")[0]).encode("ascii", "ignore").decode()
    return "#" + re.sub(r"[^a-z0-9]", "", s.lower())


COMMON = ["#almas5", "#herboristerie", "#epices", "#epicesmarocaines", "#cuisinemarocaine", "#maroc", "#tanger",
          "#tetouan", "#ksarsghir", "#nordmaroc", "#produitsnaturels", "#livraisonmaroc", "#marocainsdumonde"]
SHELF_TAGS = {
    "spices": ["#epicesaukilo", "#tajine", "#saveursdumaroc"],
    "blends": ["#raselhanout", "#melangedepices", "#tajine"],
    "herbs": ["#herbesaromatiques", "#plantes", "#infusion"],
    "seeds": ["#fruitssecs", "#graines", "#amandes"],
    "pastry": ["#patisseriemarocaine", "#patisserie", "#faitmaison"],
    "pantry": ["#epicerie", "#epiceriefine", "#faitmaison"],
    "beauty": ["#henne", "#beautenaturelle", "#hammam"],
    "incense": ["#encens", "#musc", "#bakhour"],
}
FOOTER_IG = (f"🌿 Almas, herboristerie à Ksar Sghir, près de Tanger : épices et herbes au kilo, aux prix du magasin.\n"
             f"🛒 Commandez sur {mi.SITE} (lien en bio) ou sur WhatsApp au {WA}.\n"
             "🚚 Livraison au Maroc : 35 MAD, en 1 à 2 jours · Europe : 350 MAD, en 2 à 5 jours (9 pays).\n"
             "💵 Paiement à la livraison, au magasin ou par virement.")


def footer_fb(link):
    return FOOTER_IG.replace(f"Commandez sur {mi.SITE} (lien en bio)", f"Commandez ici : {link}")


INFO = [  # key icon, title ar, title fr, text ar, text fr, caption body (French), link path
    ("order", "اطلب في دقيقتين", "Commandez en 2 minutes", "اختر منتجاتك على الموقع، أرسل الطلب، ونتصل بك للتأكيد",
     "Choisissez sur le site, envoyez, nous vous appelons pour confirmer",
     "Commander chez Almas prend deux minutes :\n1. Choisissez vos produits sur almas5.com, au kilo ou à la pièce, aux prix du magasin.\n2. Envoyez la commande avec votre nom, votre téléphone et votre adresse.\n3. Nous vous appelons pour confirmer le prix, la livraison et l'heure.", "fr/"),
    ("delivery", "التوصيل داخل المغرب 35 درهمًا", "Livraison au Maroc : 35 MAD", "يصلك الطلب خلال يوم إلى يومين",
     "Votre commande arrive en 1 à 2 jours",
     "Livraison partout au Maroc pour 35 MAD, en 1 à 2 jours. Vous payez à la livraison, au magasin ou par virement.", "fr/delivery/"),
    ("delivery", "إلى أوروبا 350 درهمًا", "Europe : 350 MAD", "خلال 2 إلى 5 أيام إلى 9 دول",
     "En 2 à 5 jours · Belgique, France, Allemagne, Italie, Pays-Bas, Portugal, Espagne, Suède, Suisse",
     "Les épices de chez nous, livrées chez vous en Europe : 350 MAD, en 2 à 5 jours, en Belgique, France, Allemagne, Italie, Pays-Bas, Portugal, Espagne, Suède et Suisse.", "fr/delivery/"),
    ("delivery", "الدفع كما يناسبك", "Payez comme vous voulez", "عند الاستلام، أو في المتجر، أو بتحويل بنكي",
     "À la livraison, au magasin ou par virement",
     "Payez comme vous préférez : en espèces à la livraison, au magasin, ou par virement bancaire.", "fr/"),
    ("pro", "للمطاعم والفنادق وقاعات الأفراح", "Restaurants, hôtels, salles des fêtes", "توابل وأعشاب بالكيلو وطلب دوري وعرض سعر",
     "Au kilo, commandes régulières, devis sur demande",
     "Vous êtes un restaurant, un hôtel, un traiteur ou une salle des fêtes ? Épices, herbes et mélanges au kilo pour les cuisines professionnelles, commandes régulières (chaque semaine, deux semaines ou mois) et devis sur demande.", "fr/pro/"),
    ("points", "نقاط مع كل طلب", "Des points à chaque commande", "نقطة عن كل 10 دراهم · كل 100 نقطة = خصم 10 دراهم",
     "1 point par 10 MAD · 100 points = 10 MAD de remise",
     "Chaque commande livrée vous rapporte des points : 1 point par tranche de 10 MAD. Dès 100 points, vous obtenez 10 MAD de remise sur une prochaine commande (jusqu'à 10 % de la commande). Les points restent valables 12 mois après votre dernier achat.", "fr/"),
    ("points", "ادعُ صديقًا", "Invitez un ami", "100 نقطة لك و100 نقطة لصديقك",
     "100 points pour vous, 100 points pour votre ami",
     "Invitez un ami avec votre lien (dans « Mes commandes » sur le site) : quand sa première commande d'au moins 200 MAD est livrée, vous recevez 100 points et lui aussi.", "fr/"),
    ("visit", "زورونا في القصر الصغير", "Venez à la boutique", "مفتوح كل يوم من 10 إلى 22",
     f"Ksar Sghir, près de Tanger · tous les jours de {HOURS}",
     f"Notre boutique est à Ksar Sghir, près de Tanger, ouverte tous les jours de {HOURS}. Itinéraire Google Maps et Waze sur almas5.com.", "fr/#visit"),
    ("order", "ألماس على هاتفك", "Almas sur votre téléphone", "تطبيق أندرويد أو تطبيق الويب، وإشعار حين يصل طلبك",
     "Application Android ou web, et une notification quand votre commande avance",
     "Installez Almas sur votre téléphone : l'application Android (accès anticipé sur Google Play) ou l'application web, sans téléchargement, aussi sur iPhone. Votre panier et vos commandes restent sur votre téléphone, et vous recevez une notification quand votre commande est confirmée, préparée ou livrée.", "fr/"),
]
INFO_TAGS = ["#almas5", "#herboristerie", "#epices", "#epicesmarocaines", "#maroc", "#tanger", "#tetouan", "#ksarsghir",
             "#livraisonmaroc", "#marocainsdumonde", "#cuisinemarocaine"]


def main():
    source, cats, products = mi.catalogue()
    print("catalogue:", source, len(products), "products")
    logo = "data:image/png;base64," + __import__("base64").b64encode((ROOT / "app" / "assets" / "branding" / "almas_logo.png").read_bytes()).decode()
    OUT.mkdir(exist_ok=True)
    for old in OUT.glob("*.jpg"):
        old.unlink()
    posts = []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        pg = b.new_page(viewport={"width": 1080, "height": 1350})

        def shoot(doc, name):
            pg.set_content(doc, wait_until="networkidle", timeout=60000)
            pg.evaluate("document.fonts.ready")
            pg.wait_for_timeout(150)
            path = OUT / name
            pg.screenshot(path=str(path), type="jpeg", quality=90)
            return path.name

        n = 0
        for key in mi.SHELVES:
            cat = {"ar": cats[key].get("ar", mi.ICONS[key][0]), "fr": cats[key].get("fr", mi.ICONS[key][1])}
            tops = sorted([p for p in products if p["cat"] == key], key=lambda p: -(p.get("rank") or 0))[:PER]
            for p in tops:
                n += 1
                link = f"https://almas5.com/fr/p/{p['id']}/"
                per = "le kilo" if p["unit"] == "kg" else "la pièce"
                desc = (DESC.get(p["id"], {}) or {}).get("fr", "")
                head = f"{p['fr']} ({p['ar']}) · {fmt(p['price'])} MAD {per}\n\n{desc}".strip()
                tags = " ".join(dict.fromkeys(COMMON + SHELF_TAGS[key] + [tag(p["fr"])]))
                posts.append({"file": shoot(product_post(key, p, cat), f"{n:02d}-{key}-{p['id']}.jpg"), "kind": "product", "id": p["id"],
                              "caption_ig": head + "\n\n" + FOOTER_IG + "\n\n" + tags,
                              "caption_fb": head + "\n\n" + footer_fb(link) + "\n\n" + " ".join(tags.split()[:8]), "link": link})
        for k, tar, tfr, xar, xfr, body, path in INFO:
            n += 1
            link = "https://almas5.com/" + path
            posts.append({"file": shoot(info_post(k, tar, tfr, xar, xfr), f"{n:02d}-info-{k}.jpg"), "kind": "info",
                          "caption_ig": f"{tfr}\n\n{body}\n\n{FOOTER_IG}\n\n" + " ".join(INFO_TAGS),
                          "caption_fb": f"{tfr}\n\n{body}\n\n{footer_fb(link)}\n\n" + " ".join(INFO_TAGS[:8]), "link": link})
        n += 1
        posts.append({"file": shoot(welcome_post(logo), f"{n:02d}-welcome.jpg"), "kind": "info",
                      "caption_ig": "Bienvenue chez Almas, معشبة ألماس !\n\nÉpices, herbes et mélanges au kilo, fruits secs, pâtisserie, henné et encens, depuis notre boutique de Ksar Sghir, près de Tanger, aux prix du magasin.\n\n" + FOOTER_IG + "\n\n" + " ".join(INFO_TAGS),
                      "caption_fb": "Bienvenue chez Almas, معشبة ألماس !\n\nÉpices, herbes et mélanges au kilo, fruits secs, pâtisserie, henné et encens, depuis notre boutique de Ksar Sghir, près de Tanger, aux prix du magasin.\n\n" + footer_fb("https://almas5.com/fr/") + "\n\n" + " ".join(INFO_TAGS[:8]),
                      "link": "https://almas5.com/fr/"})
        b.close()
    (OUT / "posts.json").write_text(json.dumps(posts, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(posts), "posts in", OUT)


if __name__ == "__main__":
    main()
