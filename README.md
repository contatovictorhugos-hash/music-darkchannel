# Music Dark Channel — Pipeline de Lyric Videos

Pipeline 100% gratuito e local para criar vídeos curtos (TikTok, Reels, Shorts) no estilo **tipografia cinética minimalista** a partir de músicas reais e arquivos `.lrc`.

## Requisitos
- **Python 3.10+**
- **Node.js 18+**
- **FFmpeg / FFprobe** instalados no `PATH`

Instale as dependências uma única vez:
```bash
cd renderer && npm install
cd .. && python3 -m venv .venv && .venv/bin/pip install faster-whisper
```

## Uso rápido (1 comando)

### 1. Com música local + busca automática da letra (LRCLIB) + alinhamento real (faster-whisper)
```bash
python3 run_pipeline.py \
  --audio sua_musica.mp3 \
  --song "Santa Fe Klan Amor" \
  --start 35 \
  --end 88
```
*(Por padrão usa `--align whisper` para sincronia palavra por palavra no áudio. Para modo rápido sem IA de áudio, use `--align lrc`.)*

### 2. Com música local + arquivo `.lrc` próprio
```bash
python3 run_pipeline.py \
  --audio sua_musica.mp3 \
  --lrc letra.lrc \
  --start 35 \
  --end 88 \
  --highlight "amor,amar,perfecta" \
  --purple-blocks "3" \
  --ratio 9:16 \
  --out output/videos/meu_video.mp4
```

### 3. Em lote (vários vídeos seguidos)
Copie `jobs.example.json` para `jobs.json`, preencha seus áudios/tempos e rode:
```bash
python3 run_pipeline.py --batch jobs.json
```

## Descoberta de músicas no YouTube (Opcional)
Copie `.env.example` para `.env`, adicione sua `YOUTUBE_API_KEY` gratuita do Google Cloud Console e busque músicas em alta já checando quais têm letra sincronizada no LRCLIB:
```bash
python3 1_discover.py --trending --region MX --max 10
```

## Preview interativo no navegador
```bash
cd renderer && npm run studio
```
