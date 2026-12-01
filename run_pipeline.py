"""
Orquestrador único do pipeline: busca letra (se não informada),
corta o áudio via FFmpeg, gera o JSON cinético e renderiza o MP4 final no Remotion.

Exemplos:
  # 1. Música única com busca automática de letra no LRCLIB
  python3 run_pipeline.py --audio musica.mp3 --song "Santa Fe Klan Amor" --start 35 --end 88

  # 2. Música única com arquivo .lrc local
  python3 run_pipeline.py --audio musica.mp3 --lrc letra.lrc --start 35 --end 88 --out output/videos/amor.mp4

  # 3. Modo em lote (vários vídeos de uma vez)
  python3 run_pipeline.py --batch jobs.example.json
"""

import argparse
import importlib.util
import json
import subprocess
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
RENDERER_DIR = ROOT_DIR / "renderer"
DEFAULT_LYRICS_JSON = RENDERER_DIR / "src" / "lyrics.json"
DEFAULT_AUDIO_MP3 = RENDERER_DIR / "public" / "audio.mp3"


def _load_module(name: str, file_path: Path):
    spec = importlib.util.spec_from_file_location(name, file_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Não foi possível carregar {file_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


discover_mod = _load_module("discover_mod", ROOT_DIR / "1_discover.py")
prepare_mod = _load_module("prepare_mod", ROOT_DIR / "2_prepare_lyrics.py")


def resolve_lrc(song: str | None, lrc: str | None) -> Path:
    if lrc:
        path = Path(lrc).expanduser().resolve()
        if not path.exists():
            raise FileNotFoundError(f"Arquivo .lrc não encontrado: {path}")
        return path

    if not song:
        raise ValueError("Informe --lrc ou --song para localizar a letra.")

    print(f"🔎 Buscando letra sincronizada no LRCLIB para '{song}'...")
    found = discover_mod.find_lrc_on_lrclib(song)
    if not found:
        raise RuntimeError(f"Nenhuma letra sincronizada encontrada no LRCLIB para '{song}'.")

    lrc_dir = ROOT_DIR / "output" / "lrcs"
    lrc_dir.mkdir(parents=True, exist_ok=True)
    out_lrc = lrc_dir / f"{discover_mod.slugify(song)}.lrc"
    out_lrc.write_text(found["syncedLyrics"], encoding="utf-8")
    print(f"✅ Letra salva: {found['artistName']} - {found['trackName']} -> {out_lrc}")
    return out_lrc


def run_job(job: dict) -> Path:
    audio_path = Path(job["audio"]).expanduser().resolve()
    if not audio_path.exists():
        raise FileNotFoundError(f"Áudio não encontrado: {audio_path}")

    lrc_path = resolve_lrc(job.get("song"), job.get("lrc"))
    start_sec = float(job.get("start", 0.0))
    end_sec = float(job["end"]) if job.get("end") is not None else None
    lead_in = float(job.get("lead_in", 2.0))
    sync_offset = float(job["sync_offset"]) if job.get("sync_offset") is not None else None
    align_mode = job.get("align", "whisper")
    whisper_model = job.get("whisper_model", "small")
    ratio = job.get("ratio", "9:16")
    highlights_raw = job.get("highlight", "amor,amar,perfeita,perfecta")
    purple_raw = job.get("purple_blocks", "3")

    if isinstance(highlights_raw, list):
        highlights = {str(w).strip().lower() for w in highlights_raw if str(w).strip()}
    else:
        highlights = {w.strip().lower() for w in str(highlights_raw).split(",") if w.strip()}

    if isinstance(purple_raw, list):
        purple_idx = {int(i) for i in purple_raw}
    else:
        purple_idx = {int(i.strip()) for i in str(purple_raw).split(",") if i.strip().isdigit()}

    out_name = job.get("out")
    if out_name:
        out_video = Path(out_name)
        if not out_video.is_absolute():
            out_video = (ROOT_DIR / out_video).resolve()
    else:
        slug = discover_mod.slugify(job.get("song") or lrc_path.stem)
        out_video = (ROOT_DIR / "output" / "videos" / f"{slug}.mp4").resolve()

    out_video.parent.mkdir(parents=True, exist_ok=True)

    print("🎬 Preparando áudio e blocos cinéticos...")
    data = prepare_mod.prepare_project_assets(
        lrc_path=lrc_path,
        out_json=DEFAULT_LYRICS_JSON,
        start_sec=start_sec,
        end_sec=end_sec,
        lead_in=lead_in,
        sync_offset=sync_offset,
        align_mode=align_mode,
        whisper_model=whisper_model,
        highlight_words=highlights,
        purple_indices=purple_idx,
        audio_source=audio_path,
        audio_out=DEFAULT_AUDIO_MP3,
    )

    props = json.dumps({"data": data, "aspectRatio": ratio}, ensure_ascii=False)
    print(f"🚀 Renderizando vídeo ({ratio}, {data['durationInSeconds']}s) -> {out_video}")
    render_cmd = [
        "npx",
        "remotion",
        "render",
        "KineticLyrics",
        str(out_video),
        f"--props={props}",
    ]
    system_chrome = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    if system_chrome.exists():
        render_cmd.append(f"--browser-executable={system_chrome}")

    subprocess.run(
        render_cmd,
        cwd=RENDERER_DIR,
        check=True,
    )
    print(f"✅ Vídeo concluído: {out_video}")
    return out_video


def main() -> None:
    parser = argparse.ArgumentParser(description="Pipeline completo de Lyric Video (Dark Channel)")
    parser.add_argument("--batch", type=str, help="Arquivo JSON com lista de jobs para renderizar em lote")
    parser.add_argument("--audio", type=str, help="Arquivo de áudio/vídeo fonte (.mp3, .wav, .mp4)")
    parser.add_argument("--lrc", type=str, help="Caminho para arquivo .lrc local (opcional se passar --song)")
    parser.add_argument("--song", type=str, help="Nome da música para buscar .lrc automático no LRCLIB")
    parser.add_argument("--start", type=float, default=0.0, help="Início da primeira frase desejada (s)")
    parser.add_argument("--end", type=float, default=None, help="Fim do corte (s)")
    parser.add_argument("--lead-in", type=float, default=2.0, help="Abertura antes da primeira frase (s)")
    parser.add_argument("--sync-offset", type=float, default=None, help="Ajuste de sincronia em s (padrão: -0.08 whisper / -0.18 lrc)")
    parser.add_argument("--align", choices=["whisper", "lrc"], default="whisper", help="Modo de alinhamento das palavras")
    parser.add_argument("--whisper-model", type=str, default="small", help="Modelo faster-whisper (tiny, base, small)")
    parser.add_argument("--ratio", choices=["9:16", "16:9", "1:1"], default="9:16", help="Proporção do vídeo")
    parser.add_argument("--highlight", type=str, default="amor,amar,perfeita,perfecta", help="Palavras destaque")
    parser.add_argument("--purple-blocks", type=str, default="3", help="Índices dos blocos com fundo roxo")
    parser.add_argument("--out", type=str, default=None, help="Caminho do MP4 final")
    args = parser.parse_args()

    if args.batch:
        jobs = json.loads(Path(args.batch).read_text(encoding="utf-8"))
        for idx, job in enumerate(jobs, start=1):
            print(f"\n=== Job {idx}/{len(jobs)} ===")
            run_job(job)
        return

    if not args.audio:
        parser.error("Informe --audio (ou --batch jobs.json).")

    run_job(
        {
            "audio": args.audio,
            "lrc": args.lrc,
            "song": args.song,
            "start": args.start,
            "end": args.end,
            "lead_in": args.lead_in,
            "sync_offset": args.sync_offset,
            "align": args.align,
            "whisper_model": args.whisper_model,
            "ratio": args.ratio,
            "highlight": args.highlight,
            "purple_blocks": args.purple_blocks,
            "out": args.out,
        }
    )


if __name__ == "__main__":
    main()
