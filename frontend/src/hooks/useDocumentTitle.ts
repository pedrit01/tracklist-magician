import { useEffect } from "react";

const APP_NAME = "Tracklist Magician";

/** Título de la pestaña del navegador. */
export function useDocumentTitle(title?: string) {
  useEffect(() => {
    document.title = title ? `${title} | ${APP_NAME}` : APP_NAME;
  }, [title]);
}
