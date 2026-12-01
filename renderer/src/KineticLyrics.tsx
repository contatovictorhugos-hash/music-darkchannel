import React from "react";
import {
  AbsoluteFill,
  Audio,
  Easing,
  interpolate,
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
  const { fps, height } = useVideoConfig();
  const currentTime = frame / fps;
  const lyricsData = data ?? { fps: 30, durationInSeconds: 15, blocks: [] };
  const introSeconds = lyricsData.introSeconds ?? 2.0;

  const theme = THEMES[lyricsData.theme || "purple"] ?? THEMES.purple;
  const audioUrl = staticFile("audio.mp3");
  const audioData = useAudioData(audioUrl);

  const activeBlock = lyricsData.blocks.find(
    (b) => currentTime >= b.start && currentTime < b.end
  );

  const isThemedBg =
    activeBlock?.background === "themed" || activeBlock?.background === "purple";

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

  const bottomStarOffset = height >= 1920 ? 110 : 56;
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
  const starRotation = currentTime * 36;

  // Pulso reativo aos graves da música
  let bassBoost = 0;
  if (audioData && currentTime >= starAppearStart) {
    const visualization = visualizeAudio({
      fps,
      frame,
      audioData,
      numberOfSamples: 16,
      smoothing: true,
    });
    const bass = (visualization[0] + visualization[1] + visualization[2]) / 3;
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
      interpolate(bass, [0.02, 0.35], [0, 0.2], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      }) * pulseReady;
  }

  const starFinalScale = starEntryScale * (1 + bassBoost);
  const starColor = isThemedBg ? theme.starOnBg : theme.star;

  return (
    <AbsoluteFill
      style={{
        backgroundColor: isThemedBg ? theme.bg : "#000000",
        justifyContent: "center",
        alignItems: "center",
        fontFamily,
        padding: "0 90px",
      }}
    >
      <Audio src={audioUrl} />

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
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "center",
            textAlign: "center",
            gap: hasWordTranslation ? "10px" : "6px",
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

            const color = word.highlight
              ? isThemedBg
                ? theme.highlightOnBg
                : theme.accent
              : "#FFFFFF";

            return (
              <div
                key={`${activeBlock.id}-${idx}`}
                style={{
                  display: "flex",
                  flexDirection: "column",
                  alignItems: "center",
                  opacity: finalOpacity,
                  transform: `scale(${interpolate(scale, [0, 1], [0.85, 1])})`,
                }}
              >
                <div
                  style={{
                    color,
                    fontSize,
                    fontWeight: 900,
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

          {lyricsData.translateMode === "block" && activeBlock.translation && (
            <div
              style={{
                color: starColor,
                fontSize: Math.round(fontSize * 0.32),
                fontWeight: 400,
                lineHeight: 1.2,
                marginTop: 20,
                opacity: 0.85,
              }}
            >
              {activeBlock.translation}
            </div>
          )}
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

      {/* Estrela na base na cor do tema, girando e pulsando no grave */}
      <div
        style={{
          position: "absolute",
          bottom: bottomStarOffset,
          display: "flex",
          justifyContent: "center",
          width: "100%",
          opacity: starOpacity,
          pointerEvents: "none",
        }}
      >
        <svg
          width="48"
          height="48"
          viewBox="0 0 24 24"
          fill={starColor}
          style={{
            transform: `scale(${starFinalScale}) rotate(${starRotation}deg)`,
            filter: `drop-shadow(0 0 8px ${theme.star}66)`,
          }}
        >
          <path d="M12 2l2.9 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l7.1-1.01L12 2z" />
        </svg>
      </div>
    </AbsoluteFill>
  );
};
