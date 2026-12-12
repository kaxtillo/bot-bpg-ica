#!/usr/bin/env python3
"""
migrar_version_forma.py — Prepara la base para convivir con varias versiones de la forma.

Hoy `criterios` no tiene versión y `auditorias` no registra con qué versión del formato se
hizo la visita. Si se reemplazara el catálogo por el de una versión nueva (V7), las 49
auditorías V6 existentes quedarían reinterpretadas contra criterios distintos: porcentajes,
conceptos e informes cambiarían sin que nadie lo pidiera.

Esta migración añade:
  - criterios.version          ('V6' para los 62 actuales)
  - auditorias.forma_version   ('V6' para las auditorías existentes)

Es idempotente: se puede correr varias veces.

Uso:  migrar_version_forma.py [--aplicar]
"""
import argparse, os, sqlite3, sys

DB = os.path.expanduser("~/auditorias_bpg/auditorias_bpg.db")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--aplicar", action="store_true")
    a = ap.parse_args()
    con = sqlite3.connect(DB)
    cols_crit = [c[1] for c in con.execute("PRAGMA table_info(criterios)")]
    cols_aud = [c[1] for c in con.execute("PRAGMA table_info(auditorias)")]

    plan = []
    if "version" not in cols_crit:
        plan.append("ALTER TABLE criterios ADD COLUMN version TEXT NOT NULL DEFAULT 'V6'")
    if "forma_version" not in cols_aud:
        plan.append("ALTER TABLE auditorias ADD COLUMN forma_version TEXT NOT NULL DEFAULT 'V6'")

    print("Cambios necesarios:", len(plan))
    for p in plan:
        print("  ·", p)
    if not plan:
        print("  (la base ya está migrada)")
    elif not a.aplicar:
        print("\n(simulación: usa --aplicar)")
        return 0
    else:
        for p in plan:
            con.execute(p)
        con.commit()
        print("\n  ✓ migración aplicada")

    # verificación
    con.row_factory = sqlite3.Row
    print("\nEstado:")
    for v, n in con.execute("SELECT version, COUNT(*) FROM criterios GROUP BY version"):
        print(f"  criterios {v}: {n}")
    for v, n in con.execute("SELECT forma_version, COUNT(*) FROM auditorias GROUP BY forma_version"):
        print(f"  auditorías {v}: {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
