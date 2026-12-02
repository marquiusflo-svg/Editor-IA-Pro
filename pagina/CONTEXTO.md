# Contexto para continuar (leer primero)

Resumen del trabajo hecho en la sesión en la nube (nov–dic 2026), para que cualquier chat nuevo (local o nube) siga igual.

## Qué es esto
- Página **@WoloByte** (TikTok + Instagram, español, dueño en México). Nicho: GTA 6 ("de todo un poco").
- El dueño **aprueba todo** y **publica a mano**. Nunca publicar ni gastar créditos sin preguntar.
- Reglas de estilo: `CLAUDE.md` (sección WoloByte House Style) + **`pagina/estilo.md`** (biblia de estilo, checklist, backlog de mejoras, registro de versiones). Cada video debe mejorar 1–2 puntos del backlog.

## Reglas clave del dueño
- **NO usar Higgsfield ni imágenes IA** salvo que el dueño lo pida. Ilustraciones = 2D hechas en código (`src/templates/gta/SceneGraphics.tsx`) + narrador "stick" que habla.
- Tema `theme="pro"`: Montserrat Black blanco + un acento dorado `#FFC83D`, grade cinematográfico. Nada de morado/rosa neón.
- Cierre siempre "sígueme en @WoloByte". **Preguntar el CTA antes de cada video** (comentario o like para parte 2). Para tips/perdibles/dinero el dueño suele elegir "like para la parte siguiente".
- Sin logos de marcas reales. Datos verificados con fuente (`pagina/facts.md`); teorías marcadas como tales.
- Cuando se pidan capturas de métricas, mandar notificación push (el dueño se olvida).

## Flujo de un video
1. Guion en `pagina/guiones/<video>.md` (texto del post + fuentes).
2. Voz: `python3 scripts/clone-voice.py "<texto>" out.wav 2` (OmniVoice, referencia `public/voice/ref-voz.wav`, **no comercial**). Elegir la mejor toma transcribiendo con faster-whisper.
3. Pulir con ffmpeg (silenceremove, highpass, compresor, EQ, adelay=150, apad, loudnorm I=-14) → `public/voice/<video>.m4a`.
4. Re-transcribir con timestamps por palabra → captions y tiempos de escena en `src/compositions/<video>Data.ts`.
5. Composición `GTAStory` (theme pro, kicker, `graphic`, `moods`) registrada en `src/Root.tsx`.
6. Render: `npx remotion render <Id> out/x.mp4` → copiar a `pagina/media/edits/`.
7. Fondos oficiales: capturas de rockstargames.com/VI → `public/bg/`, crédito @RockstarGames.

## Archivos que NO están en GitHub (copiar a mano)
- `public/voice/` (tu voz de referencia `ref-voz.wav` + voces de cada video). Gitignored por ser personal.
- `pagina/media/edits/*.mp4` (videos renderizados).

## Estado al 2026-12-02
- Último video: **"5 ERRORES AL EMPEZAR GTA 6"** (`GTA6Errores`, v4): aprobado, se publica hoy a las 17:00.
- Pendiente aprobar: **"5 secretos · parte 3"** versión pro (`GTA6CincoSecretos3`).
- Pendiente confirmar si se subieron a TikTok "Lo pierdes para siempre" pt 1 y "Cómo ganar dinero" pt 2.
- Métricas: listas ~330–370 vistas en TikTok; IG "5 secretos" 1,353 vistas. Comentarios = 0 → probar pregunta de opinión + comentario fijado (backlog #8).
- Historial completo: `pagina/log.md`, `pagina/scoreboard.csv`, `pagina/learning.md`.
