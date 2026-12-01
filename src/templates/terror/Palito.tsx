import React from "react";
import {useCurrentFrame} from "remotion";

/**
 * "Palito" — the stick-figure protagonist of Terror en Palitos.
 * Same character as the GTA narrator (white body, big head, cap), recolored
 * for horror: blood-red accents, flashlight, scared expressions, trembling.
 */
export type PalitoMood = "neutral" | "scared" | "terrified" | "suspicious";

const INK = "#0b0f1f";
export const BLOOD = "#e01b2f";

export const Palito: React.FC<{
  mood?: PalitoMood;
  flashlight?: boolean;
  /** Flashlight angle in degrees (0 = right, negative = up). */
  aim?: number;
  size?: number;
  style?: React.CSSProperties;
}> = ({mood = "scared", flashlight = true, aim = -10, size = 400, style}) => {
  const frame = useCurrentFrame();
  const fear = mood === "terrified" ? 1 : mood === "scared" ? 0.55 : 0;
  const shake = (Math.sin(frame * 2.3) + Math.sin(frame * 3.7)) * 1.2 * fear;
  const breathe = 1 + Math.sin(frame / (fear ? 4 : 10)) * (0.012 + fear * 0.01);
  const blink = frame % 96 > 91 && fear < 1 ? 0.12 : 1;
  const P = (x: number, y: number, deg: number, len: number) => [x + Math.cos((deg * Math.PI) / 180) * len, y + Math.sin((deg * Math.PI) / 180) * len];
  const [sx, sy] = [100, 138];
  // right arm holds the flashlight
  const up = aim - 10 + Math.sin(frame / 9) * 3 * fear;
  const [ex, ey] = P(sx, sy, up + 25, 44);
  const [hx, hy] = P(ex, ey, aim, 40);
  // left arm: hand near the mouth when scared, hanging otherwise
  const lup = fear ? 215 : 115;
  const lfore = fear ? 300 + Math.sin(frame / 3) * 6 * fear : 70;
  const [lex, ley] = P(sx, sy, lup, 42);
  const [lhx, lhy] = P(lex, ley, lfore, 36);
  const knees = fear * Math.sin(frame * 1.9) * 4;
  const limb = (d: string, w = 11) => (
    <>
      <path d={d} stroke={INK} strokeWidth={w + 8} strokeLinecap="round" strokeLinejoin="round" fill="none" />
      <path d={d} stroke="url(#plLimb)" strokeWidth={w} strokeLinecap="round" strokeLinejoin="round" fill="none" />
    </>
  );
  const eyeR = mood === "terrified" ? 15 : mood === "scared" ? 12 : 0;
  const sweatY = (frame * 1.6) % 40;

  return (
    <svg width={size} height={size * 1.6} viewBox="0 0 200 320" style={{overflow: "visible", ...style}}>
      <defs>
        <radialGradient id="plHead" cx="40%" cy="35%" r="70%">
          <stop offset="0%" stopColor="#ffffff" />
          <stop offset="100%" stopColor="#d3d9e6" />
        </radialGradient>
        <linearGradient id="plLimb" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#ffffff" />
          <stop offset="100%" stopColor="#d6dce8" />
        </linearGradient>
        <linearGradient id="plCap" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#2b2f3d" />
          <stop offset="100%" stopColor="#0b0d14" />
        </linearGradient>
        <linearGradient id="plBeam" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0%" stopColor="#fff6c8" stopOpacity={0.85} />
          <stop offset="100%" stopColor="#fff6c8" stopOpacity={0} />
        </linearGradient>
      </defs>
      {/* flashlight beam (drawn first so the body sits on top) */}
      {flashlight ? (
        <g transform={`translate(${hx} ${hy}) rotate(${aim})`} style={{mixBlendMode: "screen"}}>
          <path d="M 18 -6 L 420 -110 L 420 110 L 18 6 Z" fill="url(#plBeam)" opacity={0.55 + Math.sin(frame / 2.1) * 0.05} />
        </g>
      ) : null}
      <ellipse cx={100} cy={312} rx={46} ry={8} fill="rgba(0,0,0,0.45)" />
      <g transform={`translate(${shake} 0)`}>
        {/* legs (knocking knees) */}
        {limb(`M 100 204 Q ${92 + knees} 250 80 296`)}
        {limb(`M 100 204 Q ${110 - knees} 250 122 296`)}
        <ellipse cx={74} cy={300} rx={17} ry={9} fill={BLOOD} stroke={INK} strokeWidth={5} />
        <ellipse cx={128} cy={300} rx={17} ry={9} fill={BLOOD} stroke={INK} strokeWidth={5} />
        <g transform={`translate(100 204) scale(1 ${breathe}) translate(-100 -204)`}>
          {limb(`M 100 120 Q 104 162 100 204`, 13)}
          {/* left arm */}
          {limb(`M ${sx} ${sy} L ${lex} ${ley} L ${lhx} ${lhy}`)}
          <circle cx={lhx} cy={lhy} r={9} fill="#fff" stroke={INK} strokeWidth={5} />
          {/* right arm + flashlight */}
          {limb(`M ${sx} ${sy} L ${ex} ${ey} L ${hx} ${hy}`)}
          {flashlight ? (
            <g transform={`translate(${hx} ${hy}) rotate(${aim})`}>
              <rect x={-6} y={-7} width={26} height={14} rx={4} fill="#1d2130" stroke={INK} strokeWidth={4} />
              <rect x={16} y={-10} width={8} height={20} rx={3} fill="#3a3f52" stroke={INK} strokeWidth={4} />
              <rect x={22} y={-8} width={3} height={16} fill="#fff6c8" />
            </g>
          ) : null}
          <circle cx={hx} cy={hy} r={9} fill="#fff" stroke={INK} strokeWidth={5} />
          {/* head */}
          <g transform={`rotate(${mood === "suspicious" ? 6 : Math.sin(frame / 7) * 2 * fear} 100 110)`}>
            <circle cx={100} cy={70} r={46} fill="url(#plHead)" stroke={INK} strokeWidth={6} />
            {/* cap */}
            <path d="M 56 60 Q 58 20 100 20 Q 142 20 145 58 Q 100 50 56 60 Z" fill="url(#plCap)" stroke={INK} strokeWidth={5} />
            <path d="M 128 56 Q 150 52 168 58" stroke={INK} strokeWidth={13} strokeLinecap="round" fill="none" />
            <path d="M 128 56 Q 150 52 168 58" stroke={BLOOD} strokeWidth={7} strokeLinecap="round" fill="none" />
            <circle cx={100} cy={36} r={7} fill={BLOOD} />
            {/* brows */}
            {mood === "suspicious" ? (
              <>
                <path d="M 80 64 L 98 68" stroke={INK} strokeWidth={5} strokeLinecap="round" />
                <path d="M 108 60 q 8 -5 16 0" stroke={INK} strokeWidth={4} strokeLinecap="round" fill="none" />
              </>
            ) : (
              <>
                <path d={`M 80 ${58 - fear * 6} q 8 ${fear ? 4 : -5} 16 ${fear ? 6 : 0}`} stroke={INK} strokeWidth={4} strokeLinecap="round" fill="none" />
                <path d={`M 108 ${64 - fear * 0} q 8 ${fear ? -4 : -5} 16 ${fear ? -6 : 0}`} stroke={INK} strokeWidth={4} strokeLinecap="round" fill="none" />
              </>
            )}
            {/* eyes */}
            {eyeR ? (
              <>
                <circle cx={89} cy={78} r={eyeR} fill="#fff" stroke={INK} strokeWidth={4} />
                <circle cx={119} cy={78} r={eyeR} fill="#fff" stroke={INK} strokeWidth={4} />
                <circle cx={91 + Math.sin(frame / 5) * 2} cy={79} r={mood === "terrified" ? 3.5 : 5} fill={INK} />
                <circle cx={121 + Math.sin(frame / 5) * 2} cy={79} r={mood === "terrified" ? 3.5 : 5} fill={INK} />
              </>
            ) : (
              <>
                <ellipse cx={91} cy={78} rx={6.5} ry={(mood === "suspicious" ? 5 : 9) * blink} fill={INK} />
                <ellipse cx={117} cy={78} rx={6.5} ry={9 * blink} fill={INK} />
              </>
            )}
            {/* sweat drop */}
            {fear ? <path d={`M 142 ${64 + sweatY * 0.6} q 7 11 0 16 q -7 -5 0 -16`} fill="#8fd3ff" stroke={INK} strokeWidth={2.5} opacity={1 - sweatY / 40} /> : null}
            {/* mouth */}
            {mood === "terrified" ? (
              <ellipse cx={104} cy={102} rx={9} ry={12} fill="#3a0d16" stroke={INK} strokeWidth={3} />
            ) : mood === "scared" ? (
              <path d="M 92 102 q 6 -6 12 0 q 6 6 12 0" stroke={INK} strokeWidth={4} fill="none" strokeLinecap="round" />
            ) : mood === "suspicious" ? (
              <path d="M 95 100 L 115 98" stroke={INK} strokeWidth={4.5} strokeLinecap="round" />
            ) : (
              <path d="M 93 96 Q 105 106 117 96" stroke={INK} strokeWidth={4.5} fill="none" strokeLinecap="round" />
            )}
          </g>
        </g>
      </g>
    </svg>
  );
};
