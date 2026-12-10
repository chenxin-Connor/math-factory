import React, {type ReactNode} from "react";
import {AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig} from "remotion";

export type Board = {
  chapter: string;
  part: number;
  total: number;
  note: string;
  items: string[];
};

type Props = {
  board: Board;
  title: string;
  cueStarts: number[];
  children?: ReactNode;
};

const ink = "#142b2b";
const teal = "#006454";

export const CourseBoard: React.FC<Props> = ({board, title, cueStarts, children}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const smallTitle = title.length > 12;
  return (
    <AbsoluteFill style={{
      backgroundColor: "#f3f1e8",
      backgroundImage: "radial-gradient(#d6d9cc 1px, transparent 1px)",
      backgroundSize: "22px 22px",
      color: ink,
      fontFamily: '"PingFang SC", "Noto Sans CJK SC", sans-serif',
    }}>
      <div style={{position: "absolute", left: 64, right: 64, top: 38, display: "flex", alignItems: "center", justifyContent: "space-between"}}>
        <div style={{fontSize: 21, fontWeight: 650, color: teal}}>集合论入门<span style={{marginLeft: 15, paddingLeft: 15, borderLeft: "1px solid #aab6aa", color: ink}}>{board.chapter}</span></div>
        <div style={{display: "flex", gap: 6}}>
          {Array.from({length: board.total}, (_, part) => (
            <div key={part} style={{height: 5, width: 16, borderRadius: 3, background: part < board.part ? teal : "#c0cbbc"}} />
          ))}
        </div>
      </div>
      <div style={{
        position: "absolute", left: 60, right: 60, top: 97, bottom: 139,
        border: "1px solid #d4dcd0", borderRadius: 22, background: "#fcfbf6",
        display: "flex", alignItems: "stretch", padding: "38px 40px", gap: 26, boxShadow: "0 12px 27px #2039270d",
      }}>
        <div style={{width: 338, flexShrink: 0, display: "flex", flexDirection: "column", justifyContent: "center", paddingRight: 23}}>
          <div style={{width: 43, height: 4, borderRadius: 2, background: "#b38545", marginBottom: 20}} />
          <div style={{fontSize: smallTitle ? 41 : 47, fontWeight: 750, lineHeight: 1.25, letterSpacing: -1.4}}>{title}</div>
          <div style={{marginTop: 19, color: "#425751", fontSize: 24, lineHeight: 1.55}}>{board.note}</div>
        </div>
        <div style={{
          flex: 1, position: "relative", minWidth: 0, overflow: "hidden", borderRadius: 15, background: "#eef3e9",
          border: "1px solid #d6e1d4", display: "flex", flexDirection: "column", justifyContent: "center",
          gap: 13, padding: children ? 0 : "22px 24px",
        }}>
          {children ?? board.items.map((item, index) => {
            const start = index === 0 ? 0 : (cueStarts[index] ?? (cueStarts.at(-1) ?? 0) + index * 13);
            const progress = interpolate(frame, [start, start + fps * 0.24], [0, 1], {
              extrapolateLeft: "clamp",
              extrapolateRight: "clamp",
            });
            return (
              <div key={item} style={{
                display: "grid", placeItems: "center", minHeight: 69, padding: "6px 13px", borderRadius: 10,
                background: "#fbfcf8", border: "1px solid #dae5d8", opacity: 0.11 + 0.89 * progress,
                transform: `translateY(${(1 - progress) * 8}px)`, color: teal, fontWeight: 660,
                fontSize: item.length > 21 ? 28 : item.length > 13 ? 36 : 46,
                fontFamily: '"STIX Two Text", "PingFang SC", "DejaVu Sans", sans-serif',
                whiteSpace: "nowrap",
              }}>{item}</div>
            );
          })}
        </div>
      </div>
    </AbsoluteFill>
  );
};
