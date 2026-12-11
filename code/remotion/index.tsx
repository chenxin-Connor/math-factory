import React from "react";
import {AbsoluteFill, Audio, Composition, Folder, OffthreadVideo, Sequence, interpolate, registerRoot, staticFile, useVideoConfig} from "remotion";
import {TitleReveal, TitleRevealPreview} from "./motion/TitleReveal";
import {CourseBoard, type Board} from "./motion/CourseBoard";

type VoiceCue = {from: number; frames: number; audio: string; caption: string};

type Shot = {
  id: string;
  renderer: "remotion" | "manim";
  headline: string;
  caption: string;
  startFrame: number;
  speechEndFrame: number;
  frames: number;
  audio?: string;
  voiceCues?: VoiceCue[];
  video?: string;
  course_board?: Board;
  manim_full_frame?: boolean;
};

type Timeline = {
  fps: number;
  width: number;
  height: number;
  frames: number;
  shots: Shot[];
  music?: string;
  plateOnly?: boolean;
};

const Scene: React.FC<{shot: Shot; plateOnly?: boolean}> = ({shot, plateOnly}) => {
  const cues = shot.voiceCues ?? (shot.audio ? [{from: 0, frames: shot.speechEndFrame - shot.startFrame, audio: shot.audio, caption: shot.caption}] : []);
  const clip = shot.video ? (plateOnly ? <div /> : <OffthreadVideo src={staticFile(shot.video)} muted style={{width: "100%", height: "100%", objectFit: "contain"}} />) : undefined;
  const fullScene = shot.manim_full_frame && shot.video;
  return (
    <AbsoluteFill style={{background: fullScene && plateOnly ? "transparent" : "#0b1626", color: "#f2f6fb", fontFamily: '"PingFang SC", "Noto Sans CJK SC", sans-serif'}}>
      {fullScene ? clip : shot.course_board
        ? <CourseBoard board={shot.course_board} title={shot.headline} cueStarts={cues.map((cue) => cue.from)}>{clip}</CourseBoard>
        : clip ?? <TitleReveal text={shot.headline} />}
      {cues.map((cue) => (
        <Sequence key={cue.from} from={cue.from} durationInFrames={cue.frames}>
          {!plateOnly && <Audio src={staticFile(cue.audio)} />}
        </Sequence>
      ))}
    </AbsoluteFill>
  );
};

const MUSIC_VOLUME = 0.12;

const Music: React.FC<{file: string}> = ({file}) => {
  const {fps, durationInFrames} = useVideoConfig();
  // Fade in over the first second and out over the last three, so the bed never
  // starts or stops abruptly. The bed itself is pre-levelled to about -26 LUFS.
  return <Audio src={staticFile(file)} loop loopVolumeCurveBehavior="extend" volume={(frame) => interpolate(
    frame, [0, fps, durationInFrames - 3 * fps, durationInFrames - 1], [0, MUSIC_VOLUME, MUSIC_VOLUME, 0],
    {extrapolateLeft: "clamp", extrapolateRight: "clamp"},
  )} />;
};

const Lesson: React.FC<Timeline> = ({shots, music, plateOnly}) => (
  <AbsoluteFill>
    {music && !plateOnly && <Music file={music} />}
    {shots.map((shot) => (
      <Sequence key={shot.id} from={shot.startFrame} durationInFrames={shot.frames}>
        <Scene shot={shot} plateOnly={plateOnly} />
      </Sequence>
    ))}
  </AbsoluteFill>
);

registerRoot(() => (
  <>
    <Composition
      id="Lesson"
      component={Lesson}
      fps={30}
      width={1280}
      height={720}
      durationInFrames={1}
      defaultProps={{fps: 30, width: 1280, height: 720, frames: 1, shots: []}}
      calculateMetadata={({props}) => ({
        fps: props.fps,
        width: props.width,
        height: props.height,
        durationInFrames: props.frames,
      })}
    />
    <Folder name="MotionLibrary">
      <Composition
        id="TitleReveal"
        component={TitleRevealPreview}
        fps={30}
        width={1280}
        height={720}
        durationInFrames={60}
        defaultProps={{text: "认识集合", fadeSeconds: 0.65}}
      />
    </Folder>
  </>
));
