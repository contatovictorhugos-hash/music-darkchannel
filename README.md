# Music Dark Channel — Pipeline de Lyric Videos

Pipeline 100% gratuito e local para criar vídeos curtos (TikTok, Reels, Shorts) no estilo **tipografia cinética minimalista** a partir de músicas reais e arquivos `.lrc`.

## Requisitos
- **Python 3.10+**
- **Node.js 18+**
- **FFmpeg / FFprobe** instalados no `PATH`

Instale as dependências uma única vez:
```bash
cd renderer && npm install
cd .. && python3 -m venv .venv && .venv/bin/python -m pip install faster-whisper deep-translator
```

## Temas disponíveis (`--theme`)
- `purple` *(padrão)*
- `yellow`
- `red`
- `blue`
- `green`

A cor do tema controla a estrela de abertura, a estrela inferior (que gira e pulsa conforme os graves da música), as palavras destacadas e os blocos de fundo colorido (`--themed-blocks`).

## Uso rápido (1 comando)

### 1. Com música local + busca automática da letra (LRCLIB) + alinhamento real (faster-whisper)
```bash
python3 run_pipeline.py \
  --audio sua_musica.mp3 \
  --song "Santa Fe Klan Amor" \
  --start 35 \
  --end 88 \
  --theme purple \
  --translate pt
```
*(Por padrão usa `--align whisper` para sincronia palavra por palavra no áudio e `--translate-mode word` para tradução pequena abaixo de cada palavra. Use `--translate-mode block` para traduzir por frase ou `--align lrc` para modo rápido sem IA de áudio.)*

### 2. Com música local + arquivo `.lrc` próprio + título/artista na abertura
```bash
python3 run_pipeline.py \
  --audio sua_musica.mp3 \
  --lrc letra.lrc \
  --title "High Forever" \
  --artist "Petite Meller" \
  --start 0 \
  --lead-in 1.6 \
  --theme yellow \
  --translate pt \
  --translate-mode word \
  --highlight "love,away,sense,middle" \
  --themed-blocks "3,11" \
  --ratio 9:16 \
  --out videos_aprovados/meu_video.mp4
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
