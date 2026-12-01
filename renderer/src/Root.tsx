import React from "react";
import { Composition } from "remotion";
import { KineticLyrics, LyricsData } from "./KineticLyrics";
import lyricsJson from "./lyrics.json";

const data = lyricsJson as LyricsData;

export const RemotionRoot: React.FC = () => {
  const durationInFrames = Math.max(
    30,
    Math.ceil((data.durationInSeconds || 15) * (data.fps || 30))
  );

  return (
    <>
      <Composition
        id="KineticLyrics"
        component={KineticLyrics}
        durationInFrames={durationInFrames}
        fps={data.fps || 30}
        width={1080}
        height={1920}
        defaultProps={{
          data,
        }}
      />
    </>
  );
};
