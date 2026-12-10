import React from "react";
import {AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig} from "remotion";

type TitleRevealProps = {
  text: string;
  fadeSeconds?: number;
};

export const TitleReveal: React.FC<TitleRevealProps> = ({text, fadeSeconds = 8 / 30}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const opacity = interpolate(frame, [0, Math.max(1, fadeSeconds * fps)], [0.65, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <AbsoluteFill style={{alignItems: "center", justifyContent: "center", padding: "0 8%", textAlign: "center"}}>
      <div style={{fontSize: 64, fontWeight: 650, opacity}}>{text}</div>
    </AbsoluteFill>
  );
};

export const TitleRevealPreview: React.FC<TitleRevealProps> = (props) => (
  <AbsoluteFill style={{background: "#101825", color: "#edf4ff", fontFamily: "PingFang SC, Noto Sans CJK SC, sans-serif"}}>
    <TitleReveal {...props} />
  </AbsoluteFill>
);
