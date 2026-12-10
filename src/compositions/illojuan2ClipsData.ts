import type {SpeedClipProps} from "./SpeedClip";

/**
 * IlloJuan GTA 6 clips, second batch (Twitch, early Dec 2026). Source is 1920x1080;
 * facecam cropped 390x260 at (64,680). His own words from Whisper, lightly cleaned.
 */
const top = 662;

export const ILLOJUAN2_CLIPS: {id: string; frames: number; props: SpeedClipProps}[] = [
  {
    // "gafada": he parks the helicopter, Jason walks into the still-spinning rotor.
    id: "IlloJuanHelicoptero",
    frames: 1050,
    props: {
      video: "assets/ij2-gafada-facecam.mp4",
      captionTop: top,
      keywords: ["aparco?", "tren?", "Jason,", "no!", "suelo"],
      lines: [
        [0.0, 1.1, "¿Dónde aparco?"],
        [1.2, 4.9, "¿En las vías del tren?"],
        [5.0, 5.8, "¿Me la juego?"],
        [5.9, 10.3, "Este caminito de tierra parece que no va a tener tráfico de nada."],
        [10.4, 12.7, "Yo aparcaría aquí, la verdad."],
        [12.8, 13.5, "¿Vale?"],
        [16.5, 17.1, "Voy a dejarlo aquí."],
        [17.2, 19.5, "Jason, ¿qué hace?"],
        [19.6, 20.5, "¿Qué hace, tío?"],
        [20.6, 24.3, "¡No! ¡No! ¡No!"],
        [24.4, 27.7, "Pero si estaba en el suelo..."],
        [27.8, 31.7, "Estaba en el suelo, tío."],
      ],
    },
  },
  {
    // "carrerón": a night street race that ends in a crash.
    id: "IlloJuanCarrera",
    frames: 1349,
    props: {
      video: "assets/ij2-carreron-facecam.mp4",
      captionTop: top,
      keywords: ["carrera!", "guapo!", "rebufo,", "rebufo!", "guapísimo,"],
      lines: [
        [0.5, 2.4, "¡Mira, mira! ¡Mira esta!"],
        [2.5, 5.2, "¡Una carrera!"],
        [5.3, 7.1, "¡Venga!"],
        [7.2, 10.1, "¡Qué guapo!"],
        [11.0, 12.6, "Este coche..."],
        [12.7, 15.6, "¡Guau! ¡Qué va! ¡Qué va!"],
        [15.7, 17.1, "¡Me gana, eh!"],
        [17.2, 20.0, "¡Madre mía! ¡Pero eso corre muchísimo!"],
        [20.1, 22.0, "¡Vale, se puede, eh!"],
        [22.1, 26.2, "¡Rebufo, rebufo! ¡Rebufo, rebufo!"],
        [26.3, 28.6, "¡Guapísimo, eh! ¡Yeah!"],
        [28.7, 32.9, "¡Carrera, no!"],
        [33.1, 35.6, "¡Una carrera, no!"],
      ],
    },
  },
];
