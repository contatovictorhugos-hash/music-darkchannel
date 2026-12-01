"""
Módulo 2: Converte um arquivo .lrc em um JSON de blocos de tipografia cinética
pronto para o renderizador Remotion.

Uso:
  python 2_prepare_lyrics.py --lrc amor_santa_fe_klan.lrc --start 35 --end 85 --out renderer/src/lyrics.json
"""

import argparse
import json
import re
from pathlib import Path

LRC_LINE_RE = re.compile(r"^\[(\d{2}):(\d{2}(?:\.\d{2,3})?)\]\s*(.*)$")


def parse_lrc(lrc_path: Path) -> list[dict]:
    """Lê um arquivo .lrc e retorna lista de {start_sec, text}."""
    entries = []
    for raw_line in lrc_path.read_text(encoding="utf-8").splitlines():
        match = LRC_LINE_RE.match(raw_line.strip())
        if not match:
            continue
        minutes = int(match.group(1))
        seconds = float(match.group(2))
        text = match.group(3).strip()
        entries.append({"start": round(minutes * 60 + seconds, 3), "text": text})

    for i, entry in enumerate(entries):
        if i + 1 < len(entries):
            entry["end"] = entries[i + 1]["start"]
        else:
            entry["end"] = round(entry["start"] + 4.0, 3)

    return [e for e in entries if e["text"]]


def slice_entries(entries: list[dict], start_sec: float, end_sec: float | None) -> list[dict]:
    """Recorta o trecho desejado e normaliza os tempos para começar em 0s."""
    sliced = []
    for e in entries:
        if e["end"] <= start_sec:
            continue
        if end_sec is not None and e["start"] >= end_sec:
            continue
        new_start = max(0.0, round(e["start"] - start_sec, 3))
        new_end = round((min(e["end"], end_sec) if end_sec else e["end"]) - start_sec, 3)
        if new_end > new_start:
            sliced.append({"start": new_start, "end": new_end, "text": e["text"]})
    return sliced


def build_kinetic_blocks(
    entries: list[dict],
    highlight_words: set[str],
    purple_indices: set[int],
) -> dict:
    """
    Transforma cada verso em um bloco empilhado com timestamps por palavra
    interpolados proporcionalmente ao tamanho de cada palavra.
    """
    blocks = []
    total_duration = 0.0

    for idx, entry in enumerate(entries):
        words = entry["text"].split()
        if not words:
            continue
        duration = entry["end"] - entry["start"]
        total_chars = sum(max(len(w), 1) for w in words)

        cursor = entry["start"]
        timed_words = []
        for w in words:
            weight = max(len(w), 1) / total_chars
            w_dur = duration * weight
            clean = re.sub(r"[^\wáéíóúâêôãõçñ]", "", w.lower())
            timed_words.append(
                {
                    "text": w,
                    "start": round(cursor, 3),
                    "end": round(cursor + w_dur, 3),
                    "highlight": clean in highlight_words,
                }
            )
            cursor += w_dur

        bg = "purple" if idx in purple_indices else "black"
        blocks.append(
            {
                "id": idx,
                "start": entry["start"],
                "end": entry["end"],
                "background": bg,
                "words": timed_words,
            }
        )
        total_duration = max(total_duration, entry["end"])

    return {
        "fps": 30,
        "durationInSeconds": round(total_duration + 1.0, 2),
        "blocks": blocks,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Converte .lrc em JSON de tipografia cinética")
    parser.add_argument("--lrc", required=True, help="Caminho para o arquivo .lrc")
    parser.add_argument("--start", type=float, default=0.0, help="Início do corte em segundos")
    parser.add_argument("--end", type=float, default=None, help="Fim do corte em segundos")
    parser.add_argument(
        "--highlight",
        type=str,
        default="amor,amar,perfeita,perfecta",
        help="Palavras separadas por vírgula para destacar em roxo",
    )
    parser.add_argument(
        "--purple-blocks",
        type=str,
        default="3",
        help="Índices dos blocos com fundo roxo (ex: '0,3,8')",
    )
    parser.add_argument("--out", default="renderer/src/lyrics.json", help="JSON de saída")
    args = parser.parse_args()

    entries = parse_lrc(Path(args.lrc))
    sliced = slice_entries(entries, args.start, args.end)
    highlights = {w.strip().lower() for w in args.highlight.split(",") if w.strip()}
    purple_idx = {int(i.strip()) for i in args.purple_blocks.split(",") if i.strip().isdigit()}

    data = build_kinetic_blocks(sliced, highlights, purple_idx)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"✅ Gerado {out_path} com {len(data['blocks'])} blocos ({data['durationInSeconds']}s).")


if __name__ == "__main__":
    main()
