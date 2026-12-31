const INSTRUCTIONS = "https://github.com/pedrit01/tracklist-magician#actualizar";

/** Enlace a las instrucciones, solo si el fallo se arregla actualizando la aplicación. */
export function UpdateHelp({ errorCode }: { errorCode: string | null }) {
  if (errorCode !== "downloader_outdated") return null;
  return <p><a href={INSTRUCTIONS} target="_blank" rel="noreferrer">Cómo actualizar sin perder tus datos</a></p>;
}
