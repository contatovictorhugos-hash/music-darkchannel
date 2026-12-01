"""
Orquestrador único do pipeline: busca letra (se não informada),
corta o áudio via FFmpeg, alinha com faster-whisper, traduz opcionalmente
via deep-translator e renderiza o MP4 final no Remotion.

Exemplos:
  # 1. Música única com tema, título/artista e tradução palavra por palavra
  python3 run_pipeline.py --audio musica.mp3 --song "Petite Meller High Forever" \
    --start 0 --lead-in 2.0 --theme yellow --translate pt \
    --title "High Forever" --artist "Petite Meller"

  # 2. Modo em lote (vários vídeos de uma vez)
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


def resolve_lrc(song: str | None, lrc: str | None) -> tuple[Path, dict]:
    if lrc:
        path = Path(lrc).expanduser().resolve()
        if not path.exists():
            raise FileNotFoundError(f"Arquivo .lrc não encontrado: {path}")
        return path, {}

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
    return out_lrc, {
        "title": found.get("trackName"),
        "artist": found.get("artistName"),
    }


def run_job(job: dict) -> Path:
    audio_path = Path(job["audio"]).expanduser().resolve()
    if not audio_path.exists():
        raise FileNotFoundError(f"Áudio não encontrado: {audio_path}")

    lrc_path, discovered_meta = resolve_lrc(job.get("song"), job.get("lrc"))
    start_sec = float(job.get("start", 0.0))
    end_sec = float(job["end"]) if job.get("end") is not None else None
    lead_in = float(job.get("lead_in", 2.0))
    sync_offset = float(job["sync_offset"]) if job.get("sync_offset") is not None else None
    align_mode = job.get("align", "whisper")
    whisper_model = job.get("whisper_model", "small")
    theme = job.get("theme", "purple")
    translate_lang = job.get("translate")
    translate_mode = job.get("translate_mode", "word")
    title = job.get("title") or discovered_meta.get("title")
    artist = job.get("artist") or discovered_meta.get("artist")
    ratio = job.get("ratio", "9:16")
    highlights_raw = job.get("highlight", "amor,amar,perfeita,perfecta")
    themed_raw = job.get("themed_blocks", job.get("purple_blocks", "3"))

    if isinstance(highlights_raw, list):
        highlights = {str(w).strip().lower() for w in highlights_raw if str(w).strip()}
    else:
        highlights = {w.strip().lower() for w in str(highlights_raw).split(",") if w.strip()}

    if isinstance(themed_raw, list):
        themed_idx = {int(i) for i in themed_raw}
    else:
        themed_idx = {int(i.strip()) for i in str(themed_raw).split(",") if i.strip().isdigit()}

    out_name = job.get("out")
    if out_name:
        out_video = Path(out_name)
        if not out_video.is_absolute():
            out_video = (ROOT_DIR / out_video).resolve()
    else:
        slug = discover_mod.slugify(job.get("song") or title or lrc_path.stem)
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
        theme=theme,
        translate_lang=translate_lang,
        translate_mode=translate_mode,
        title=title,
        artist=artist,
        highlight_words=highlights,
        purple_indices=themed_idx,
        audio_source=audio_path,
        audio_out=DEFAULT_AUDIO_MP3,
    )

    props = json.dumps({"data": data, "aspectRatio": ratio}, ensure_ascii=False)
    print(f"🚀 Renderizando vídeo ({ratio}, tema: {theme}, {data['durationInSeconds']}s) -> {out_video}")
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
    parser.add_argument("--title", type=str, default=None, help="Nome da música exibido na abertura")
    parser.add_argument("--artist", type=str, default=None, help="Nome do artista exibido na abertura")
    parser.add_argument("--start", type=float, default=0.0, help="Início da primeira frase desejada (s)")
    parser.add_argument("--end", type=float, default=None, help="Fim do corte (s)")
    parser.add_argument("--lead-in", type=float, default=2.0, help="Abertura antes da primeira frase (s)")
    parser.add_argument("--sync-offset", type=float, default=None, help="Ajuste de sincronia em s")
    parser.add_argument("--align", choices=["whisper", "lrc"], default="whisper", help="Modo de alinhamento das palavras")
    parser.add_argument("--whisper-model", type=str, default="small", help="Modelo faster-whisper (tiny, base, small)")
    parser.add_argument("--theme", choices=prepare_mod.VALID_THEMES, default="purple", help="Tema de cor")
    parser.add_argument("--translate", type=str, default=None, help="Idioma de tradução opcional (ex: pt)")
    parser.add_argument("--translate-mode", choices=["word", "block"], default="word", help="Tradução embaixo de cada palavra (padrão) ou bloco")
    parser.add_argument("--ratio", choices=["9:16", "16:9", "1:1"], default="9:16", help="Proporção do vídeo")
    parser.add_argument("--highlight", type=str, default="amor,amar,perfeita,perfecta", help="Palavras destaque")
    parser.add_argument("--purple-blocks", "--themed-blocks", dest="themed_blocks", type=str, default="3", help="Índices dos blocos com fundo colorido")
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
            "title": args.title,
            "artist": args.artist,
            "start": args.start,
            "end": args.end,
            "lead_in": args.lead_in,
            "sync_offset": args.sync_offset,
            "align": args.align,
            "whisper_model": args.whisper_model,
            "theme": args.theme,
            "translate": args.translate,
            "translate_mode": args.translate_mode,
            "ratio": args.ratio,
            "highlight": args.highlight,
            "themed_blocks": args.themed_blocks,
            "out": args.out,
        }
    )


if __name__ == "__main__":
    main()
