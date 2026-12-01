import type {SpeedClipProps} from "./SpeedClip";

/**
 * TMinnzy GTA 6 stream clips (Twitch, Nov 2026), rendered with SpeedClip.
 * Source is 2560x1440; his facecam sits top-right (cropped 540x420 at 2000,400).
 * Spanish translations of his English speech and the game dialogue, timed from
 * Whisper and his stream's own captions. Strong swearing and drug references softened.
 */
const top = 760;

export const TMINNZY_CLIPS: {id: string; frames: number; props: SpeedClipProps}[] = [
  {
    // "ONE WRONG BUTTON AND JASON WAS DEAD": he jumps out of the plane mid-mission.
    id: "TminnzyTriangulo",
    frames: 632,
    props: {
      video: "assets/tm-boton-facecam.mp4",
      captionTop: top,
      keywords: ["concentrado", "misión.", "triángulo?"],
      lines: [
        [0.5, 2.4, "Solo es una reunión rápida con un contacto."],
        [2.5, 5.4, "Estoy súper concentrado en esta misión."],
        [5.5, 6.4, "Uf, Donnie."],
        [6.5, 8.9, "¿Qué pasa? ¿Por qué me juzgas?"],
        [9.0, 11.9, "Estoy súper concentrado ahora mismo, chat."],
        [12.0, 14.4, "¡Ey! ¿Pero qué haces?"],
        [15.5, 16.4, "Espera, ¿qué rayos?"],
        [16.5, 18.6, "¿Le di al triángulo?"],
        [18.7, 21.0, "¿De verdad le di al triángulo?"],
      ],
    },
  },
  {
    // "I STOLE THEIR LAMBO AND TOLD THEM TO BUY ANOTHER ONE".
    id: "TminnzyLambo",
    frames: 896,
    props: {
      video: "assets/tm-lambo-facecam.mp4",
      captionTop: top,
      keywords: ["robaron", "Lambo", "otro", "arriba."],
      lines: [
        [3.5, 5.4, "Dirección equivocada, colega."],
        [6.5, 7.9, "¡Nos robaron el coche!"],
        [7.9, 8.9, "¿Qué ha sido eso?"],
        [9.0, 10.9, "Sí. ¿Eh?"],
        [13.0, 14.9, "¡Rayos!"],
        [16.0, 17.9, "Recuperé mi Lambo."],
        [17.0, 19.4, "¡Por favor, no lo hagas!"],
        [20.0, 21.9, "¡Más te vale pagarlo!"],
        [22.0, 24.4, "Cómprate otro."],
        [24.5, 26.4, "Que te compres otro, hombre."],
        [26.5, 29.8, "Ahora estoy arriba."],
      ],
    },
  },
];
