// "GTA 6 vs GTA 5: el mundo" — WoloByte house style. Timing and captions come from the
// wolo-voice narration (voice-scripts/gta6-mundo-vs-gta5.json → gtaMundoVoice.ts).
// Facts: Leonida ~2x GTA 5 and ~3x RDR2 (Rob Nelson, Rockstar North, Aug 2026 interviews);
// hurricanes + 170+ animal species (Game Informer cover story, 29 Sep 2026).
import type {StoryScene, StoryWord} from "../templates/gta/GTAStory";
import {MUNDO_VOICE} from "./gtaMundoVoice";

export const MUNDO_SCENES: StoryScene[] = [
  {bg: "bg/mundo-0.png", title: "¿Qué mundo es más grande?", font: "impact"},
  {bg: "bg/mundo-1.png", title: "GTA 5 = Los Santos + Blaine County", font: "body"},
  {bg: "bg/mundo-2.png", title: "¡El doble que GTA 5!", font: "impact", sub: "Y 3x Red Dead 2 · según Rockstar"},
  {bg: "bg/mundo-3.png", title: "6 regiones + huracanes + 170 especies", font: "body"},
  {bg: "bg/lanz-3.png", title: "¿GTA 5 se quedó chico?", font: "impact"},
  {bg: "bg/mundo-5.png", title: "¿Quieres la parte 2?", font: "impact", sub: "Dale like 👍"},
];

export const MUNDO_KEYWORDS = ["grande", "mundo", "hogar", "doble", "tres", "Rockstar", "regiones", "huracanes", "especies", "viva", "chico", "comparación", "like", "parte", "dos", "@WoloByte"];

export const MUNDO_TIMING: number[] = [...MUNDO_VOICE.timing];

export const MUNDO_CAPTIONS: StoryWord[] = MUNDO_VOICE.captions.map((w) => ({...w}));

export const MUNDO_VOICE_TRACK: string = MUNDO_VOICE.track;
