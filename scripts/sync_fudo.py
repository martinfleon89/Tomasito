"""Lee los precios de Fudo (Washington) y actualiza catalogo.csv, index.html y precios.json."""
import urllib.error, csv, io, json, os, re, sys, urllib.request

API = "https://api.fu.do/v1alpha1"

# Nombre en la web -> (ID entera en Fudo, ID media en Fudo)
WEB = {
    "Muzzarella": (6, 1), "Muzzarella y aceitunas": (3, 4), "Muzzarella y jamón": (5, 8),
    "Muzzarella y morrones": (9, 2), "Especial": (11, 12), "Súper": (13, 14),
    "Cantimpalo": (15, 16), "Palmitos": (17, 175), "Hawaiana": (19, 20),
    "Pepperoni": (21, 22), "Mega Muzza": (23, 24), "Napolitana": (43, 44),
    "Veggie": (45, 46), "Capresse": (47, 48), "Quatro Quesos": (49, 112),
    "Panceta": (51, 52), "Bomba Cheddar": (53, 54), "Bomba Roque": (25, 26),
    "Roquefort": (27, 28), "Premium": (29, 30), "Lomito al verdeo": (31, 32),
    "Crudo y rúcula": (33, 34), "Carioca": (35, 36), "Fugazza": (37, 38),
    "Fugazzeta": (39, 40), "Cancha": (41, 42),
    "Porción de muzzarella": (174, None),
    "Rellena clásica": (57, None), "Rellena Extrema": (58, None), "Fugazzeta rellena": (59, None),
    "Sándwich Tomasito": (375, None), "Sándwich Primavera": (388, None), "Sándwich integral": (390, None),
    "Vegana 1": (60, 61), "Vegana 2": (62, 63), "Vegana 3": (64, 65),
    "Muzza y cantimpalo": (213, None), "Muzza y jamón": (214, None), "Cuatro quesos": (222, None),
    "Promo Juntada": (215, None), "Promo Explosiva": (216, None), "Promo Clásica": (217, None),
}


def req(url, data=None, token=None):
    h = {"Content-Type": "application/json", "Accept": "application/json"}
    if token:
        h["Authorization"] = "Bearer " + token
    r = urllib.request.Request(url, data=json.dumps(data).encode() if data else None, headers=h)
    try:
        with urllib.request.urlopen(r, timeout=60) as f:
            return json.load(f)
    except urllib.error.HTTPError as e:
        sys.exit(f"Error {e.code} en {url.split('?')[0]}: {e.read().decode()[:500]}")


def productos():
    for k in ("FUDO_API_KEY", "FUDO_API_SECRET"):
        v = os.environ.get(k, "").strip()
        print(f"{k}: {'cargado (' + str(len(v)) + ' caracteres)' if v else 'VACÍO - falta cargar el secreto'}")
        os.environ[k] = v
    tok = req("https://auth.fu.do/api", {"apiKey": os.environ["FUDO_API_KEY"],
                                         "apiSecret": os.environ["FUDO_API_SECRET"]})["token"]
    out, page = {}, 1
    while True:
        d = req(f"{API}/products?page%5Bsize%5D=500&page%5Bnumber%5D={page}&include=productCategory", token=tok)
        cats = {c["id"]: c["attributes"].get("name", "") for c in d.get("included", []) if c["type"] == "ProductCategory"}
        for p in d["data"]:
            a = p["attributes"]
            rel = ((p.get("relationships") or {}).get("productCategory") or {}).get("data") or {}
            out[int(p["id"])] = {"nombre": a.get("name"), "precio": int(round(float(a.get("price") or 0))),
                                 "activo": bool(a.get("active")), "cat": cats.get(rel.get("id"), "")}
        if len(d["data"]) < 500:
            return out
        page += 1


def main():
    P = productos()
    if len(P) < 100:
        sys.exit(f"Fudo devolvió solo {len(P)} productos; no toco nada.")
    cambios = []

    # 1) catalogo.csv (WhatsApp): ids TW-<id Fudo>
    rows = list(csv.reader(open("catalogo.csv", encoding="utf-8")))
    hdr = rows[0]; ip, ia, ii = hdr.index("price"), hdr.index("availability"), hdr.index("id")
    for r in rows[1:]:
        p = P.get(int(r[ii].split("-")[1]))
        if not p:
            continue
        precio = f"{p['precio']} ARS"
        disp = "in stock" if p["activo"] and p["precio"] > 0 else "out of stock"
        if r[ip] != precio or r[ia] != disp:
            cambios.append(f"WhatsApp {r[1]}: {r[ip]} -> {precio} ({disp})")
            r[ip], r[ia] = precio, disp
    buf = io.StringIO(); csv.writer(buf, lineterminator="\n").writerows(rows)
    open("catalogo.csv", "w", encoding="utf-8").write(buf.getvalue())

    # 2) index.html (web)
    html = open("index.html", encoding="utf-8").read()
    def fix(m):
        nombre = m.group(1); ids = WEB.get(nombre)
        ok = lambda i: i in P and P[i]["activo"] and P[i]["precio"] > 0
        if not ids or not ok(ids[0]):
            return m.group(0)  # desactivado o sin precio en Fudo: dejo lo que estaba
        viejo = re.findall(r"\d+", m.group(0)[len(nombre) + 3:])
        media = P[ids[1]]["precio"] if ids[1] and ok(ids[1]) else (int(viejo[1]) if len(viejo) > 1 else None)
        nuevo = f'["{nombre}",{P[ids[0]]["precio"]}' + (f",{media}" if media else "") + "]"
        if nuevo != m.group(0):
            cambios.append(f"Web {m.group(0)} -> {nuevo}")
        return nuevo
    ini = html.index("var C={"); fin = html.index("};", ini)
    html = html[:ini] + re.sub(r'\["([^"]+)",\d+(?:,\d+)?\]', fix, html[ini:fin]) + html[fin:]
    # Pizza del Mes (IDs Fudo 366 entera / 367 media): activa y precios desde Fudo
    m = re.search(r"var PDM=\{activa:(true|false),(.*?)precio:\d+,media:\d+\};", html)
    if m:
        e, md = P.get(366), P.get(367)
        act = bool(e and e["activo"] and e["precio"] > 0)
        pe = e["precio"] if act else 0
        pm = md["precio"] if act and md and md["activo"] and md["precio"] > 0 else 0
        nuevo = f"var PDM={{activa:{'true' if act else 'false'},{m.group(2)}precio:{pe},media:{pm}}};"
        if nuevo != m.group(0):
            cambios.append(f"Web Pizza del Mes: activa={act} {pe}/{pm}")
            html = html.replace(m.group(0), nuevo)
    open("index.html", "w", encoding="utf-8").write(html)

    # 3) precios.json (para el artefacto Empleados)
    json.dump({str(k): v for k, v in sorted(P.items())}, open("precios.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=0)
    print(f"{len(P)} productos leídos de Fudo, {len(cambios)} cambios")
    print("\n".join(cambios))


if __name__ == "__main__":
    main()
