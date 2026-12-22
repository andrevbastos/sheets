"""Cria uma ficha nova (em branco) a partir do template, ou exporta fichas para PDF.

Uso: uv run main.py "Nome do Personagem" [caminho/saida.json] [--sistema dnd5e|ordem|tormenta20]
     uv run main.py --exportar ficha.json [pasta/ ...] [--pasta-saida pdfs/]
"""
import argparse
import glob
import os

from src.sheet_io import SYSTEMS, create_new_sheet, load_sheet


def fichas_para_exportar(caminhos):
    """Arquivos .json dos caminhos dados; uma pasta vira todos os .json dentro dela."""
    arquivos = []
    for caminho in caminhos:
        if os.path.isdir(caminho):
            arquivos += sorted(glob.glob(os.path.join(caminho, "*.json")))
        else:
            arquivos.append(caminho)
    return arquivos


def exportar(caminhos, pasta_saida=None) -> int:
    """Gera um PDF por ficha (ao lado do .json, ou em pasta_saida). Devolve quantas falharam."""
    from src import ficha_pdf  # tardio: criar ficha não precisa do pypdf

    falhas = 0
    for arquivo in fichas_para_exportar(caminhos):
        sheet = load_sheet(arquivo)
        pasta = pasta_saida or os.path.dirname(os.path.abspath(arquivo))
        saida = os.path.join(pasta, os.path.splitext(os.path.basename(arquivo))[0] + ".pdf")
        try:
            ficha_pdf.exportar(sheet, saida)
            print(f"{sheet['nome']}: {saida}")
        except (ValueError, FileNotFoundError, PermissionError) as erro:
            print(f"{arquivo}: {erro}")
            falhas += 1
    return falhas


def main():
    parser = argparse.ArgumentParser(description="Cria uma ficha nova a partir do template, ou exporta fichas para PDF.")
    parser.add_argument("nome", nargs="?", help="nome do personagem")
    parser.add_argument("saida", nargs="?", help="arquivo de saída (padrão: sheets/<nome>.json)")
    parser.add_argument("--sistema", choices=list(SYSTEMS), default="dnd5e",
                        help="dnd5e (padrão) ou ordem (Ordem Paranormal)")
    parser.add_argument("--exportar", nargs="+", metavar="FICHA",
                        help="exporta fichas (.json ou pastas) de Tormenta 20 para a ficha oficial em PDF")
    parser.add_argument("--pasta-saida", help="onde gravar os PDFs (padrão: ao lado de cada .json)")
    args = parser.parse_args()

    if args.exportar:
        raise SystemExit(1 if exportar(args.exportar, args.pasta_saida) else 0)
    if not args.nome:
        parser.error("informe o nome do personagem (ou use --exportar).")

    output = args.saida or os.path.join("sheets", f"{args.nome}.json")
    if os.path.exists(output):
        parser.error(f"{output} já existe; escolha outro nome para não sobrescrever.")
    create_new_sheet(args.nome, args.sistema, output)
    print(f"Ficha criada em {output}")


if __name__ == "__main__":
    main()
