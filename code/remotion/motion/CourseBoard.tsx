import React, {type ReactNode} from "react";
import {AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig} from "remotion";
import {FONT_CJK, FONT_MATH, INK, MINT, MUTED, PAPER, RULE} from "./TitleReveal";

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

/**
 * Title and summary plates for the opening and closing shots.
 * Layout: left column carries the chapter and headline; right column is the
 * lesson's visual anchor — the two membership symbols that the whole lesson
 * is about, set large and quiet.
 */
export const CourseBoard: React.FC<Props> = ({board, title, cueStarts, children}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();

  return (
    <AbsoluteFill style={{backgroundColor: INK, color: PAPER, fontFamily: FONT_CJK}}>
      {/* faint lattice, aligned with the Manim dot grid */}
      <AbsoluteFill style={{
        backgroundImage: "radial-gradient(#1a3450 1px, transparent 1px)",
        backgroundSize: "36px 36px", backgroundPosition: "18px 18px",
        maskImage: "linear-gradient(90deg, transparent, #000 30%, #000 100%)",
      }} />
      <div style={{position: "absolute", left: 64, right: 64, top: 44, display: "flex", justifyContent: "space-between", alignItems: "center"}}>
        <div style={{fontSize: 19, letterSpacing: 1.6, color: MINT}}>{board.chapter}</div>
        <div style={{display: "flex", gap: 7}}>
          {Array.from({length: board.total}, (_, part) => (
            <div key={part} style={{height: 3, width: 26, background: part < board.part ? MINT : "#2c4763"}} />
          ))}
        </div>
      </div>

      <div style={{position: "absolute", left: 64, top: 132, width: 470}}>
        <div style={{width: 62, height: 3, background: MINT, marginBottom: 28}} />
        <div style={{fontSize: 66, fontWeight: 650, lineHeight: 1.22, letterSpacing: 1}}>{title}</div>
        <div style={{marginTop: 26, color: MUTED, fontSize: 26, lineHeight: 1.7, width: 420}}>{board.note}</div>
      </div>

      <div style={{position: "absolute", right: 96, top: 150, width: 520, height: 430, display: "flex", flexDirection: "column", justifyContent: "center", gap: 34, borderRight: `1px solid ${RULE}`, paddingRight: 40}}>
        {children ?? board.items.map((item, index) => {
          const start = index === 0 ? 0 : (cueStarts[index] ?? (cueStarts.at(-1) ?? 0) + index * 13);
          const progress = interpolate(frame, [start, start + fps * 0.55], [0, 1], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
          });
          const symbol = /^[∈∉]$/.test(item.trim());
          const meaning = item.trim() === "∈" ? "属于" : item.trim() === "∉" ? "不属于" : "";
          return (
            <div key={item} style={{
              display: "flex", alignItems: "center", justifyContent: "flex-end", gap: 30,
              opacity: progress,
              transform: `translateX(${(1 - progress) * 18}px)`,
            }}>
              {meaning && <div style={{fontSize: 22, letterSpacing: 4, color: MUTED, order: 2}}>{meaning}</div>}
              {!symbol && <div style={{width: 6, height: 6, borderRadius: 3, background: MINT, opacity: progress * 0.9}} />}
              <div style={{
                color: symbol ? MINT : PAPER,
                fontSize: symbol ? 132 : 38,
                lineHeight: 1,
                fontWeight: symbol ? 400 : 500,
                fontFamily: FONT_MATH,
                letterSpacing: symbol ? 0 : 0.5,
                order: 1,
              }}>{item}</div>
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};
