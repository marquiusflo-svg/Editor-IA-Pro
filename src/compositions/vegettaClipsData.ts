import type {SpeedClipProps} from "./SpeedClip";

/**
 * Vegetta777 GTA 6 stream clips (Twitch, Dec 2026). Source is 1920x1080; his facecam
 * box sits right of centre (different crop per stream). His own words from Whisper.
 */
const top = 540;

export const VEGETTA_CLIPS: {id: string; frames: number; props: SpeedClipProps}[] = [
  {
    // "ASI DE FACIL PODEMOS PERDER LA POLICIA": hiding in a garbage boat.
    id: "VegettaPolicia",
    frames: 714,
    props: {
      video: "assets/vg-policia-facecam.mp4",
      captionTop: top,
      keywords: ["música,", "dormir.", "fácil", "policía,", "profesional."],
      lines: [
        [0.0, 1.9, "Imagínate la música, imagínatela."],
        [2.0, 3.9, "Luego para que tengas imaginación."],
        [4.0, 7.9, "¡Era todo yo!"],
        [8.0, 10.0, "A dormir."],
        [18.0, 21.9, "Y así de fácil podemos perder a la policía,"],
        [22.0, 23.8, "cuando eres un profesional."],
      ],
    },
  },
  {
    // "final": story completed, his spoiler-free take on the side missions.
    id: "VegettaOpinion",
    frames: 900,
    props: {
      video: "assets/vg-final-facecam.mp4",
      captionTop: top,
      keywords: ["secundarias", "divertidas.", "humor", "recomiendo"],
      lines: [
        [2.3, 5.7, "Os tengo que decir que también las misiones secundarias"],
        [5.8, 8.2, "me han parecido muy buenas y muy divertidas."],
        [8.3, 12.2, "Es una cosa que a veces os decía: siento que falta"],
        [12.3, 15.5, "más ese toque de humor en las principales,"],
        [15.6, 19.9, "y quien no haya hecho las secundarias se ha perdido partes súper divertidas."],
        [20.0, 23.1, "Os recomiendo que las hagáis cuando os aparezca la típica secundaria."],
        [23.2, 25.9, "Hacedla, porque están muy, pero que muy bien."],
        [26.0, 27.0, "Así que bueno..."],
      ],
    },
  },
];
