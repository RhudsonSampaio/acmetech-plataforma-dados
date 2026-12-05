import argparse
import shutil
from pathlib import Path

from otimizacao.experimentos import executar
from otimizacao.figuras import gerar_figuras
from otimizacao.integracao import configuracao, congelar, ler_snapshot, serializar
from otimizacao.preditor import Preditor


def main():
    parser = argparse.ArgumentParser(
        description="Reprodução da otimização comercial AcmeTech"
    )
    parser.add_argument("comando", choices=["congelar", "experimentos", "figuras"])
    parser.add_argument("--entradas", default="docs/resultados/os-v1")
    parser.add_argument("--saida", default="artefatos/otimizacao/resultados")
    parser.add_argument("--repeticoes", type=int)
    args = parser.parse_args()
    if args.comando == "figuras":
        gerar_figuras(args.saida)
        return
    preditor = Preditor()
    if args.comando == "congelar":
        snapshot = congelar(args.saida, preditor, configuracao())
        print("Entradas congeladas:", snapshot["manifesto"]["dataset_id"])
        return
    if args.repeticoes is not None and args.repeticoes < 1:
        parser.error("O número de repetições deve ser positivo.")
    snapshot = ler_snapshot(args.entradas)
    saida = Path(args.saida)
    saida.mkdir(parents=True, exist_ok=True)
    for arquivo in ["entradas.json", "entradas.sha256"]:
        origem = Path(args.entradas) / arquivo
        destino = saida / arquivo
        if origem.resolve() != destino.resolve():
            shutil.copyfile(origem, destino)
    protocolo = executar(
        snapshot, preditor, snapshot["configuracao"], saida, args.repeticoes
    )
    gerar_figuras(saida)
    print(serializar(protocolo).decode())


if __name__ == "__main__":
    main()
