"""
Módulo 2: Converte um arquivo .lrc em JSON de tipografia cinética
e opcionalmente recorta o áudio via FFmpeg mantendo tudo sincronizado.

Uso:
  python3 2_prepare_lyrics.py --lrc letra.lrc --audio musica.mp3 --start 35 --end 88
"""

import argparse
import json
import re
import subprocess
from pathlib import Path

LRC_LINE_RE = re.compile(r"^\[(\d{2}):(\d{2}(?:\.\d{2,3})?)\]\s*(.*)$")


def parse_lrc(lrc_path: Path) -> list[dict]:
    """Lê um arquivo .lrc e retorna lista de {start, end, text}."""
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
    intro_seconds: float,
    sync_offset: float = -0.18,
) -> dict:
    """
    Transforma cada verso em um bloco empilhado com timestamps por palavra
    interpolados proporcionalmente ao tamanho de cada palavra.
    sync_offset negativo antecipa levemente o visual para compensar o ataque da animação.
    """
    blocks = []
    total_duration = 0.0

    for idx, entry in enumerate(entries):
        words = entry["text"].split()
        if not words:
            continue
        shifted_start = max(0.0, round(entry["start"] + sync_offset, 3))
        shifted_end = max(shifted_start + 0.2, round(entry["end"] + sync_offset, 3))
        duration = shifted_end - shifted_start
        total_chars = sum(max(len(w), 1) for w in words)

        cursor = shifted_start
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
                "start": shifted_start,
                "end": shifted_end,
                "background": bg,
                "words": timed_words,
            }
        )
        total_duration = max(total_duration, shifted_end)

    return {
        "fps": 30,
        "introSeconds": intro_seconds,
        "durationInSeconds": round(total_duration + 1.0, 2),
        "blocks": blocks,
    }


def cut_audio_ffmpeg(
    source_audio: Path,
    dest_audio: Path,
    start_sec: float,
    end_sec: float | None,
) -> float:
    """Corta e converte o áudio de origem para MP3 em dest_audio, retornando a duração."""
    dest_audio.parent.mkdir(parents=True, exist_ok=True)
    tmp_audio = dest_audio.with_suffix(".tmp.mp3")
    cmd = ["ffmpeg", "-y", "-ss", str(start_sec), "-i", str(source_audio)]
    if end_sec is not None and end_sec > start_sec:
        cmd.extend(["-t", str(round(end_sec - start_sec, 3))])
    cmd.extend(["-vn", "-acodec", "libmp3lame", "-q:a", "2", str(tmp_audio)])

    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    tmp_audio.replace(dest_audio)

    probe = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(dest_audio),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return float(probe.stdout.strip())


def prepare_project_assets(
    lrc_path: Path,
    out_json: Path,
    start_sec: float = 0.0,
    end_sec: float | None = None,
    lead_in: float = 2.0,
    sync_offset: float = -0.18,
    highlight_words: set[str] | None = None,
    purple_indices: set[int] | None = None,
    audio_source: Path | None = None,
    audio_out: Path | None = None,
) -> dict:
    """Prepara lyrics.json e (opcionalmente) corta o áudio mantendo a abertura sincronizada."""
    effective_start = max(0.0, round(start_sec - lead_in, 3))
    entries = parse_lrc(lrc_path)
    sliced = slice_entries(entries, effective_start, end_sec)

    data = build_kinetic_blocks(
        sliced,
        highlight_words or set(),
        purple_indices or set(),
        intro_seconds=lead_in,
        sync_offset=sync_offset,
    )

    if audio_source is not None and audio_out is not None:
        audio_duration = cut_audio_ffmpeg(audio_source, audio_out, effective_start, end_sec)
        data["durationInSeconds"] = round(audio_duration, 2)

    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data


def main() -> None:
    parser = argparse.ArgumentParser(description="Converte .lrc em JSON cinético e corta o áudio via FFmpeg")
    parser.add_argument("--lrc", required=True, help="Caminho para o arquivo .lrc")
    parser.add_argument("--audio", type=str, default=None, help="Áudio/vídeo fonte opcional para cortar via FFmpeg")
    parser.add_argument("--audio-out", type=str, default="renderer/public/audio.mp3", help="Destino do MP3 cortado")
    parser.add_argument("--start", type=float, default=0.0, help="Início da letra desejada em segundos")
    parser.add_argument("--end", type=float, default=None, help="Fim do corte em segundos")
    parser.add_argument(
        "--lead-in",
        type=float,
        default=2.0,
        help="Segundos antes da letra para a abertura da estrela (padrão: 2.0)",
    )
    parser.add_argument(
        "--sync-offset",
        type=float,
        default=-0.18,
        help="Ajuste de tempo em segundos (negativo antecipa a palavra; padrão: -0.18)",
    )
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

    highlights = {w.strip().lower() for w in args.highlight.split(",") if w.strip()}
    purple_idx = {int(i.strip()) for i in args.purple_blocks.split(",") if i.strip().isdigit()}

    data = prepare_project_assets(
        lrc_path=Path(args.lrc),
        out_json=Path(args.out),
        start_sec=args.start,
        end_sec=args.end,
        lead_in=args.lead_in,
        sync_offset=args.sync_offset,
        highlight_words=highlights,
        purple_indices=purple_idx,
        audio_source=Path(args.audio) if args.audio else None,
        audio_out=Path(args.audio_out) if args.audio else None,
    )
    print(f"✅ Gerado {args.out} com {len(data['blocks'])} blocos ({data['durationInSeconds']}s).")
    if args.audio:
        print(f"✅ Áudio cortado e salvo em {args.audio_out}.")


if __name__ == "__main__":
    main()
