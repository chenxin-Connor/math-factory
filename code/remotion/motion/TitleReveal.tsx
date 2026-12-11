import React from "react";
import {AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig} from "remotion";

type TitleRevealProps = {
  text: string;
  fadeSeconds?: number;
};

/** Shared palette so Remotion plates and the Manim scenes read as one film. */
export const INK = "#0b1626";
export const PAPER = "#f2f6fb";
export const MUTED = "#9fb3c8";
export const MINT = "#5ee6c0";
export const GOLD = "#ffc978";
export const RULE = "#1d3550";
export const FONT_CJK = '"PingFang SC", "Noto Sans CJK SC", "Noto Sans SC", sans-serif';
export const FONT_MATH = '"STIX Two Text", "DejaVu Sans", "Noto Sans CJK SC", sans-serif';

export const TitleReveal: React.FC<TitleRevealProps> = ({text, fadeSeconds = 0.65}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const opacity = interpolate(frame, [0, Math.max(1, fadeSeconds * fps)], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const ruleWidth = interpolate(frame, [0, fadeSeconds * fps * 1.4], [0, 96], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <AbsoluteFill style={{alignItems: "center", justifyContent: "center", textAlign: "center", padding: "0 10%"}}>
      <div style={{width: ruleWidth, height: 2, background: MINT, marginBottom: 34, opacity}} />
      <div style={{fontSize: 58, fontWeight: 600, letterSpacing: 2, lineHeight: 1.3, opacity}}>{text}</div>
    </AbsoluteFill>
  );
};

export const TitleRevealPreview: React.FC<TitleRevealProps> = (props) => (
  <AbsoluteFill style={{background: INK, color: PAPER, fontFamily: FONT_CJK}}>
    <TitleReveal {...props} />
  </AbsoluteFill>
);
