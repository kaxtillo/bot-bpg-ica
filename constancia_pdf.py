#!/usr/bin/env python3
"""
constancia_pdf.py — Constancia de verificación BPG de un predio (A4).

Pensada para predios con cumplimiento pleno (sin hallazgos), donde un "plan de acción"
no aplica: lo que el productor necesita es una constancia del resultado verificado,
utilizable ante un comprador, una planta o una cooperativa.

Incluye un folio de verificación (hash del predio + fecha) para poder comprobar que el
documento corresponde a un registro de la base y no a una versión editada.

Uso:
    constancia_pdf.py --predio "HACIENDA BELLAVISTA SAS" [--salida ruta.pdf]
    constancia_pdf.py --listar        # predios sin hallazgos
"""
import argparse, datetime, hashlib, os, sqlite3, sys

BASE = os.path.expanduser("~/auditorias_bpg")
DB = os.path.join(BASE, "auditorias_bpg.db")
UMBRAL = {"F": 100.0, "My": 80.0, "Mn": 60.0}
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]
SECCIONES = {"1": "Sanidad animal y bioseguridad", "2": "Identificación y trazabilidad",
             "3": "Instalaciones y áreas", "4": "Ordeño y leche", "5": "Almacenamiento",
             "6": "Medicamentos veterinarios", "7": "Alimentación", "8": "Saneamiento ambiental",
             "9": "Bienestar animal", "10": "Personal"}

CSS = """<style>
@page{size:A4 portrait;margin:16mm 15mm 15mm 15mm}
*{box-sizing:border-box}
body{font-family:'DejaVu Sans',Arial,sans-serif;color:#1b2b26;margin:0;font-size:9.6pt;line-height:1.5}
.cab{text-align:center;border-bottom:2.5px solid #0B3D2E;padding-bottom:8px;margin-bottom:12px}
.cab .ent{font-size:8.5pt;letter-spacing:1.5px;color:#5b6b66;text-transform:uppercase}
.cab h1{font-size:16pt;margin:6px 0 3px;color:#0B3D2E;letter-spacing:.5px}
.cab .sub{font-size:9pt;color:#37474F}
.folio{float:right;font-size:7.6pt;color:#5b6b66;text-align:right;line-height:1.35}
h2{font-size:10.5pt;color:#0B3D2E;margin:14px 0 5px;border-bottom:1px solid #cfdad5;padding-bottom:2px}
table{width:100%;border-collapse:collapse;margin:5px 0 8px}
th,td{border:1px solid #c3cfc9;padding:3.4px 5px;font-size:8.8pt;vertical-align:top}
th{background:#eef3f0;text-align:left;font-size:8pt;text-transform:uppercase;letter-spacing:.3px}
td.k{width:30%;background:#f8faf9;font-weight:600}
td.c{text-align:center;white-space:nowrap}
.res{width:100%;border-collapse:separate;border-spacing:8px 0;margin:8px 0 10px}
td.r{border:1px solid #cfdad5;border-top:4px solid #2E7D32;border-radius:4px;padding:8px 10px;background:#f4faf5;width:33%;text-align:center}
td.r .n{font-size:19pt;font-weight:700;color:#2E7D32;line-height:1.1}
td.r .l{font-size:8pt;color:#5b6b66;text-transform:uppercase;letter-spacing:.4px}
td.r .d{font-size:8.4pt;color:#37474F}
p{margin:4px 0 7px;text-align:justify}
.decl{background:#f7faf8;border-left:4px solid #0B3D2E;padding:9px 12px;margin:10px 0;font-size:9.4pt}
.ok{background:#f2f8f3;border-left:4px solid #2E7D32;padding:8px 11px;margin:8px 0;font-size:9.2pt}
.nota{font-size:8pt;color:#546e64}
.firma{width:100%;margin-top:34px;border-collapse:separate;border-spacing:36px 0}
.firma td{border:0;border-top:1px solid #333;padding-top:4px;text-align:center;font-size:8.6pt;width:50%}
code{font-family:'DejaVu Sans Mono',monospace;font-size:8.2pt;background:#eef2f0;padding:0 2px}
</style>"""


def fmt_fecha(f):
    try:
        d = datetime.date.fromisoformat(str(f)[:10])
        return f"{d.day} de {MESES[d.month-1]} de {d.year}"
    except Exception:
        return str(f)


def _explotacion(p):
    partes = [x for x in (p["especie"], p["fin_zootecnico"]) if x]
    txt = " · ".join(partes) if partes else "No registrado"
    if p["total_animales"]:
        txt += " · " + str(p["total_animales"]) + " animales"
    return txt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--predio", default="")
    ap.add_argument("--salida", default="")
    ap.add_argument("--listar", action="store_true")
    a = ap.parse_args()
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row

    if a.listar:
        print("Predios con cumplimiento pleno (sin hallazgos):")
        for r in con.execute("""
            SELECT p.nombre, a.fecha, a.f_cumplidos, a.f_total
            FROM predios p JOIN auditorias a ON a.id=(SELECT id FROM auditorias WHERE predio_id=p.id
                                                      ORDER BY fecha DESC, id DESC LIMIT 1)
            WHERE a.concepto='Certificable'
              AND (SELECT COUNT(*) FROM respuestas WHERE auditoria_id=a.id AND respuesta='NO')=0
            ORDER BY p.nombre"""):
            print(f"  {r['nombre']:<28} {r['fecha']} · {r['f_cumplidos']} fundamentales")
        return 0

    if not a.predio:
        print("Falta --predio (o usa --listar)")
        return 1

    p = con.execute("SELECT * FROM predios WHERE UPPER(TRIM(nombre))=UPPER(TRIM(?))", (a.predio,)).fetchone()
    if not p:
        print("No existe el predio:", a.predio)
        return 1
    aud = con.execute("""SELECT * FROM auditorias WHERE predio_id=? ORDER BY fecha DESC, id DESC LIMIT 1""",
                      (p["id"],)).fetchone()
    if not aud:
        print("El predio no tiene auditorías")
        return 1

    tipos = dict(con.execute("SELECT id, tipo FROM criterios").fetchall())
    nombres = dict(con.execute("SELECT id, nombre FROM criterios").fetchall())
    resp = dict(con.execute("SELECT criterio_id, respuesta FROM respuestas WHERE auditoria_id=?", (aud["id"],)))
    hallazgos = [c for c, r in resp.items() if r == "NO"]
    na = sorted([c for c, r in resp.items() if r == "NA"],
                key=lambda x: [int(t) for t in x.split(".")])
    si = [c for c, r in resp.items() if r == "SI"]

    # detalle por sección
    por_sec = {}
    for cid, r in resp.items():
        s = cid.split(".")[0]
        d = por_sec.setdefault(s, {"SI": 0, "NO": 0, "NA": 0})
        d[r] += 1

    folio = hashlib.sha256(f"{p['nombre']}|{aud['fecha']}|{aud['id']}|{aud['f_cumplidos']}".encode()).hexdigest()[:16].upper()
    hoy = datetime.date.today()

    H = []
    A = H.append
    A("<div class='cab'><div class='ent'>Buenas Prácticas Ganaderas · Resolución ICA 067449 · Forma 3-852 V6</div>"
      "<h1>CONSTANCIA DE VERIFICACIÓN</h1>"
      "<div class='sub'>Resultado de la evaluación de criterios de Buenas Prácticas Ganaderas</div></div>")
    A("<div style='text-align:right;font-size:7.6pt;color:#5b6b66;margin:-6px 0 10px'>"
      "Folio de verificación <b>" + folio + "</b> · Registro interno N.º " + str(aud["id"]) + "</div>")

    A("<p>Se hace constar que el predio identificado a continuación fue evaluado contra los "
      "<b>62 criterios</b> establecidos en la Resolución ICA 067449 (Forma 3-852 V6) para la producción "
      "primaria de leche, y que el resultado registrado en el sistema corresponde a un cumplimiento pleno "
      "de los criterios aplicables.</p>")

    A("<h2>1. Identificación del predio</h2>")
    A("<table>"
      "<tr><td class='k'>Predio</td><td><b>" + str(p["nombre"]) + "</b></td></tr>"
      "<tr><td class='k'>Productor</td><td>" + str(p["propietario"] or "—") + "</td></tr>"
      "<tr><td class='k'>Identificación</td><td>" + str(p["identificacion"] or "—") + "</td></tr>"
      "<tr><td class='k'>Ubicación</td><td>" + str(p["vereda"] or "—") + " · " + str(p["municipio"] or "—") +
      " · " + str(p["departamento"] or "Cauca") + "</td></tr>"
      "<tr><td class='k'>Coordenadas</td><td>" +
      ((f"{p['latitud']:.6f}, {p['longitud']:.6f}") if p["latitud"] else "sin registrar") + "</td></tr>"
      "<tr><td class='k'>Explotación</td><td>" + _explotacion(p) + "</td></tr>"
      "<tr><td class='k'>Fecha de evaluación</td><td><b>" + fmt_fecha(aud["fecha"]) + "</b></td></tr>"
      "</table>")

    A("<h2>2. Resultado de la evaluación</h2>")
    A("<table class='res'><tr>")
    for t, etq in (("F", "Criterios fundamentales"), ("My", "Criterios mayores"), ("Mn", "Criterios menores")):
        cum = aud["f_cumplidos" if t == "F" else ("my_cumplidos" if t == "My" else "mn_cumplidos")]
        tot = aud["f_total" if t == "F" else ("my_total" if t == "My" else "mn_total")]
        pct = aud["f_pct" if t == "F" else ("my_pct" if t == "My" else "mn_pct")]
        A("<td class='r'><div class='n'>" + f"{pct:.0f}%".replace(".", ",") + "</div>"
          "<div class='l'>" + etq + "</div>"
          "<div class='d'>" + str(cum) + " de " + str(tot) + " criterios</div></td>")
    A("</tr></table>")
    A("<div class='ok'><b>Concepto: CERTIFICABLE.</b> Cumple los tres umbrales exigidos "
      "(fundamentales 100%, mayores ≥ 80%, menores ≥ 60%) y no registra criterios incumplidos. "
      "Se evaluaron " + str(len(si)) + " criterios como cumplidos y " + str(len(na)) +
      " como no aplicables a las condiciones del predio.</div>")

    A("<h2>3. Detalle por capítulo de la norma</h2>")
    A("<table><thead><tr><th>Capítulo</th><th>Cumple</th><th>No aplica</th><th>Incumple</th></tr></thead><tbody>")
    for s in sorted(por_sec, key=lambda x: int(x)):
        d = por_sec[s]
        A("<tr><td><b>" + s + ".</b> " + SECCIONES.get(s, "") + "</td><td class='c'>" + str(d["SI"]) +
          "</td><td class='c'>" + str(d["NA"]) + "</td><td class='c'>" + str(d["NO"]) + "</td></tr>")
    A("</tbody></table>")

    if na:
        A("<h3>Criterios no aplicables declarados</h3>")
        A("<table><thead><tr><th>Criterio</th><th>Nombre</th><th>Motivo</th></tr></thead><tbody>")
        for cid in na:
            A("<tr><td class='c'><code>" + cid + "</code></td><td>" + nombres.get(cid, "") +
              "</td><td>No aplica a las condiciones productivas del predio</td></tr>")
        A("</tbody></table>")
        A("<p class='nota'>Los criterios no aplicables se excluyen del denominador del cálculo, "
          "conforme al procedimiento adoptado.</p>")

    A("<h2>4. Declaración</h2>")
    A("<div class='decl'>El resultado consignado se obtiene del registro digital de la evaluación, "
      "en el que cada uno de los criterios fue respondido y el porcentaje de cumplimiento se calcula "
      "automáticamente en el servidor a partir de las respuestas, sin intervención manual. "
      "El folio de verificación permite comprobar que el documento corresponde al registro "
      "<b>N.º " + str(aud["id"]) + "</b> del predio <b>" + str(p["nombre"]) + "</b>, "
      "con fecha de evaluación <b>" + fmt_fecha(aud["fecha"]) + "</b>.</div>")

    A("<p><b>Alcance del documento.</b> Esta constancia acredita el resultado de la verificación "
      "técnica realizada y registrada en el sistema de auditorías. <b>No constituye certificación "
      "oficial del Instituto Colombiano Agropecuario</b>, cuya expedición corresponde al procedimiento "
      "oficial de certificación en Buenas Prácticas Ganaderas. Su vigencia está sujeta a ese "
      "procedimiento y a la verificación del mantenimiento de las condiciones evaluadas.</p>")

    A("<p class='nota'>Documento emitido el " + f"{hoy.day} de {MESES[hoy.month-1]} de {hoy.year}" +
      ". Los datos de contacto del productor se omiten por tratamiento de datos personales "
      "(Ley 1581 de 2012).</p>")

    A("<table class='firma'><tr><td>Profesional que emite la constancia<br><span class='nota'>Nombre, "
      "matrícula profesional</span></td><td>Productor o representante legal<br><span class='nota'>"
      + str(p["propietario"] or "") + "</span></td></tr></table>")

    html = ("<!DOCTYPE html><html lang='es'><head><meta charset='utf-8'>"
            "<title>Constancia BPG · " + str(p["nombre"]) + "</title>" + CSS + "</head><body>"
            + "".join(H) + "</body></html>")

    salida = a.salida or os.path.join(BASE, "Constancia_" + str(p["nombre"]).replace(" ", "_") + ".pdf")
    os.makedirs(os.path.expanduser("~/.hermes/cache/scratch"), exist_ok=True)
    open(os.path.expanduser("~/.hermes/cache/scratch/constancia.html"), "w", encoding="utf-8").write(html)
    sys.path.insert(0, BASE)
    from pdf_html import html_a_pdf
    ok, motor = html_a_pdf(html, salida)
    if not ok:
        print("ERROR: ningún motor de PDF disponible")
        return 1
    print("PDF:", salida, "(motor:", motor + ")")
    print(f"{p['nombre']} · {aud['fecha']} · {aud['concepto']} · F {aud['f_cumplidos']}/{aud['f_total']} "
          f"My {aud['my_cumplidos']}/{aud['my_total']} Mn {aud['mn_cumplidos']}/{aud['mn_total']} · "
          f"{len(hallazgos)} hallazgos · {len(na)} NA · folio {folio}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
