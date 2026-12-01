import React from "react";
import { CalculateMetadataFunction, Composition } from "remotion";
import {
  AspectRatio,
  KineticLyrics,
  KineticLyricsProps,
  LyricsData,
} from "./KineticLyrics";
import lyricsJson from "./lyrics.json";

const defaultData = lyricsJson as LyricsData;

const DIMENSIONS: Record<AspectRatio, { width: number; height: number }> = {
  "9:16": { width: 1080, height: 1920 },
  "16:9": { width: 1920, height: 1080 },
  "1:1": { width: 1080, height: 1080 },
};

const calculateMetadata: CalculateMetadataFunction<KineticLyricsProps> = ({
  props,
}) => {
  const fps = props.data?.fps || 30;
  const duration = props.data?.durationInSeconds || 15;
  const dims = DIMENSIONS[props.aspectRatio || "9:16"];
  return {
    fps,
    durationInFrames: Math.max(30, Math.ceil(duration * fps)),
    width: dims.width,
    height: dims.height,
  };
};

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="KineticLyrics"
      component={KineticLyrics}
      durationInFrames={Math.max(
        30,
        Math.ceil((defaultData.durationInSeconds || 15) * (defaultData.fps || 30))
      )}
      fps={defaultData.fps || 30}
      width={1080}
      height={1920}
      defaultProps={{
        data: defaultData,
        aspectRatio: "9:16" as AspectRatio,
      }}
      calculateMetadata={calculateMetadata}
    />
  );
};
