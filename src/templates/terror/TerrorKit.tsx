import React from "react";
import {AbsoluteFill, random, useCurrentFrame} from "remotion";
import {useFonts} from "../gta/GTAInfo";
import {BLOOD, Palito} from "./Palito";

const NIGHT = "radial-gradient(circle at 50% 35%, #1b2340 0%, #0b0f1f 55%, #030409 100%)";
const DISPLAY = "'Anton', 'Impact', sans-serif";
const BODY = "'Montserrat', sans-serif";

/** Red glowing eyes in the dark. */
const Eyes: React.FC<{x: number; y: number; s?: number}> = ({x, y, s = 1}) => (
  <svg width={160 * s} height={60 * s} viewBox="0 0 160 60" style={{position: "absolute", left: x, top: y, overflow: "visible"}}>
    {[30, 120].map((cx) => (
      <g key={cx}>
        <ellipse cx={cx} cy={30} rx={34} ry={20} fill={BLOOD} opacity={0.25} style={{filter: "blur(10px)"}} />
        <path d={`M ${cx - 20} 30 Q ${cx} ${cx < 60 ? 12 : 12} ${cx + 20} 30 Q ${cx} 40 ${cx - 20} 30 Z`} fill="#ff2a3d" />
        <ellipse cx={cx + 2} cy={28} rx={3} ry={6} fill="#1a0004" />
      </g>
    ))}
  </svg>
);

const Fog: React.FC<{opacity?: number}> = ({opacity = 0.35}) => (
  <AbsoluteFill style={{background: "radial-gradient(ellipse at 30% 95%, rgba(170,190,230,0.35), transparent 55%), radial-gradient(ellipse at 85% 100%, rgba(170,190,230,0.3), transparent 50%)", opacity}} />
);

const Moon: React.FC<{x: number; y: number; r: number}> = ({x, y, r}) => (
  <div style={{position: "absolute", left: x - r, top: y - r, width: r * 2, height: r * 2, borderRadius: "50%", background: "radial-gradient(circle at 40% 40%, #fffbe8, #d9dcc8 70%)", boxShadow: `0 0 ${r}px rgba(255,250,220,0.45)`}} />
);

const DeadTrees: React.FC = () => (
  <svg width={1080} height={1080} viewBox="0 0 1080 1080" style={{position: "absolute", left: 0, top: 0}}>
    <g fill="none" stroke="#05060c" strokeLinecap="round">
      <path d="M 120 1080 L 150 620 M 150 760 L 60 640 M 145 690 L 240 600 M 150 620 L 110 540" strokeWidth={22} />
      <path d="M 960 1080 L 930 660 M 935 760 L 1030 660 M 932 700 L 860 610" strokeWidth={22} />
    </g>
    <rect x={0} y={960} width={1080} height={120} fill="#05060c" />
  </svg>
);

/** 1080x1080 profile picture: Palito terrified, flashlight finds red eyes. */
export const TerrorAvatar: React.FC = () => {
  useFonts();
  return (
    <AbsoluteFill style={{background: NIGHT, overflow: "hidden"}}>
      <Moon x={620} y={215} r={58} />
      <DeadTrees />
      <Eyes x={745} y={395} s={1.45} />
      <Fog opacity={0.5} />
      <div style={{position: "absolute", left: 175, top: 175}}>
        <Palito mood="terrified" aim={-14} size={540} />
      </div>
      {/* red rim ring for the circular crop */}
      <AbsoluteFill style={{borderRadius: "50%", boxShadow: `inset 0 0 0 18px ${BLOOD}, inset 0 0 120px rgba(224,27,47,0.45)`}} />
    </AbsoluteFill>
  );
};

/** Dripping blood wordmark. */
const Drips: React.FC<{width: number; seed: string}> = ({width, seed}) => (
  <svg width={width} height={90} viewBox={`0 0 ${width} 90`} style={{position: "absolute", left: 0, top: "88%"}}>
    {[...Array(9)].map((_, i) => {
      const x = 30 + random(`${seed}x${i}`) * (width - 60);
      const h = 20 + random(`${seed}h${i}`) * 60;
      const w = 10 + random(`${seed}w${i}`) * 10;
      return <path key={i} d={`M ${x - w / 2} 0 L ${x - w / 3} ${h} Q ${x} ${h + w} ${x + w / 3} ${h} L ${x + w / 2} 0 Z`} fill={BLOOD} />;
    })}
  </svg>
);

export const TerrorLogo: React.FC<{transparent?: boolean}> = ({transparent}) => {
  useFonts();
  return (
    <AbsoluteFill style={{background: transparent ? "transparent" : NIGHT, alignItems: "center", justifyContent: "center"}}>
      {!transparent && <Fog opacity={0.45} />}
      <div style={{position: "relative", textAlign: "center"}}>
        <div style={{position: "relative", display: "inline-block"}}>
          <div style={{fontFamily: DISPLAY, fontSize: 250, lineHeight: 0.9, color: BLOOD, letterSpacing: 6, textShadow: "0 0 40px rgba(224,27,47,0.6), 0 10px 0 #05060c", WebkitTextStroke: "6px #05060c", paintOrder: "stroke fill"}}>TERROR</div>
          <Drips width={780} seed="logo" />
        </div>
        <div style={{marginTop: 70, fontFamily: BODY, fontWeight: 900, fontSize: 92, color: "#ffffff", letterSpacing: 10, textShadow: "0 6px 0 #05060c"}}>EN PALITOS</div>
      </div>
      <div style={{position: "absolute", right: 60, bottom: -30}}>
        <Palito mood="scared" aim={-160} flashlight={false} size={230} />
      </div>
    </AbsoluteFill>
  );
};

type Icon = "historias" | "leyendas" | "reales" | "tuhistoria" | "palito";

const ICON: Record<Icon, React.ReactNode> = {
  historias: (
    <g>
      <path d="M 150 40 Q 175 75 150 100 Q 125 75 150 40 Z" fill="#ffb347" />
      <path d="M 150 62 Q 162 80 150 95 Q 138 80 150 62 Z" fill="#fff3c4" />
      <rect x={118} y={105} width={64} height={150} rx={10} fill="#f4efe2" />
      <path d="M 118 140 q 14 18 0 40" stroke={BLOOD} strokeWidth={10} fill="none" />
    </g>
  ),
  leyendas: (
    <g>
      <circle cx={150} cy={150} r={95} fill="#f4efe2" />
      <circle cx={192} cy={118} r={88} fill="#0b0f1f" />
      <path d="M 70 250 L 110 190 L 150 250 Z" fill="#0b0f1f" />
    </g>
  ),
  reales: (
    <g>
      <path d="M 30 150 Q 150 40 270 150 Q 150 260 30 150 Z" fill="#f4efe2" />
      <circle cx={150} cy={150} r={55} fill={BLOOD} />
      <circle cx={150} cy={150} r={22} fill="#0b0f1f" />
      <path d="M 80 205 l -6 30 M 110 220 l -2 28 M 150 225 l 0 30" stroke={BLOOD} strokeWidth={9} strokeLinecap="round" />
    </g>
  ),
  tuhistoria: (
    <g>
      <rect x={40} y={80} width={220} height={150} rx={16} fill="#f4efe2" />
      <path d="M 40 92 L 150 170 L 260 92" stroke="#0b0f1f" strokeWidth={12} fill="none" strokeLinejoin="round" />
      <circle cx={232} cy={92} r={30} fill={BLOOD} stroke="#0b0f1f" strokeWidth={6} />
      <text x={232} y={104} fill="#fff" fontFamily={DISPLAY} fontSize={36} textAnchor="middle">!</text>
    </g>
  ),
  palito: (
    <g>
      <circle cx={150} cy={160} r={90} fill="#ffffff" stroke="#0b0f1f" strokeWidth={10} />
      <path d="M 64 140 Q 68 60 150 60 Q 232 60 238 136 Q 150 120 64 140 Z" fill="#141826" stroke="#0b0f1f" strokeWidth={8} />
      <circle cx={150} cy={82} r={12} fill={BLOOD} />
      <circle cx={122} cy={175} r={22} fill="#fff" stroke="#0b0f1f" strokeWidth={7} />
      <circle cx={180} cy={175} r={22} fill="#fff" stroke="#0b0f1f" strokeWidth={7} />
      <circle cx={124} cy={177} r={7} fill="#0b0f1f" />
      <circle cx={182} cy={177} r={7} fill="#0b0f1f" />
      <ellipse cx={152} cy={220} rx={14} ry={18} fill="#3a0d16" />
    </g>
  ),
};

/** 1080x1920 Instagram highlight cover. */
export const TerrorHighlight: React.FC<{icon: Icon}> = ({icon}) => {
  const f = useCurrentFrame();
  return (
    <AbsoluteFill style={{background: "#05060c", alignItems: "center", justifyContent: "center"}}>
      <div style={{width: 760, height: 760, borderRadius: "50%", background: NIGHT, boxShadow: `inset 0 0 0 14px ${BLOOD}, 0 0 80px rgba(224,27,47,${0.45 + f * 0})`, display: "flex", alignItems: "center", justifyContent: "center"}}>
        <svg width={400} height={400} viewBox="0 0 300 300">
          {ICON[icon]}
        </svg>
      </div>
    </AbsoluteFill>
  );
};

export const TERROR_HIGHLIGHTS: {id: string; icon: Icon}[] = [
  {id: "TP-Historias", icon: "historias"},
  {id: "TP-Leyendas", icon: "leyendas"},
  {id: "TP-Reales", icon: "reales"},
  {id: "TP-TuHistoria", icon: "tuhistoria"},
  {id: "TP-Palito", icon: "palito"},
];
