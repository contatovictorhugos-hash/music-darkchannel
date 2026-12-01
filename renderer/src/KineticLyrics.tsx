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
import { loadFont } from "@remotion/google-fonts/PlayfairDisplay";

const { fontFamily } = loadFont("normal", {
  weights: ["700", "900"],
  subsets: ["latin"],
});

export interface TimedWord {
  text: string;
  start: number;
  end: number;
  highlight?: boolean;
}

export interface LyricBlock {
  id: number;
  start: number;
  end: number;
  background?: "black" | "purple";
  words: TimedWord[];
}

export interface LyricsData {
  fps: number;
  introSeconds?: number;
  durationInSeconds: number;
  blocks: LyricBlock[];
}

const PURPLE_BG = "#4E1454";
const PURPLE_ACCENT = "#8E24AA";

/**
 * Estrela de 4 pontas usada na abertura,
 * expandindo até preencher a tela e depois revelando o fundo preto.
 */
const FourPointStarIntro: React.FC<{
  currentTime: number;
  introSeconds: number;
}> = ({ currentTime, introSeconds }) => {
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
          fill={PURPLE_BG}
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

  const activeBlock = lyricsData.blocks.find(
    (b) => currentTime >= b.start && currentTime < b.end
  );

  const isPurpleBg = activeBlock?.background === "purple";
  const fontSize = height >= 1920 ? 96 : 74;
  const bottomStarOffset = height >= 1920 ? 110 : 56;

  // Estrela inferior surge suavemente após o pico da abertura e gira continuamente
  const starAppearStart = Math.max(0.3, introSeconds * 0.45);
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

  return (
    <AbsoluteFill
      style={{
        backgroundColor: isPurpleBg ? PURPLE_BG : "#000000",
        justifyContent: "center",
        alignItems: "center",
        fontFamily,
        padding: "0 90px",
      }}
    >
      {/* Áudio extraído ou fornecido na pasta public/ */}
      <Audio src={staticFile("audio.mp3")} />

      {/* Abertura com estrela roxa de 4 pontas */}
      <FourPointStarIntro
        currentTime={currentTime}
        introSeconds={introSeconds}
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
            gap: "6px",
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

            // Transição suave para 0.35 após o fim da palavra (evita corte seco)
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
              ? isPurpleBg
                ? "#000000"
                : PURPLE_ACCENT
              : "#FFFFFF";

            return (
              <div
                key={`${activeBlock.id}-${idx}`}
                style={{
                  color,
                  fontSize,
                  fontWeight: 900,
                  lineHeight: 0.92,
                  letterSpacing: "-0.03em",
                  textTransform: "lowercase",
                  opacity: finalOpacity,
                  transform: `scale(${interpolate(scale, [0, 1], [0.85, 1])})`,
                }}
              >
                {word.text}
              </div>
            );
          })}
        </div>
      )}

      {/* Estrela na base surgindo e girando continuamente */}
      <div
        style={{
          position: "absolute",
          bottom: bottomStarOffset,
          display: "flex",
          justifyContent: "center",
          width: "100%",
          opacity: starOpacity,
        }}
      >
        <svg
          width="46"
          height="46"
          viewBox="0 0 24 24"
          fill="#FFFFFF"
          style={{
            transform: `scale(${starEntryScale}) rotate(${starRotation}deg)`,
          }}
        >
          <path d="M12 2l2.9 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l7.1-1.01L12 2z" />
        </svg>
      </div>
    </AbsoluteFill>
  );
};
