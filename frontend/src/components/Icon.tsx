const PATHS = {
  check: "M5 12.5l4.5 4.5L19 7",
  question: "M8.5 9a3.5 3.5 0 1 1 5.2 3c-1.1.7-1.7 1.3-1.7 2.5M12 18.4v.1",
  pencil: "M4 20l1-4.5L16.5 4 20 7.5 8.5 19 4 20z",
  alert: "M12 4 2.5 20h19L12 4zM12 10v4.5M12 17.2v.1",
  clock: "M12 3.5a8.5 8.5 0 1 0 0 17 8.5 8.5 0 0 0 0-17zM12 7.5V12l3 2",
};

export type IconName = keyof typeof PATHS;

/** Icono decorativo: siempre va junto a un texto que dice lo mismo. */
export function Icon({ name }: { name: IconName }) {
  return (
    <svg className="icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
      <path d={PATHS[name]} />
    </svg>
  );
}
