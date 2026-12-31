import { type ReactNode, useId, useLayoutEffect, useRef } from "react";

interface Props {
  title: string;
  onClose: () => void;
  children: ReactNode;
}

/** Ventana modal. El navegador se encarga del foco, de Escape y de bloquear la página. */
export function Dialog({ title, onClose, children }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  useLayoutEffect(() => {
    const element = dialog.current!;
    element.showModal();
    // Al cerrarla antes de quitarla de la página, el foco vuelve al botón que la abrió.
    // Con useEffect sería tarde: ya no estaría en la página
    return () => element.close();
  }, []);

  return (
    <dialog ref={dialog} aria-labelledby={titleId} onCancel={(event) => { event.preventDefault(); onClose(); }}>
      <h1 id={titleId}>{title}</h1>
      {children}
    </dialog>
  );
}
