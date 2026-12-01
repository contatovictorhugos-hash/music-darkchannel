"""
Módulo 1: Descoberta gratuita de músicas em alta (YouTube Data API v3)
e busca automática de letras sincronizadas (.lrc) via LRCLIB (gratuita, sem API key).

Uso:
  python3 1_discover.py --query "Santa Fe Klan Amor"
  python3 1_discover.py --trending --region BR --max 10
"""

import argparse
import json
import os
import re
import urllib.parse
import urllib.request
from pathlib import Path

YOUTUBE_SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
YOUTUBE_VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"
LRCLIB_SEARCH_URL = "https://lrclib.net/api/search"


def load_dotenv(env_path: Path = Path(".env")) -> None:
    """Carrega variáveis de um arquivo .env local sem dependências externas."""
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def slugify(text: str) -> str:
    text = re.sub(r"[^\w\s-]", "", text.lower())
    return re.sub(r"[-\s]+", "_", text).strip("_") or "track"


def _http_get_json(url: str, params: dict | None = None) -> dict | list:
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "DarkChannelPipeline/1.0 (https://github.com/local)"},
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def search_youtube(api_key: str, query: str | None, region: str, max_results: int, trending: bool) -> list[dict]:
    """Busca vídeos de música usando YouTube Data API v3 (cota gratuita: 10.000/dia)."""
    if trending:
        data = _http_get_json(
            YOUTUBE_VIDEOS_URL,
            {
                "part": "snippet,statistics,contentDetails",
                "chart": "mostPopular",
                "videoCategoryId": "10",
                "regionCode": region,
                "maxResults": max_results,
                "key": api_key,
            },
        )
        items = data.get("items", [])
    else:
        search_data = _http_get_json(
            YOUTUBE_SEARCH_URL,
            {
                "part": "snippet",
                "q": query,
                "type": "video",
                "videoCategoryId": "10",
                "order": "viewCount",
                "maxResults": max_results,
                "key": api_key,
            },
        )
        video_ids = [item["id"]["videoId"] for item in search_data.get("items", [])]
        if not video_ids:
            return []
        details = _http_get_json(
            YOUTUBE_VIDEOS_URL,
            {
                "part": "snippet,statistics,contentDetails",
                "id": ",".join(video_ids),
                "key": api_key,
            },
        )
        items = details.get("items", [])

    results = []
    for item in items:
        snippet = item.get("snippet", {})
        stats = item.get("statistics", {})
        results.append(
            {
                "video_id": item["id"],
                "title": snippet.get("title", ""),
                "channel": snippet.get("channelTitle", ""),
                "views": int(stats.get("viewCount", 0)),
                "likes": int(stats.get("likeCount", 0)),
                "duration": item.get("contentDetails", {}).get("duration", ""),
                "url": f"https://www.youtube.com/watch?v={item['id']}",
            }
        )
    return sorted(results, key=lambda x: x["views"], reverse=True)


def clean_song_title(raw_title: str) -> str:
    """Remove sufixos comuns de YouTube para melhorar a busca no LRCLIB."""
    cleaned = re.sub(r"\(.*?\)|\[.*?\]", "", raw_title)
    cleaned = re.sub(
        r"(?i)\b(official\s*(music\s*)?video|lyric\s*video|audio|hd|4k|ft\.?|feat\.?)\b",
        "",
        cleaned,
    )
    return re.sub(r"\s+", " ", cleaned).strip(" -|")


def find_lrc_on_lrclib(query: str) -> dict | None:
    """Busca letra sincronizada (.lrc) gratuita na API do LRCLIB."""
    results = _http_get_json(LRCLIB_SEARCH_URL, {"q": query})
    if not isinstance(results, list):
        return None
    for track in results:
        if track.get("syncedLyrics"):
            return {
                "trackName": track.get("trackName"),
                "artistName": track.get("artistName"),
                "duration": track.get("duration"),
                "syncedLyrics": track.get("syncedLyrics"),
            }
    return None


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(description="Descobrir músicas no YouTube + letras LRC no LRCLIB")
    parser.add_argument("--query", type=str, help="Termo de busca (ex: 'Santa Fe Klan Amor')")
    parser.add_argument("--trending", action="store_true", help="Buscar músicas em alta no YouTube")
    parser.add_argument("--region", type=str, default="BR", help="Código do país para trending (BR, MX, US...)")
    parser.add_argument("--max", type=int, default=5, help="Quantidade de resultados")
    parser.add_argument("--out", type=str, default="output/discovered.json", help="Arquivo JSON de saída")
    args = parser.parse_args()

    api_key = os.environ.get("YOUTUBE_API_KEY")
    if not api_key:
        if not args.query:
            parser.error("Sem YOUTUBE_API_KEY no .env, informe --query 'artista musica' para buscar no LRCLIB.")
        print(f"🔎 Buscando letra sincronizada no LRCLIB para: '{args.query}'...")
        lrc = find_lrc_on_lrclib(args.query)
        if lrc:
            lrc_dir = Path(args.out).parent / "lrcs"
            lrc_dir.mkdir(parents=True, exist_ok=True)
            lrc_path = lrc_dir / f"{slugify(args.query)}.lrc"
            lrc_path.write_text(lrc["syncedLyrics"], encoding="utf-8")
            print(f"✅ Letra encontrada: {lrc['artistName']} - {lrc['trackName']} -> salva em {lrc_path}")
        else:
            print("❌ Nenhuma letra sincronizada encontrada no LRCLIB.")
        return

    if not args.trending and not args.query:
        parser.error("Informe --query 'termo' ou --trending")

    videos = search_youtube(api_key, args.query, args.region, args.max, args.trending)
    enriched = []
    for v in videos:
        clean_title = clean_song_title(v["title"])
        lrc = find_lrc_on_lrclib(clean_title)
        v["clean_title"] = clean_title
        v["has_synced_lrc"] = lrc is not None
        if lrc:
            v["lrc_match"] = f"{lrc['artistName']} - {lrc['trackName']}"
            lrc_dir = Path(args.out).parent / "lrcs"
            lrc_dir.mkdir(parents=True, exist_ok=True)
            lrc_file = lrc_dir / f"{v['video_id']}.lrc"
            lrc_file.write_text(lrc["syncedLyrics"], encoding="utf-8")
            v["lrc_path"] = str(lrc_file)
        enriched.append(v)
        status = "✅ LRC" if lrc else "❌ sem LRC"
        print(f"[{status}] {v['views']:>10,} views | {v['title']} ({v['url']})")

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(enriched, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nResultado salvo em {args.out}")


if __name__ == "__main__":
    main()
