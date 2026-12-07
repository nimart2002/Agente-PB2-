"""CLI del agente multiagente (PB2): modo demo y modo interactivo con HITL."""

import argparse
import uuid

from src.agent import aprobar_plan, procesar_turno, run_demo


def cmd_interactivo() -> None:
    """Bucle manual: pedido -> ver plan propuesto -> aprobar/rechazar a mano."""
    thread_id = str(uuid.uuid4())
    print(f"Sesión del agente (thread_id={thread_id}). Escribe 'salir' para terminar.\n")

    while True:
        pedido = input("Tú> ").strip()
        if pedido.lower() in {"salir", "exit", "quit"}:
            break
        if not pedido:
            continue

        estado = procesar_turno(pedido, thread_id)

        print("\n--- LOG ---")
        for linea in estado["log"]:
            print(" •", linea)
        print("\n--- RESPUESTA PROPUESTA ---")
        print(estado["respuesta"])
        print("\n--- PLAN ---")
        for punto in estado["plan"]:
            print(" -", punto)

        decision = input("\n¿Aprobar esta respuesta? (s/n): ").strip().lower()
        aprobado = decision in {"s", "si", "sí", "y", "yes"}
        final = aprobar_plan(thread_id, aprobado)

        print("\n--- RESULTADO ---")
        print(final["resultado"])
        print()


def main() -> None:
    parser = argparse.ArgumentParser(description="Agente multiagente (LangGraph) — CLI")
    parser.add_argument("--demo", type=str, help="Modo demo: un pedido, auto-aprobado")
    args = parser.parse_args()

    if args.demo:
        run_demo(args.demo)
    else:
        cmd_interactivo()


if __name__ == "__main__":
    main()