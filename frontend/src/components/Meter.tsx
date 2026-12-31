/** Barra de progreso, de 0 a 100. */
export function Meter({ label, percent }: { label: string; percent: number }) {
  return <progress className="meter" aria-label={label} max={100} value={percent} />;
}
