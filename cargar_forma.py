#!/usr/bin/env python3
"""
cargar_forma.py — Carga una versión nueva de la lista de chequeo (p. ej. 3-852 V7).

No borra ni modifica los criterios de versiones anteriores: conviven. Las auditorías ya
registradas conservan su `forma_version`, así que siguen interpretándose con el catálogo
con el que fueron hechas.

Entrada: CSV o JSON con las columnas
    id, seccion, nombre, tipo, articulo, pregunta
donde `tipo` es F (fundamental), My (mayor) o Mn (menor).

Uso:
    cargar_forma.py --archivo v7.csv --version V7            # simulación + diferencias
    cargar_forma.py --archivo v7.csv --version V7 --aplicar  # carga
"""
import argparse, csv, json, os, sqlite3, sys

DB = os.path.expanduser("~/auditorias_bpg/auditorias_bpg.db")
CAMPOS = ("id", "seccion", "nombre", "tipo", "articulo", "pregunta")


def leer(archivo):
    filas = []
    if archivo.lower().endswith(".json"):
        datos = json.load(open(archivo, encoding="utf-8"))
        if isinstance(datos, dict):
            datos = datos.get("criterios", [])
        filas = [{k: str(d.get(k, "") or "").strip() for k in CAMPOS} for d in datos]
    else:
        with open(archivo, newline="", encoding="utf-8-sig") as f:
            for d in csv.DictReader(f):
                filas.append({k: str(d.get(k, "") or "").strip() for k in CAMPOS})
    return [f for f in filas if f["id"]]


def validar(filas):
    errores, avisos = [], []
    vistos = set()
    for i, f in enumerate(filas, 2):
        if not f["id"]:
            continue
        if f["id"] in vistos:
            errores.append(f"línea {i}: id duplicado '{f['id']}'")
        vistos.add(f["id"])
        if f["tipo"] not in ("F", "My", "Mn"):
            errores.append(f"línea {i}: tipo inválido '{f['tipo']}' (debe ser F, My o Mn)")
        if not f["nombre"]:
            avisos.append(f"línea {i} ({f['id']}): sin nombre corto")
        if not f["pregunta"]:
            errores.append(f"línea {i} ({f['id']}): sin texto de pregunta")
        if not f["seccion"].isdigit():
            errores.append(f"línea {i} ({f['id']}): seccion debe ser numérica")
    return errores, avisos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--archivo", required=True)
    ap.add_argument("--version", required=True, help="identificador de la versión, p. ej. V7")
    ap.add_argument("--aplicar", action="store_true")
    a = ap.parse_args()

    filas = leer(a.archivo)
    if not filas:
        print("No se leyó ningún criterio del archivo (revisa las columnas:", ", ".join(CAMPOS), ")")
        return 1
    errores, avisos = validar(filas)
    print(f"Criterios leídos: {len(filas)} · versión destino: {a.version}")
    if avisos:
        print("\nAvisos:")
        for x in avisos[:10]:
            print("  ·", x)
    if errores:
        print("\nERRORES (no se puede cargar):")
        for x in errores[:20]:
            print("  ·", x)
        return 1

    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    versiones = [r[0] for r in con.execute("SELECT DISTINCT version FROM criterios")]
    print("Versiones en la base:", ", ".join(versiones) or "ninguna")

    # comparación con la versión anterior más reciente
    ref = versiones[-1] if versiones else None
    if ref:
        viejo = {r["id"]: r for r in con.execute("SELECT * FROM criterios WHERE version=?", (ref,))}
        nuevo = {f["id"]: f for f in filas}
        nuevos = sorted(set(nuevo) - set(viejo), key=lambda x: [float(p) for p in x.split(".")])
        quitados = sorted(set(viejo) - set(nuevo), key=lambda x: [float(p) for p in x.split(".")])
        cambios_tipo = [(i, viejo[i]["tipo"], nuevo[i]["tipo"]) for i in nuevo
                        if i in viejo and viejo[i]["tipo"] != nuevo[i]["tipo"]]
        cambios_nombre = [i for i in nuevo if i in viejo and viejo[i]["nombre"] != nuevo[i]["nombre"]]
        print(f"\nDiferencias frente a {ref} ({len(viejo)} criterios → {len(nuevo)}):")
        print(f"  nuevos: {len(nuevos)} {nuevos[:12]}")
        print(f"  desaparecen: {len(quitados)} {quitados[:12]}")
        print(f"  cambian de tipo: {len(cambios_tipo)}")
        for i, t1, t2 in cambios_tipo[:12]:
            print(f"     {i}: {t1} → {t2}   ({viejo[i]['nombre']})")
        print(f"  cambian de nombre: {len(cambios_nombre)} {cambios_nombre[:8]}")
        tipos = {}
        for f in filas:
            tipos[f["tipo"]] = tipos.get(f["tipo"], 0) + 1
        print(f"  distribución nueva: F {tipos.get('F',0)} · My {tipos.get('My',0)} · Mn {tipos.get('Mn',0)}")
        if quitados:
            print("\n  ⚠️ Los criterios que desaparecen NO se borran de la base: las auditorías")
            print("     anteriores los necesitan. Solo dejan de usarse en la versión nueva.")

    if not a.aplicar:
        print("\n(simulación: usa --aplicar para cargar la versión", a.version + ")")
        return 0

    for f in filas:
        con.execute("""INSERT INTO criterios (id, seccion, nombre, tipo, articulo, pregunta, version)
                       VALUES (?,?,?,?,?,?,?)
                       ON CONFLICT(id) DO UPDATE SET seccion=excluded.seccion, nombre=excluded.nombre,
                         tipo=excluded.tipo, articulo=excluded.articulo, pregunta=excluded.pregunta,
                         version=excluded.version""",
                    (f["id"], int(f["seccion"]), f["nombre"], f["tipo"], f["articulo"], f["pregunta"], a.version))
    con.commit()
    print(f"\n  ✓ {len(filas)} criterios cargados como {a.version}")
    print("  Las auditorías existentes conservan su versión original.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
