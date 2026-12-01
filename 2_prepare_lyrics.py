"""
Módulo 2: Converte um arquivo .lrc em JSON de tipografia cinética,
recorta o áudio via FFmpeg, alinha palavra por palavra via faster-whisper
e opcionalmente traduz palavras ou blocos via deep-translator.

Uso:
  python3 2_prepare_lyrics.py --lrc letra.lrc --audio musica.mp3 --start 35 --end 88 \
    --align whisper --translate pt --translate-mode word --theme purple \
    --title "High Forever" --artist "Petite Meller"
"""

import argparse
import difflib
import json
import re
import subprocess
import sys
from pathlib import Path

LRC_LINE_RE = re.compile(r"^\[(\d{2}):(\d{2}(?:\.\d{2,3})?)\]\s*(.*)$")
ROOT_DIR = Path(__file__).resolve().parent
VALID_THEMES = ("purple", "yellow", "red", "blue", "green")
MYMEMORY_LOCALE_MAP = {
    "pt": "pt-BR",
    "en": "en-US",
    "es": "es-ES",
    "fr": "fr-FR",
    "it": "it-IT",
    "de": "de-DE",
}
SPANISH_HINT_RE = re.compile(r"[ñ¿¡áéíóú]|\b(quiero|eres|amor|corazón|cuando|siempre|para|todo)\b", re.I)


def _norm_word(word: str) -> str:
    return re.sub(r"[^\wáéíóúâêôãõçñ]", "", word.lower())


def _to_mymemory_locale(code: str) -> str:
    return MYMEMORY_LOCALE_MAP.get(code.lower(), code)


def _guess_source_lang(texts: list[str]) -> str:
    joined = " ".join(texts)
    return "es" if SPANISH_HINT_RE.search(joined) else "en"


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


def translate_unique_texts(
    texts: list[str],
    target_lang: str,
    source_lang: str | None = None,
) -> dict[str, str]:
    """Traduz uma lista de textos únicos usando deep-translator (Google com fallback MyMemory)."""
    unique = []
    seen = set()
    for t in texts:
        clean = t.strip()
        if clean and clean.lower() not in seen:
            seen.add(clean.lower())
            unique.append(clean)

    if not unique:
        return {}

    try:
        from deep_translator import GoogleTranslator, MyMemoryTranslator
    except ImportError:
        venv_dir = ROOT_DIR / ".venv"
        venv_python = venv_dir / "bin" / "python"
        if venv_python.exists() and Path(sys.prefix).resolve() != venv_dir.resolve():
            script = (
                "import json, sys; "
                "import importlib.util; "
                "spec = importlib.util.spec_from_file_location('p', sys.argv[1]); "
                "m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); "
                "texts = json.loads(sys.argv[2]); "
                "src = sys.argv[4] or None; "
                "print(json.dumps(m.translate_unique_texts(texts, sys.argv[3], src), ensure_ascii=False))"
            )
            res = subprocess.run(
                [
                    str(venv_python),
                    "-c",
                    script,
                    str(Path(__file__).resolve()),
                    json.dumps(unique, ensure_ascii=False),
                    target_lang,
                    source_lang or "",
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            return json.loads(res.stdout.strip().splitlines()[-1])
        raise RuntimeError(
            "deep-translator não está instalado. Instale no venv com: "
            ".venv/bin/python -m pip install deep-translator"
        )

    guessed_src = _guess_source_lang(unique)
    src = source_lang if (source_lang and source_lang.lower() in MYMEMORY_LOCALE_MAP) else guessed_src
    google_translator = GoogleTranslator(source="auto", target=target_lang)
    try:
        mymemory_translator = MyMemoryTranslator(
            source=_to_mymemory_locale(src),
            target=_to_mymemory_locale(target_lang),
        )
    except Exception:
        mymemory_translator = MyMemoryTranslator(
            source=_to_mymemory_locale(guessed_src),
            target=_to_mymemory_locale(target_lang),
        )

    chunks: list[list[str]] = []
    current_chunk: list[str] = []
    current_len = 0
    for item in unique:
        added_len = len(item) + (1 if current_chunk else 0)
        if current_chunk and (len(current_chunk) >= 25 or current_len + added_len > 450):
            chunks.append(current_chunk)
            current_chunk = [item]
            current_len = len(item)
        else:
            current_chunk.append(item)
            current_len += added_len
    if current_chunk:
        chunks.append(current_chunk)

    mapping: dict[str, str] = {}
    for chunk in chunks:
        payload = "\n".join(chunk)
        translated_block: str | None = None
        try:
            translated_block = google_translator.translate(payload)
        except Exception:
            translated_block = mymemory_translator.translate(payload)

        lines = [line.strip() for line in (translated_block or "").splitlines() if line.strip()]
        if len(lines) == len(chunk):
            for orig, tr in zip(chunk, lines):
                mapping[orig.lower()] = tr or orig
        else:
            for orig in chunk:
                try:
                    tr = mymemory_translator.translate(orig)
                except Exception:
                    tr = orig
                mapping[orig.lower()] = (tr or orig).strip()

    return mapping


def apply_translations(
    data: dict,
    target_lang: str,
    mode: str = "word",
    source_lang: str | None = None,
) -> dict:
    """Aplica traduções por palavra ('word') ou por bloco ('block') no JSON cinético."""
    blocks = data.get("blocks", [])
    if mode == "block":
        phrases = [" ".join(w["text"] for w in b["words"]) for b in blocks]
        mapping = translate_unique_texts(phrases, target_lang, source_lang=source_lang)
        for b, phrase in zip(blocks, phrases):
            b["translation"] = mapping.get(phrase.lower(), "")
    else:
        raw_words = [
            re.sub(r"^[^\wáéíóúâêôãõçñ']+|[^\wáéíóúâêôãõçñ']+$", "", w["text"])
            for b in blocks
            for w in b["words"]
        ]
        mapping = translate_unique_texts(raw_words, target_lang, source_lang=source_lang)
        for b in blocks:
            for w in b["words"]:
                key = re.sub(r"^[^\wáéíóúâêôãõçñ']+|[^\wáéíóúâêôãõçñ']+$", "", w["text"]).lower()
                if key:
                    w["translation"] = mapping.get(key, "")

    data["translateMode"] = mode
    return data


def extract_whisper_words(
    audio_path: Path,
    prompt_text: str = "",
    model_size: str = "small",
) -> dict:
    """Extrai timestamps palavra por palavra e idioma detectado usando faster-whisper."""
    try:
        import faster_whisper  # noqa: F401
        import numpy  # noqa: F401
    except ImportError:
        venv_dir = ROOT_DIR / ".venv"
        venv_python = venv_dir / "bin" / "python"
        if venv_python.exists() and Path(sys.prefix).resolve() != venv_dir.resolve():
            script = (
                "import json, sys; from pathlib import Path; "
                "sys.path.insert(0, str(Path(sys.argv[1]).parent)); "
                "import importlib.util; "
                "spec = importlib.util.spec_from_file_location('p', sys.argv[1]); "
                "m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); "
                "print(json.dumps(m.extract_whisper_words(Path(sys.argv[2]), sys.argv[3], sys.argv[4])))"
            )
            res = subprocess.run(
                [str(venv_python), "-c", script, str(Path(__file__).resolve()), str(audio_path), prompt_text, model_size],
                check=True,
                capture_output=True,
                text=True,
            )
            return json.loads(res.stdout.strip().splitlines()[-1])
        raise RuntimeError(
            "faster-whisper não está instalado. Crie o venv e instale com: "
            "python3 -m venv .venv && .venv/bin/python -m pip install faster-whisper"
        )

    import numpy as np
    from faster_whisper import WhisperModel

    raw = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(audio_path),
            "-f",
            "f32le",
            "-acodec",
            "pcm_f32le",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-",
        ]
    )
    audio = np.frombuffer(raw, dtype=np.float32)

    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    segments, info = model.transcribe(
        audio,
        word_timestamps=True,
        initial_prompt=prompt_text or None,
    )
    words = []
    for seg in segments:
        for w in seg.words or []:
            text = w.word.strip()
            if not text:
                continue
            words.append(
                {
                    "text": text,
                    "norm": _norm_word(text),
                    "start": round(float(w.start), 3),
                    "end": round(max(float(w.end), float(w.start) + 0.08), 3),
                }
            )
    return {
        "words": words,
        "language": getattr(info, "language", None),
    }


def build_kinetic_blocks(
    entries: list[dict],
    highlight_words: set[str],
    themed_indices: set[int],
    intro_seconds: float,
    sync_offset: float = -0.18,
    sing_ratio: float = 0.65,
) -> dict:
    """
    Fallback baseado em .lrc: concentra a entrada das palavras na janela ativa
    da frase (sing_ratio) para evitar atraso no final antes da pausa.
    """
    blocks = []
    total_duration = 0.0

    for idx, entry in enumerate(entries):
        words = entry["text"].split()
        if not words:
            continue
        shifted_start = max(0.0, round(entry["start"] + sync_offset, 3))
        shifted_end = max(shifted_start + 0.25, round(entry["end"] + sync_offset, 3))
        active_duration = max(0.25, (shifted_end - shifted_start) * sing_ratio)
        total_chars = sum(max(len(w), 1) for w in words)

        cursor = shifted_start
        timed_words = []
        for w in words:
            weight = max(len(w), 1) / total_chars
            w_dur = active_duration * weight
            timed_words.append(
                {
                    "text": w,
                    "start": round(cursor, 3),
                    "end": round(cursor + w_dur, 3),
                    "highlight": _norm_word(w) in highlight_words,
                }
            )
            cursor += w_dur

        bg = "themed" if idx in themed_indices else "black"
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


def align_blocks_with_whisper(
    entries: list[dict],
    whisper_words: list[dict],
    highlight_words: set[str],
    themed_indices: set[int],
    intro_seconds: float,
    sync_offset: float = -0.08,
) -> dict:
    """
    Mapeia os timestamps reais extraídos pelo faster-whisper para os blocos do .lrc,
    interpolando apenas palavras não casadas dentro de cada bloco.
    """
    fallback = build_kinetic_blocks(
        entries,
        highlight_words,
        themed_indices,
        intro_seconds,
        sync_offset=sync_offset,
    )

    flat_lrc: list[tuple[int, int, str]] = []
    for b_idx, block in enumerate(fallback["blocks"]):
        for w_idx, w in enumerate(block["words"]):
            flat_lrc.append((b_idx, w_idx, _norm_word(w["text"])))

    lrc_norms = [item[2] for item in flat_lrc]
    w_norms = [w["norm"] for w in whisper_words]

    matcher = difflib.SequenceMatcher(None, lrc_norms, w_norms, autojunk=False)
    matched: dict[tuple[int, int], tuple[float, float]] = {}

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag in ("equal", "replace") and (i2 - i1) == (j2 - j1):
            for offset in range(i2 - i1):
                b_idx, w_idx, _ = flat_lrc[i1 + offset]
                ww = whisper_words[j1 + offset]
                w_start = max(0.0, round(ww["start"] + sync_offset, 3))
                w_end = max(w_start + 0.08, round(ww["end"] + sync_offset, 3))
                matched[(b_idx, w_idx)] = (w_start, w_end)

    blocks = fallback["blocks"]
    for b_idx, block in enumerate(blocks):
        words = block["words"]
        fallback_start = block["start"]
        for w_idx, w in enumerate(words):
            if (b_idx, w_idx) in matched:
                w_start, w_end = matched[(b_idx, w_idx)]
                # Whisper às vezes absorve o silêncio anterior na 1ª palavra da frase
                if w_idx == 0 and (w_end - w_start) > 0.65:
                    w_start = max(w_start, min(fallback_start, round(w_end - 0.35, 3)))
                w["start"], w["end"] = w_start, w_end

        # Garante monotonicidade e ajusta início/fim do bloco conforme palavras reais
        for w_idx in range(len(words)):
            if w_idx > 0 and words[w_idx]["start"] < words[w_idx - 1]["start"]:
                words[w_idx]["start"] = words[w_idx - 1]["end"]
            words[w_idx]["end"] = max(words[w_idx]["end"], words[w_idx]["start"] + 0.08)

        block["start"] = words[0]["start"]
        if b_idx > 0 and block["start"] < blocks[b_idx - 1]["end"]:
            blocks[b_idx - 1]["end"] = block["start"]

    return fallback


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
    sync_offset: float | None = None,
    align_mode: str = "whisper",
    whisper_model: str = "small",
    theme: str = "purple",
    translate_lang: str | None = None,
    translate_mode: str = "word",
    title: str | None = None,
    artist: str | None = None,
    highlight_words: set[str] | None = None,
    purple_indices: set[int] | None = None,
    audio_source: Path | None = None,
    audio_out: Path | None = None,
) -> dict:
    """Prepara lyrics.json e (opcionalmente) corta o áudio mantendo a abertura sincronizada."""
    effective_start = max(0.0, round(start_sec - lead_in, 3))
    entries = parse_lrc(lrc_path)
    sliced = slice_entries(entries, effective_start, end_sec)

    audio_duration: float | None = None
    if audio_source is not None and audio_out is not None:
        audio_duration = cut_audio_ffmpeg(audio_source, audio_out, effective_start, end_sec)

    target_audio = audio_out if (audio_out and audio_out.exists()) else audio_source

    detected_lang: str | None = None
    if align_mode == "whisper" and target_audio is not None:
        effective_offset = -0.08 if sync_offset is None else sync_offset
        prompt_text = " ".join(e["text"] for e in sliced)
        print(f"🎙️ Alinhando palavras reais via faster-whisper ({whisper_model})...")
        whisper_res = extract_whisper_words(target_audio, prompt_text, whisper_model)
        detected_lang = whisper_res.get("language")
        data = align_blocks_with_whisper(
            sliced,
            whisper_res["words"],
            highlight_words or set(),
            purple_indices or set(),
            intro_seconds=lead_in,
            sync_offset=effective_offset,
        )
    else:
        effective_offset = -0.18 if sync_offset is None else sync_offset
        data = build_kinetic_blocks(
            sliced,
            highlight_words or set(),
            purple_indices or set(),
            intro_seconds=lead_in,
            sync_offset=effective_offset,
        )

    data["theme"] = theme if theme in VALID_THEMES else "purple"

    if title or artist:
        data["meta"] = {
            "title": (title or "").strip(),
            "artist": (artist or "").strip(),
        }

    if translate_lang:
        print(f"🌐 Traduzindo para '{translate_lang}' (modo: {translate_mode}) via deep-translator...")
        data = apply_translations(data, translate_lang, mode=translate_mode, source_lang=detected_lang)

    if audio_duration is not None:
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
    parser.add_argument("--lead-in", type=float, default=2.0, help="Abertura da estrela em s (padrão: 2.0)")
    parser.add_argument("--sync-offset", type=float, default=None, help="Ajuste manual em s")
    parser.add_argument("--align", choices=["whisper", "lrc"], default="whisper", help="Modo de sincronia das palavras")
    parser.add_argument("--whisper-model", type=str, default="small", help="Modelo faster-whisper (tiny, base, small)")
    parser.add_argument("--theme", choices=VALID_THEMES, default="purple", help="Tema de cor")
    parser.add_argument("--translate", type=str, default=None, help="Idioma de tradução opcional (ex: pt, es, en)")
    parser.add_argument("--translate-mode", choices=["word", "block"], default="word", help="Tradução por palavra (padrão) ou bloco")
    parser.add_argument("--title", type=str, default=None, help="Nome da música exibido na abertura")
    parser.add_argument("--artist", type=str, default=None, help="Nome do artista exibido na abertura")
    parser.add_argument("--highlight", type=str, default="amor,amar,perfeita,perfecta", help="Palavras destaque")
    parser.add_argument("--purple-blocks", "--themed-blocks", dest="themed_blocks", type=str, default="3", help="Índices dos blocos com fundo colorido")
    parser.add_argument("--out", default="renderer/src/lyrics.json", help="JSON de saída")
    args = parser.parse_args()

    highlights = {w.strip().lower() for w in args.highlight.split(",") if w.strip()}
    themed_idx = {int(i.strip()) for i in args.themed_blocks.split(",") if i.strip().isdigit()}

    data = prepare_project_assets(
        lrc_path=Path(args.lrc),
        out_json=Path(args.out),
        start_sec=args.start,
        end_sec=args.end,
        lead_in=args.lead_in,
        sync_offset=args.sync_offset,
        align_mode=args.align,
        whisper_model=args.whisper_model,
        theme=args.theme,
        translate_lang=args.translate,
        translate_mode=args.translate_mode,
        title=args.title,
        artist=args.artist,
        highlight_words=highlights,
        purple_indices=themed_idx,
        audio_source=Path(args.audio) if args.audio else None,
        audio_out=Path(args.audio_out) if args.audio else None,
    )
    print(f"✅ Gerado {args.out} com {len(data['blocks'])} blocos ({data['durationInSeconds']}s).")
    if args.audio:
        print(f"✅ Áudio cortado e salvo em {args.audio_out}.")


if __name__ == "__main__":
    main()
