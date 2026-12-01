"""Almas carousels for Instagram and the Facebook Page, plus a story for each (owner, 2026-12-01: "like the ones we
did for SoleSilk, same logic or better, and schedule them").

    python docs/instagram/make_carousels.py         (needs the network: live till prices, Google Fonts)

Writes docs/instagram/carousels/NN-key-S.jpg (1080x1350, 4 slides each), NN-key-story.jpg (1080x1920),
carousels/carousels.json ({key, kind, slides, story, caption_ig, caption_fb, link}) and carousels/sheet.jpg.

The SoleSilk logic, in Almas colours: 1 the hook and the hero product with its price, 2 why order from us (dark),
3 the shelf's best sellers with their prices, 4 how to order. 8 shelf carousels for homes, then 3 for professionals
(restaurants, hotels, weddings and caterers). Arabic first on the pictures, French under it; captions in French with
an Arabic line. Nothing is invented: prices and ranking from the till's live catalogue, the professional offer word
for word from the website's /pro page, delivery, payment and points from the shop's rules.
"""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright
from PIL import Image

import make_instagram as mi
import make_posts as mp

HERE = Path(__file__).parent
OUT = HERE / "carousels"
DESC = mp.DESC
e, WA, SITE = mi.e, mi.WA, mi.SITE
CREAM, PAPER, INK, BODY, TERRA, OLIVE, GOLD = mi.CREAM, mi.PAPER, mi.INK, mi.BODY, mi.TERRA, mi.OLIVE, mi.GOLD

SHELF_HOOK = {  # key: (Arabic hook, French hook)
    "spices": ("توابل المطبخ المغربي بالكيلو", "Les épices de la cuisine marocaine, au kilo"),
    "blends": ("خلطات جاهزة لطاجين اليوم", "Des mélanges prêts pour le tajine du jour"),
    "herbs": ("أعشاب لكل يوم", "Les herbes de tous les jours"),
    "seeds": ("فواكه جافة وبذور بالكيلو", "Fruits secs et graines au kilo"),
    "pastry": ("لوازم الحلويات في مكان واحد", "Tout pour la pâtisserie, au même endroit"),
    "pantry": ("بقالة البيت بأسعار المتجر", "L'épicerie de la maison, aux prix du magasin"),
    "beauty": ("الحناء وعناية الحمام", "Henné et soins du hammam"),
    "incense": ("البخور والمسك للبيت", "Encens et musc pour la maison"),
}
WHY = [  # the shop's own rules (site/config.json, the back office), the same lines as the stories
    ("بالكيلو أو بالقطعة، بأسعار المتجر", "Au kilo ou à la pièce, aux prix du magasin"),
    ("التوصيل داخل المغرب 35 درهمًا، خلال يوم إلى يومين", "Livraison au Maroc : 35 MAD, en 1 à 2 jours"),
    ("الدفع عند الاستلام أو في المتجر أو بالتحويل البنكي", "Paiement à la livraison, au magasin ou par virement"),
    ("نقطة عن كل 10 دراهم، و100 نقطة تساوي خصم 10 دراهم", "1 point par 10 MAD · 100 points = 10 MAD de remise"),
]
PRO_POINTS = list(zip(mi.build.T["ar"]["pro_points"], mi.build.T["fr"]["pro_points"]))   # word for word from /pro
PRO = [  # key, icon, Arabic hook, French hook, caption opening (French)
    ("restaurants", "pro", "توابل مطعمك بالكيلو", "Les épices de votre restaurant, au kilo",
     "Restaurants, snacks, cafés : vos épices, herbes et mélanges au kilo, depuis notre boutique de Ksar Sghir, près de Tanger."),
    ("hotels", "pro", "مطبخ فندقك من متجر واحد", "La cuisine de votre hôtel, d'une seule boutique",
     "Hôtels, maisons d'hôtes, riads : épices, herbes, mélanges, fruits secs et produits de pâtisserie au kilo, au même endroit."),
    ("events", "pro", "توابل الأعراس والمناسبات", "Épices pour mariages, fêtes et traiteurs",
     "Mariages, fêtes, traiteurs, salles des fêtes : épices, mélanges et produits de pâtisserie au kilo, en grande quantité sur demande."),
]

CSS = f"""
html,body{{margin:0;width:1080px;overflow:hidden}}
body{{font-family:Cairo,sans-serif;color:{INK};position:relative}}
.lat{{font-family:"Cormorant Garamond",serif}}
.cream{{background:radial-gradient(ellipse at 50% 35%, {PAPER} 0, #f9eedd 55%, #ecd6b5 100%)}}
.dark{{background:#211a16;color:#fff}}
.terra{{background:linear-gradient(160deg,#b45a3b 0,{TERRA} 55%,#7f3a25 100%);color:#fff}}
.top{{position:absolute;left:60px;right:60px;display:flex;justify-content:space-between;align-items:center}}
.logo{{font-weight:800;font-size:34px;letter-spacing:.04em}}
.logo b{{color:{TERRA}}}
.dark .logo b,.terra .logo b{{color:{GOLD}}}
.pill{{border-radius:999px;padding:10px 26px;font-weight:700;font-size:25px;background:{INK};color:#fff}}
.ph{{border-radius:44px;object-fit:cover;background:#fff;box-shadow:0 34px 70px -34px rgba(70,35,10,.55)}}
.price{{display:inline-flex;align-items:baseline;gap:14px;padding:14px 40px;border-radius:999px;background:{GOLD};color:{INK}}}
.n{{flex:0 0 72px;height:72px;border-radius:50%;background:{GOLD};color:{INK};display:grid;place-items:center;font-weight:800;font-size:40px}}
.row{{display:flex;gap:28px;align-items:center;margin-bottom:34px}}
.cell{{background:#fff;border-radius:34px;padding:18px;text-align:center;box-shadow:0 20px 40px -26px rgba(70,35,10,.5)}}
"""


def page(body, cls, h):
    return (f'<!doctype html><html><head><meta charset="utf-8">{mi.FONTS}<style>{CSS}{mi.BOWL_CSS}'
            f'html,body{{height:{h}px}}</style></head><body class="{cls}">{body}</body></html>')


def unit(p):
    return ("درهم للكيلو", "MAD / kg") if p["unit"] == "kg" else ("درهم للقطعة", "MAD / pièce")


def pic(p, size, radius=44):
    src = mi.photo_of(p)
    if src:
        return f'<img class="ph" src="{e(src)}" style="width:{size}px;height:{size}px;border-radius:{radius}px">'
    return mi.bowl(mi.colour_of(p), size)


def top(y, light=False, badge=True):
    b = (f'<div class="pill" style="background:{GOLD if light else INK};color:{INK if light else "#fff"}" dir="rtl">'
         f'الدفع عند الاستلام · <span class="lat" dir="ltr">Paiement à la livraison</span></div>') if badge else ""
    return f'<div class="top" style="top:{y}px"><div class="logo" dir="rtl"><b>ألماس</b> · ALMAS</div>{b}</div>'


def hook_slide(h_ar, h_fr, hero, h=1350, y0=56):
    """1: the hook, the hero product, its price."""
    u_ar, u_fr = unit(hero)
    size = 640 if h == 1350 else 600  # the story keeps clear room above its almas5.com button
    return page(f"""{top(y0)}
<div style="position:absolute;top:{y0 + 100}px;left:0;right:0;display:flex;flex-direction:column;align-items:center;text-align:center;padding:0 60px">
  <div style="font-weight:800;font-size:{76 if len(h_ar) < 22 else 64}px;line-height:1.2" dir="rtl">{e(h_ar)}</div>
  <div class="lat" style="font-weight:700;font-size:44px;color:#3a2a20;margin-top:6px">{e(h_fr)}</div>
  <div style="margin-top:34px">{pic(hero, size)}</div>
  <div style="font-weight:800;font-size:44px;margin-top:26px" dir="rtl">{e(hero['ar'])} <span class="lat" style="font-weight:700;font-size:38px;color:{BODY}" dir="ltr">· {e(hero['fr'])}</span></div>
  <div class="price" style="margin-top:16px" dir="rtl"><span style="font-weight:800;font-size:56px">{e(mp.fmt(hero['price']))}</span>
    <span style="font-weight:700;font-size:32px">{u_ar}</span><span class="lat" style="font-weight:700;font-size:28px" dir="ltr">· {u_fr}</span></div>
</div>""", "cream", h)


def why_slide(title_ar, title_fr, points):
    """2: why order from us, on the dark slide."""
    rows = "".join(f"""<div class="row" dir="rtl"><div class="n">{i}</div><div>
  <div style="font-weight:700;font-size:40px;line-height:1.35">{e(a)}</div>
  <div class="lat" style="font-weight:600;font-size:32px;color:#e6d7c3;line-height:1.3;text-align:right" dir="ltr">{e(f)}</div></div></div>"""
                   for i, (a, f) in enumerate(points, 1))
    return page(f"""{top(56, True, False)}
<div style="position:absolute;top:190px;left:70px;right:70px">
  <div style="font-weight:800;font-size:76px;line-height:1.15" dir="rtl">{e(title_ar)}</div>
  <div class="lat" style="font-weight:700;font-size:48px;color:{GOLD};margin-bottom:60px" dir="rtl"><span dir="ltr">{e(title_fr)}</span></div>
  {rows}
</div>
<div style="position:absolute;bottom:60px;left:0;right:0;text-align:center;font-weight:800;font-size:40px;color:{GOLD}">{SITE}</div>""", "dark", 1350)


def desc_slide(p, cat, d):
    """a product's 2nd slide: what it is, in the website's own words, on the dark slide."""
    u_ar, u_fr = unit(p)
    chips = [(f"{mp.fmt(p['price'])} {u_ar}", u_fr), ("التوصيل 35 درهمًا", "Livraison 35 MAD"), ("الدفع عند الاستلام", "Paiement à la livraison")]
    chip = "".join(f'<div style="padding:12px 26px;border-radius:999px;border:3px solid {GOLD};font-weight:700;font-size:30px" dir="rtl">{e(a)} · '
                   f'<span class="lat" dir="ltr">{e(f)}</span></div>' for a, f in chips)
    return page(f"""{top(56, True, False)}
<div style="position:absolute;top:170px;left:70px;right:70px;text-align:right" dir="rtl">
  <div style="font-weight:700;font-size:32px;color:{GOLD}">{e(cat['ar'])} · <span class="lat" dir="ltr">{e(cat['fr'])}</span></div>
  <div style="font-weight:800;font-size:{70 if len(p['ar']) < 18 else 56}px;line-height:1.2;margin-top:10px">{e(p['ar'])}</div>
  <div class="lat" style="font-weight:700;font-size:46px;color:#f5e3c8" dir="ltr">{e(p['fr'])}</div>
  <div style="width:120px;height:6px;background:{GOLD};border-radius:3px;margin:34px 0"></div>
  <div style="font-weight:600;font-size:{40 if len(d.get('ar', '')) < 170 else 36}px;line-height:1.6">{e(d.get('ar', ''))}</div>
  <div class="lat" style="font-weight:600;font-size:{34 if len(d.get('fr', '')) < 190 else 31}px;line-height:1.4;color:#e6d7c3;margin-top:24px;text-align:left" dir="ltr">{e(d.get('fr', ''))}</div>
</div>
<div style="position:absolute;bottom:130px;left:60px;right:60px;display:flex;flex-wrap:wrap;gap:16px;justify-content:center">{chip}</div>
<div style="position:absolute;bottom:56px;left:0;right:0;text-align:center;font-weight:800;font-size:40px;color:{GOLD}">{SITE}</div>""", "dark", 1350)


def grid_slide(title_ar, title_fr, items):
    """3: four best sellers with their prices."""
    cells = ""
    for p in items[:4]:
        u_ar, u_fr = unit(p)
        cells += f"""<div class="cell">{pic(p, 300, 28)}
  <div style="font-weight:800;font-size:{34 if len(p['ar']) < 18 else 28}px;line-height:1.25;margin-top:10px;height:76px;display:grid;place-items:center" dir="rtl">{e(p['ar'])}</div>
  <div style="font-weight:800;font-size:34px;color:{TERRA}" dir="rtl">{e(mp.fmt(p['price']))} {u_ar} <span class="lat" style="font-size:26px;color:{BODY}" dir="ltr">· {u_fr}</span></div></div>"""
    return page(f"""{top(56)}
<div style="position:absolute;top:150px;left:60px;right:60px;text-align:center">
  <div style="font-weight:800;font-size:{60 if len(title_ar) < 24 else 46}px;white-space:nowrap" dir="rtl">{e(title_ar)}</div>
  <div class="lat" style="font-weight:700;font-size:40px;color:#3a2a20;margin-bottom:28px">{e(title_fr)}</div>
  <div style="display:grid;grid-template-columns:1fr 1fr;gap:28px">{cells}</div>
</div>""", "cream", 1350)


def cta_slide(t_ar, t_fr, link_text, extra_ar, extra_fr):
    """4: how to order."""
    return page(f"""{top(56, True, False)}
<div style="position:absolute;top:230px;left:0;right:0;display:flex;flex-direction:column;align-items:center;text-align:center;padding:0 70px">
  <div style="width:260px;height:260px;border-radius:50%;background:rgba(255,255,255,.12);display:grid;place-items:center">{mi.svg('order', 150, '#fff', 2.2)}</div>
  <div style="font-weight:800;font-size:84px;line-height:1.15;margin-top:40px" dir="rtl">{e(t_ar)}</div>
  <div class="lat" style="font-weight:700;font-size:52px;color:#f5e3c8">{e(t_fr)}</div>
  <div style="margin-top:44px;padding:20px 56px;border-radius:999px;background:#fff;color:{INK};font-weight:800;font-size:54px" dir="ltr">{e(link_text)}</div>
  <div style="margin-top:28px;font-weight:700;font-size:40px" dir="rtl">واتساب <span dir="ltr">{e(WA)}</span></div>
  <div style="margin-top:36px;font-weight:700;font-size:34px;line-height:1.5;color:#f5e3c8" dir="rtl">{e(extra_ar)}</div>
  <div class="lat" style="font-weight:600;font-size:32px;color:#f5e3c8">{e(extra_fr)}</div>
  <div style="margin-top:56px;display:flex;flex-direction:column;gap:18px;align-items:center">
    <div style="padding:14px 34px;border-radius:999px;border:3px solid rgba(255,255,255,.55);font-weight:700;font-size:32px" dir="rtl">التوصيل 35 درهمًا داخل المغرب · <span class="lat" dir="ltr">Livraison 35 MAD</span></div>
    <div style="padding:14px 34px;border-radius:999px;border:3px solid rgba(255,255,255,.55);font-weight:700;font-size:32px" dir="rtl">الدفع عند الاستلام · <span class="lat" dir="ltr">Paiement à la livraison</span></div></div>
</div>""", "terra", 1350)


def story(h_ar, h_fr, hero, link_text):
    """the story: the hook slide in 1080x1920, all text between Instagram's own top and bottom bars."""
    doc = hook_slide(h_ar, h_fr, hero, 1920, 250)
    return doc.replace("</body>", f"""<div style="position:absolute;bottom:300px;left:0;right:0;text-align:center">
  <div style="display:inline-block;padding:20px 56px;border-radius:999px;background:{INK};color:#fff;font-weight:800;font-size:50px" dir="ltr">{e(link_text)}</div>
  <div style="margin-top:20px;font-weight:700;font-size:36px;color:{BODY}" dir="rtl">واتساب <span dir="ltr">{e(WA)}</span></div></div></body>""")


def caption(opening, lines, link, where, tags):
    foot = mp.FOOTER_IG if where == "ig" else mp.footer_fb(link)
    body = opening + "\n\n" + "\n".join("✔️ " + x for x in lines)
    t = tags if where == "ig" else " ".join(tags.split()[:8])
    return f"{body}\n\n{foot}\n\n{t}"


def main():
    source, cats, products = mi.catalogue()
    print("catalogue:", source, len(products), "products")
    OUT.mkdir(exist_ok=True)
    for old in OUT.glob("*.jpg"):
        old.unlink()
    rank = lambda xs: sorted(xs, key=lambda p: -(p.get("rank") or 0))
    lead = lambda xs: [p for p in xs if mi.photo_of(p) and float(p["price"]) >= 5][:1] + [p for p in xs if not (mi.photo_of(p) and float(p["price"]) >= 5)][:0]
    hero_first = lambda xs: (lambda h: h + [p for p in xs if p not in h])(lead(xs))
    items = []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        pages = {h: b.new_page(viewport={"width": 1080, "height": h}) for h in (1350, 1920)}

        def shoot(doc, name, h=1350, q=86):
            pg = pages[h]
            pg.set_content(doc, wait_until="networkidle", timeout=60000)
            pg.evaluate("document.fonts.ready")
            pg.wait_for_timeout(150)
            pg.screenshot(path=str(OUT / name), type="jpeg", quality=q)
            return name

        n = 0
        for key in mi.SHELVES:
            tops = hero_first(rank([p for p in products if p["cat"] == key]))
            if len(tops) < 4:
                continue
            n += 1
            cat = {"ar": cats[key].get("ar", mi.ICONS[key][0]), "fr": cats[key].get("fr", mi.ICONS[key][1])}
            h_ar, h_fr = SHELF_HOOK[key]
            slides = [shoot(hook_slide(h_ar, h_fr, tops[0]), f"{n:02d}-{key}-1.jpg"),
                      shoot(why_slide("لماذا ألماس؟", "Pourquoi commander chez Almas", WHY), f"{n:02d}-{key}-2.jpg"),
                      shoot(grid_slide(f"الأكثر طلبًا · {cat['ar']}", f"Les plus demandés · {cat['fr']}", tops[1:5]), f"{n:02d}-{key}-3.jpg"),
                      shoot(cta_slide("اطلب الآن", "Commandez maintenant", SITE, "اختر منتجاتك، أرسل الطلب، ونتصل بك للتأكيد",
                                      "Choisissez, envoyez, nous vous appelons pour confirmer"), f"{n:02d}-{key}-4.jpg")]
            st = shoot(story(h_ar, h_fr, tops[0], SITE), f"{n:02d}-{key}-story.jpg", 1920)
            per = lambda p: "le kilo" if p["unit"] == "kg" else "la pièce"
            lines = [f"{p['fr']} · {p['ar']} : {mp.fmt(p['price'])} MAD {per(p)}" for p in tops[:5]]
            link = "https://almas5.com/fr/?utm_source={src}&utm_medium=social&utm_campaign=carousels"
            opening = f"{h_fr} 🌿\n{h_ar}\n\nLes plus demandés du rayon {cat['fr']}, aux prix du magasin :"
            tags = " ".join(dict.fromkeys(mp.COMMON + mp.SHELF_TAGS[key]))
            items.append({"key": key, "kind": "shelf", "slides": slides, "story": st, "link": link.format(src="facebook"),
                          "caption_ig": caption(opening, lines, "", "ig", tags),
                          "caption_fb": caption(opening, lines, link.format(src="facebook"), "fb", tags)})
        kitchen = rank([p for p in products if p["cat"] in ("spices", "blends", "herbs")])
        blends = rank([p for p in products if p["cat"] == "blends"])
        hero_by = {"restaurants": hero_first(kitchen),
                   "hotels": hero_first(rank([p for p in products if p["cat"] == "herbs"]))[:1] + blends,
                   "events": hero_first(blends[:1] + rank([p for p in products if p["cat"] == "pastry"]) + blends[1:])}
        for key, _icon, h_ar, h_fr, opening in PRO:
            n += 1
            tops = hero_by[key]
            slides = [shoot(hook_slide(h_ar, h_fr, tops[0]), f"{n:02d}-{key}-1.jpg"),
                      shoot(why_slide(mi.build.T["ar"]["pro_title"], mi.build.T["fr"]["pro_title"], PRO_POINTS), f"{n:02d}-{key}-2.jpg"),
                      shoot(grid_slide(mi.build.T["ar"]["pro_top"], mi.build.T["fr"]["pro_top"], tops[1:5]), f"{n:02d}-{key}-3.jpg"),
                      shoot(cta_slide("اطلب عرض سعر", "Demandez un prix", f"{SITE}/pro", "للكميات الكبيرة، والتوصيل يُتفق عليه معك على واتساب",
                                      "Grandes quantités · livraison convenue avec vous sur WhatsApp"), f"{n:02d}-{key}-4.jpg")]
            st = shoot(story(h_ar, h_fr, tops[0], f"{SITE}/pro"), f"{n:02d}-{key}-story.jpg", 1920)
            link = f"https://almas5.com/fr/pro/?utm_source=facebook&utm_medium=social&utm_campaign=pro"
            op = f"{h_fr} 🍽️\n{h_ar}\n\n{opening}"
            lines = mi.build.T["fr"]["pro_points"] + ["Demandez un prix : almas5.com/pro ou WhatsApp " + WA]
            tags = " ".join(dict.fromkeys(["#almas5", "#restaurant", "#hotel", "#traiteur", "#mariagemarocain", "#cuisinepro",
                                           "#epicesaukilo", "#epicesmarocaines", "#tanger", "#tetouan", "#maroc", "#ksarsghir"]))
            items.append({"key": key, "kind": "pro", "slides": slides, "story": st, "link": link,
                          "caption_ig": caption(op, lines, "", "ig", tags).replace("(lien en bio)", "(lien en bio, page Pros)"),
                          "caption_fb": caption(op, lines, link, "fb", tags)})
        # one carousel per product: its picture and price, what it is (the website's own description), then the shelf's
        # best sellers and the order slide, shared with the shelf carousel (two pictures fewer to send per product)
        shared = {it["key"]: it["slides"][2:] for it in items if it["kind"] == "shelf"}
        prods = []
        for p in rank(products):
            if p["cat"] not in shared:
                continue
            cat = {"ar": cats[p["cat"]].get("ar", mi.ICONS[p["cat"]][0]), "fr": cats[p["cat"]].get("fr", mi.ICONS[p["cat"]][1])}
            d = DESC.get(p["id"]) or {}
            slides = [shoot(hook_slide(cat["ar"], cat["fr"], p), f"p-{p['id']}-1.jpg", q=82),
                      shoot(desc_slide(p, cat, d), f"p-{p['id']}-2.jpg", q=82)] + shared[p["cat"]]
            st = shoot(story(cat["ar"], cat["fr"], p, SITE), f"p-{p['id']}-story.jpg", 1920, q=80)
            per = "le kilo" if p["unit"] == "kg" else "la pièce"
            link = f"https://almas5.com/fr/p/{p['id']}/?utm_source=facebook&utm_medium=social&utm_campaign=products"
            head = f"{p['fr']} · {p['ar']}\n💰 {mp.fmt(p['price'])} MAD {per}\n\n{d.get('fr', '')}\n\n{d.get('ar', '')}".strip()
            tags = " ".join(dict.fromkeys(mp.COMMON + mp.SHELF_TAGS[p["cat"]] + [mp.tag(p["fr"])]))
            prods.append({"key": p["id"], "cat": p["cat"], "kind": "product", "name": p["fr"], "slides": slides, "story": st, "link": link,
                          "caption_ig": f"{head}\n\n{mp.FOOTER_IG}\n\n{tags}",
                          "caption_fb": f"{head}\n\n{mp.footer_fb(link)}\n\n" + " ".join(tags.split()[:8])})
        b.close()
    # posting order: products in turn from each shelf (best sellers first), a shelf carousel every 7 posts and a
    # carousel for professionals every 12, so each day's 7 posts cover several shelves
    by_cat = {}
    for it in prods:
        by_cat.setdefault(it["cat"], []).append(it)
    rr = []
    while any(by_cat.values()):
        for k in mi.SHELVES:
            if by_cat.get(k):
                rr.append(by_cat[k].pop(0))
    special = [it for it in items if it["kind"] == "shelf"]
    pro = [it for it in items if it["kind"] == "pro"]
    order = []
    for i, it in enumerate(rr):
        if i % 7 == 0 and special:
            order.append(special.pop(0))
        if i % 12 == 6 and pro:
            order.append(pro.pop(0))
        order.append(it)
    order += special + pro
    queue = [{"id": ("c-" if it["kind"] != "product" else "p-") + it["key"], "kind": it["kind"], "name": it.get("name", it["key"]),
              "slides": it["slides"], "story": it["story"], "fb": it["caption_fb"], "ig": it["caption_ig"]} for it in order]
    (OUT / "queue.json").write_text(json.dumps(queue, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(queue), "posts in the queue,", len(prods), "of them products")
    # products contact sheet: picture, description slide and story for each, 4 products a row
    cell = 3 * 108 + 76 + 16
    ps = Image.new("RGB", (4 * cell, 135 * ((len(prods) + 3) // 4)), "#ddd")
    for i, it in enumerate(prods):
        x, y = (i % 4) * cell, (i // 4) * 135
        for j, s in enumerate(it["slides"][:2]):
            ps.paste(Image.open(OUT / s).resize((108, 135)), (x + j * 108, y))
        ps.paste(Image.open(OUT / it["story"]).resize((76, 135)), (x + 216, y))
    ps.save(OUT / "sheet_products.jpg", quality=80)
    (OUT / "carousels.json").write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    # one contact sheet: a row per carousel, 4 slides then the story
    rows = []
    for it in items:
        r = Image.new("RGB", (4 * 216 + 152, 270), "white")
        for i, s in enumerate(it["slides"]):
            r.paste(Image.open(OUT / s).resize((216, 270)), (i * 216, 0))
        r.paste(Image.open(OUT / it["story"]).resize((152, 270)), (4 * 216, 0))
        rows.append(r)
    sheet = Image.new("RGB", (rows[0].width, 270 * len(rows) + 8 * len(rows)), "#ddd")
    for i, r in enumerate(rows):
        sheet.paste(r, (0, i * 278))
    sheet.save(OUT / "sheet.jpg", quality=85)
    print(len(items), "carousels in", OUT)


if __name__ == "__main__":
    main()
