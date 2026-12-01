import React from "react";
import {
  AbsoluteFill,
  Audio,
  Easing,
  interpolate,
  interpolateColors,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { useAudioData, visualizeAudio } from "@remotion/media-utils";
import { loadFont } from "@remotion/google-fonts/PlayfairDisplay";

const { fontFamily } = loadFont("normal", {
  weights: ["400", "700", "900"],
  subsets: ["latin"],
});
loadFont("italic", {
  weights: ["900"],
  subsets: ["latin"],
});

export type ThemeName = "purple" | "yellow" | "red" | "blue" | "green";

type ThemePalette = {
  bg: string;
  accent: string;
  star: string;
  starOnBg: string;
  highlightOnBg: string;
};

const THEMES: Record<ThemeName, ThemePalette> = {
  purple: {
    bg: "#4E1454",
    accent: "#9C27B0",
    star: "#A855F7",
    starOnBg: "#E9D5FF",
    highlightOnBg: "#000000",
  },
  yellow: {
    bg: "#4A3B00",
    accent: "#FBC02D",
    star: "#FACC15",
    starOnBg: "#FEF08A",
    highlightOnBg: "#000000",
  },
  red: {
    bg: "#520E18",
    accent: "#E53935",
    star: "#F87171",
    starOnBg: "#FECACA",
    highlightOnBg: "#000000",
  },
  blue: {
    bg: "#0D2B4E",
    accent: "#29B6F6",
    star: "#38BDF8",
    starOnBg: "#BAE6FD",
    highlightOnBg: "#000000",
  },
  green: {
    bg: "#0C3B2E",
    accent: "#26A69A",
    star: "#34D399",
    starOnBg: "#A7F3D0",
    highlightOnBg: "#000000",
  },
};

export interface TimedWord {
  text: string;
  translation?: string;
  start: number;
  end: number;
  highlight?: boolean;
}

export interface LyricBlock {
  id: number;
  start: number;
  end: number;
  background?: "black" | "purple" | "themed";
  translation?: string;
  words: TimedWord[];
}

export interface LyricsData {
  fps: number;
  introSeconds?: number;
  durationInSeconds: number;
  theme?: ThemeName;
  translateMode?: "word" | "block";
  meta?: {
    title?: string;
    artist?: string;
  };
  blocks: LyricBlock[];
}

const isBlockThemed = (block?: LyricBlock): boolean =>
  block?.background === "themed" || block?.background === "purple";

const hexToRgba = (hex: string, alpha: number): string => {
  const clean = hex.replace("#", "");
  const r = parseInt(clean.slice(0, 2), 16);
  const g = parseInt(clean.slice(2, 4), 16);
  const b = parseInt(clean.slice(4, 6), 16);
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
};

const StarIcon: React.FC<{
  size?: number;
  fill: string;
  style?: React.CSSProperties;
}> = ({ size = 48, fill, style }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill={fill} style={style}>
    <path d="M12 2l2.9 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l7.1-1.01L12 2z" />
  </svg>
);

/**
 * Estrela de 4 pontas usada na abertura,
 * expandindo até preencher a tela e depois revelando o fundo preto.
 */
const FourPointStarIntro: React.FC<{
  currentTime: number;
  introSeconds: number;
  fillColor: string;
}> = ({ currentTime, introSeconds, fillColor }) => {
  if (introSeconds <= 0 || currentTime > introSeconds) return null;

  const half = introSeconds * 0.55;
  const fadeStart = introSeconds * 0.6;
  const fadeEnd = introSeconds * 0.98;

  const scale = interpolate(currentTime, [0, half], [0.35, 18], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.inOut(Easing.cubic),
  });

  const opacity = interpolate(currentTime, [fadeStart, fadeEnd], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.quad),
  });

  return (
    <AbsoluteFill
      style={{
        justifyContent: "center",
        alignItems: "center",
        pointerEvents: "none",
        opacity,
      }}
    >
      <svg
        width="300"
        height="300"
        viewBox="0 0 100 100"
        style={{
          transform: `scale(${scale})`,
        }}
      >
        <path
          d="M50 0 Q55 45 100 50 Q55 55 50 100 Q45 55 0 50 Q45 45 50 0 Z"
          fill={fillColor}
        />
      </svg>
    </AbsoluteFill>
  );
};

export type AspectRatio = "9:16" | "16:9" | "1:1";

export type KineticLyricsProps = {
  data?: LyricsData;
  aspectRatio?: AspectRatio;
};

export const KineticLyrics: React.FC<KineticLyricsProps> = ({ data }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const currentTime = frame / fps;
  const lyricsData = data ?? { fps: 30, durationInSeconds: 15, blocks: [] };
  const introSeconds = lyricsData.introSeconds ?? 2.0;

  const theme = THEMES[lyricsData.theme || "purple"] ?? THEMES.purple;
  const audioUrl = staticFile("audio.mp3");
  const audioData = useAudioData(audioUrl);

  const activeIdx = lyricsData.blocks.findIndex(
    (b) => currentTime >= b.start && currentTime < b.end
  );
  const activeBlock = activeIdx >= 0 ? lyricsData.blocks[activeIdx] : undefined;

  const bottomStarOffset = height >= 1920 ? 86 : 48;
  const starCenterFromBottom = bottomStarOffset + 24;
  const isBlockTranslateMode = lyricsData.translateMode === "block";

  // Agrupa blocos temáticos contíguos para manter a cor contínua sem piscar entre eles
  const themedSpans: Array<{ start: number; end: number }> = [];
  for (const b of lyricsData.blocks) {
    if (!isBlockThemed(b)) continue;
    const last = themedSpans[themedSpans.length - 1];
    if (last && b.start - last.end < 0.4) {
      last.end = Math.max(last.end, b.end);
    } else {
      themedSpans.push({ start: b.start, end: b.end });
    }
  }

  // Onda radial saindo da estrela inferior (ida ~0.80s, saída ~0.80s)
  let waveCoverage = 0;
  for (const span of themedSpans) {
    const entryStart = Math.max(0, span.start - 0.16);
    const entryEnd = span.start + 0.64;
    const exitStart = Math.max(span.start + 0.12, span.end - 0.1);
    const exitEnd = span.end + 0.7;

    if (currentTime < entryStart || currentTime > exitEnd) continue;

    const entryProgress = interpolate(
      currentTime,
      [entryStart, entryEnd],
      [0, 1],
      {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
        easing: Easing.inOut(Easing.cubic),
      }
    );
    const exitProgress = interpolate(
      currentTime,
      [exitStart, exitEnd],
      [1, 0],
      {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
        easing: Easing.inOut(Easing.cubic),
      }
    );
    waveCoverage = Math.max(
      waveCoverage,
      Math.min(entryProgress, exitProgress)
    );
  }

  const maxRadius =
    Math.hypot(width / 2, height - starCenterFromBottom) * 1.05;
  const feather = Math.max(140, Math.round(maxRadius * 0.28));
  const fullRadius = maxRadius + feather;
  const waveRadius = waveCoverage * fullRadius;
  const innerRadius = Math.max(0, waveRadius - feather);

  const waveOpacity = interpolate(waveCoverage, [0, 0.25], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.quad),
  });

  // Mistura proporcional à presença real da onda na estrela e no centro da tela
  const starBlend =
    Math.min(1, waveRadius / Math.max(1, feather * 0.45)) * waveOpacity;
  const textCenterDist = Math.max(
    0,
    height / 2 + (isBlockTranslateMode ? 60 : 0) - starCenterFromBottom
  );
  const centerGradientAlpha =
    waveRadius <= 0
      ? 0
      : textCenterDist <= innerRadius
        ? 1
        : textCenterDist >= waveRadius
          ? 0
          : 1 - (textCenterDist - innerRadius) / feather;
  const centerBlend = Math.max(
    0,
    Math.min(1, centerGradientAlpha * waveOpacity)
  );

  const baseFontSize = height >= 1920 ? 94 : 72;
  const wordCount = activeBlock?.words.length ?? 0;
  const hasWordTranslation =
    lyricsData.translateMode !== "block" &&
    Boolean(activeBlock?.words.some((w) => w.translation));

  const fontSize =
    wordCount >= 6
      ? Math.round(baseFontSize * (hasWordTranslation ? 0.78 : 0.86))
      : hasWordTranslation && wordCount >= 5
        ? Math.round(baseFontSize * 0.88)
        : baseFontSize;

  const blockTranslationBottom = bottomStarOffset + (height >= 1920 ? 124 : 88);
  const hasMeta = Boolean(lyricsData.meta?.title || lyricsData.meta?.artist);

  // Sequência de abertura: título/artista aparecem e somem suave; depois a estrela começa a pulsar
  const metaFadeIn = interpolate(currentTime, [0.15, 0.65], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const metaFadeOut = interpolate(
    currentTime,
    [introSeconds, introSeconds + 1.1],
    [1, 0],
    {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    }
  );
  const metaOpacity = hasMeta ? Math.min(metaFadeIn, metaFadeOut) : 0;

  const starAppearStart = hasMeta
    ? introSeconds + 1.0
    : Math.max(0.3, introSeconds * 0.45);

  const starOpacity = interpolate(
    currentTime,
    [starAppearStart, starAppearStart + 0.5],
    [0, 1],
    {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    }
  );
  const starEntryScale =
    currentTime < starAppearStart
      ? 0.4
      : interpolate(
          spring({
            frame: Math.max(0, frame - Math.round(starAppearStart * fps)),
            fps,
            config: { damping: 14, stiffness: 180 },
          }),
          [0, 1],
          [0.4, 1]
        );

  // Giro rápido (+360° em 0.4s) sempre que entra um bloco colorido (Spin Burst)
  let spinBurstDeg = 0;
  for (const b of lyricsData.blocks) {
    if (isBlockThemed(b) && currentTime >= b.start) {
      const burstProgress = interpolate(
        currentTime,
        [b.start, b.start + 0.4],
        [0, 1],
        {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
          easing: Easing.out(Easing.cubic),
        }
      );
      spinBurstDeg += burstProgress * 360;
    }
  }
  const starRotation = currentTime * 36 + spinBurstDeg;

  // Pulso, Kick Hop (pulinho no grave) e Ondinha/Halo reativos à música
  let bassBoost = 0;
  let kickHopY = 0;
  let haloScale = 1;
  let haloOpacity = 0;

  if (audioData && currentTime >= starAppearStart) {
    const getBassAtFrame = (f: number) => {
      const viz = visualizeAudio({
        fps,
        frame: Math.max(0, f),
        audioData,
        numberOfSamples: 16,
        smoothing: true,
      });
      return (viz[0] + viz[1] + viz[2]) / 3;
    };

    const bass = getBassAtFrame(frame);
    const smoothBass =
      getBassAtFrame(frame - 2) * 0.1 +
      getBassAtFrame(frame - 1) * 0.2 +
      bass * 0.4 +
      getBassAtFrame(frame + 1) * 0.2 +
      getBassAtFrame(frame + 2) * 0.1;

    const pulseReady = interpolate(
      currentTime,
      [starAppearStart, starAppearStart + 0.5],
      [0, 1],
      {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      }
    );

    bassBoost =
      interpolate(smoothBass, [0.03, 0.35], [0, 0.14], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      }) * pulseReady;

    // Pulinho harmônico e suave no eixo Y nos graves mais fortes
    const kickStrength = interpolate(smoothBass, [0.14, 0.33], [0, 1], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
      easing: Easing.inOut(Easing.sin),
    });
    const maxKickHop = height >= 1920 ? 18 : 13;
    kickHopY = -maxKickHop * kickStrength * pulseReady;

    // Halo expansivo na batida forte (procurando pico nos últimos 8 frames)
    let hitAge: number | null = null;
    for (let age = 0; age <= 8; age++) {
      if (getBassAtFrame(frame - age) >= 0.16) {
        hitAge = age;
        break;
      }
    }
    if (hitAge !== null) {
      haloScale = interpolate(hitAge, [0, 8], [1.0, 2.2], {
        extrapolateRight: "clamp",
        easing: Easing.out(Easing.cubic),
      });
      haloOpacity =
        interpolate(hitAge, [0, 8], [0.42, 0], {
          extrapolateRight: "clamp",
        }) *
        starOpacity *
        pulseReady;
    }
  }

  const starFinalScale = starEntryScale * (1 + bassBoost);
  const starColor = interpolateColors(
    starBlend,
    [0, 1],
    [theme.star, theme.starOnBg]
  );
  const highlightColor = interpolateColors(
    centerBlend,
    [0, 1],
    [theme.accent, theme.highlightOnBg]
  );
  const waveBackground =
    innerRadius >= maxRadius
      ? theme.bg
      : `radial-gradient(circle at 50% calc(100% - ${starCenterFromBottom}px), ${theme.bg} 0px, ${theme.bg} ${Math.round(innerRadius)}px, ${hexToRgba(theme.bg, 0.55)} ${Math.round(innerRadius + feather * 0.55)}px, ${hexToRgba(theme.bg, 0)} ${Math.round(waveRadius)}px)`;

  const blockTranslationOpacity = activeBlock
    ? interpolate(
        frame - Math.round(activeBlock.start * fps),
        [0, 4],
        [0, 0.88],
        {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        }
      )
    : 0;

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#000000",
        justifyContent: "center",
        alignItems: "center",
        fontFamily,
        padding: "0 90px",
      }}
    >
      <Audio src={audioUrl} />

      {/* Onda radial de cor do tema saindo da estrela inferior */}
      {waveCoverage > 0.001 && (
        <AbsoluteFill
          style={{
            pointerEvents: "none",
            opacity: waveOpacity,
            background: waveBackground,
          }}
        />
      )}

      {/* Abertura com estrela de 4 pontas na cor do tema */}
      <FourPointStarIntro
        currentTime={currentTime}
        introSeconds={introSeconds}
        fillColor={theme.bg}
      />

      {/* Bloco de tipografia cinética empilhada */}
      {activeBlock && (
        <div
          style={{
            position: "relative",
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "center",
            textAlign: "center",
            gap: hasWordTranslation ? "10px" : "6px",
            paddingBottom: isBlockTranslateMode ? 120 : 0,
          }}
        >
          {activeBlock.words.map((word, idx) => {
            const wordStartFrame = Math.round(word.start * fps);
            const wordEndFrame = Math.round(word.end * fps);
            const localFrame = frame - wordStartFrame;
            if (localFrame < 0) return null;

            const scale = spring({
              frame: localFrame,
              fps,
              config: { damping: 18, stiffness: 360, mass: 0.45 },
            });

            const entryOpacity = interpolate(localFrame, [0, 2], [0, 1], {
              extrapolateRight: "clamp",
            });

            const entryBlur = interpolate(localFrame, [0, 3], [4, 0], {
              extrapolateLeft: "clamp",
              extrapolateRight: "clamp",
            });

            const pastOpacity = interpolate(
              frame - wordEndFrame,
              [0, 4],
              [1, 0.35],
              {
                extrapolateLeft: "clamp",
                extrapolateRight: "clamp",
              }
            );
            const finalOpacity = Math.min(entryOpacity, pastOpacity);

            const color = word.highlight ? highlightColor : "#FFFFFF";

            return (
              <div
                key={`${activeBlock.id}-${idx}`}
                style={{
                  display: "flex",
                  flexDirection: "column",
                  alignItems: "center",
                  opacity: finalOpacity,
                  transform: `scale(${interpolate(scale, [0, 1], [0.85, 1])})`,
                  filter:
                    entryBlur > 0.05
                      ? `blur(${entryBlur.toFixed(2)}px)`
                      : undefined,
                }}
              >
                <div
                  style={{
                    color,
                    fontSize,
                    fontWeight: 900,
                    fontStyle: word.highlight ? "italic" : "normal",
                    lineHeight: 0.92,
                    letterSpacing: "-0.03em",
                    textTransform: "lowercase",
                  }}
                >
                  {word.text}
                </div>
                {lyricsData.translateMode !== "block" && word.translation && (
                  <div
                    style={{
                      color,
                      fontSize: Math.round(fontSize * 0.28),
                      fontWeight: 400,
                      lineHeight: 1.05,
                      marginTop: 2,
                      letterSpacing: "0.01em",
                      textTransform: "lowercase",
                      opacity: 0.78,
                    }}
                  >
                    {word.translation}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {/* Tradução por bloco em posição fixa (entre a letra e a estrela) */}
      {isBlockTranslateMode && activeBlock?.translation && (
        <div
          style={{
            position: "absolute",
            bottom: blockTranslationBottom,
            width: "100%",
            padding: "0 80px",
            display: "flex",
            justifyContent: "center",
            textAlign: "center",
            opacity: blockTranslationOpacity,
            pointerEvents: "none",
          }}
        >
          <div
            style={{
              color: starColor,
              fontSize: height >= 1920 ? 30 : 24,
              fontWeight: 400,
              lineHeight: 1.25,
              maxWidth: "880px",
            }}
          >
            {activeBlock.translation}
          </div>
        </div>
      )}

      {/* Título e artista na abertura (fazem fade-out antes da estrela pulsar) */}
      {hasMeta && metaOpacity > 0.01 && (
        <div
          style={{
            position: "absolute",
            bottom: bottomStarOffset,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            textAlign: "center",
            width: "100%",
            padding: "0 48px",
            opacity: metaOpacity,
            pointerEvents: "none",
          }}
        >
          {lyricsData.meta?.title && (
            <div
              style={{
                color: "#FFFFFF",
                fontSize: 32,
                fontWeight: 700,
                letterSpacing: "0.01em",
                lineHeight: 1.15,
              }}
            >
              {lyricsData.meta.title}
            </div>
          )}
          {lyricsData.meta?.artist && (
            <div
              style={{
                color: theme.star,
                fontSize: 22,
                fontWeight: 400,
                marginTop: 4,
                opacity: 0.9,
              }}
            >
              {lyricsData.meta.artist}
            </div>
          )}
        </div>
      )}

      {/* Estrela na base: ondinha/halo + giro normal + spin burst + pulinho no grave */}
      <div
        style={{
          position: "absolute",
          bottom: bottomStarOffset,
          display: "flex",
          justifyContent: "center",
          alignItems: "center",
          width: "100%",
          pointerEvents: "none",
        }}
      >
        {haloOpacity > 0.01 && (
          <div
            style={{
              position: "absolute",
              opacity: haloOpacity,
              transform: `translateY(${kickHopY}px) scale(${haloScale}) rotate(${starRotation}deg)`,
            }}
          >
            <StarIcon size={48} fill={starColor} />
          </div>
        )}

        <div style={{ opacity: starOpacity }}>
          <StarIcon
            size={48}
            fill={starColor}
            style={{
              transform: `translateY(${kickHopY}px) scale(${starFinalScale}) rotate(${starRotation}deg)`,
              filter: `drop-shadow(0 0 8px ${theme.star}66)`,
            }}
          />
        </div>
      </div>

      {/* Vinheta suave nas bordas */}
      <AbsoluteFill
        style={{
          pointerEvents: "none",
          background:
            "radial-gradient(circle at center, transparent 52%, rgba(0, 0, 0, 0.55) 100%)",
        }}
      />

      {/* Grão leve de cinema (opacity: 0.04) */}
      <AbsoluteFill
        style={{
          pointerEvents: "none",
          opacity: 0.04,
          mixBlendMode: "screen",
        }}
      >
        <svg width="100%" height="100%">
          <filter id="cinema-grain">
            <feTurbulence
              type="fractalNoise"
              baseFrequency="0.85"
              numOctaves="2"
              seed={frame % 24}
              stitchTiles="stitch"
            />
          </filter>
          <rect width="100%" height="100%" filter="url(#cinema-grain)" />
        </svg>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
