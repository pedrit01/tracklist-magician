import { useId } from "react";

import type { AnalysisChoice, Engine, Engines, Estimate } from "../api/types";
import { PRECISION_NAMES, count, formatCost, formatEstimate, formatTimeRange } from "../format";
import { useIndexedSongs } from "../hooks/useLibrary";

interface Props {
  engines: Engines;
  estimates?: Estimate[];
  choice: AnalysisChoice;
  onChange: (choice: AnalysisChoice) => void;
}

/** Elegir el motor y la precisión, con lo que tardará cada opción. */
export function AnalysisOptions({ engines, estimates, choice, onChange }: Props) {
  const group = useId();
  const engine = engines.engines.find((item) => item.name === choice.engine);
  const songs = useIndexedSongs();

  return (
    <div className="options">
      <fieldset>
        <legend>Precisión</legend>
        {engines.precisions.map(({ name, interval_seconds }) => (
          <label key={name} className="choice">
            <input type="radio" name={`${group}-precision`} checked={choice.precision === name}
              onChange={() => onChange({ ...choice, precision: name })} />
            <span>
              {PRECISION_NAMES[name]}
              <small>Escucha cada {interval_seconds} segundos. {
                duration(engine, findEstimate(estimates, { engine: choice.engine, precision: name }), songs)}</small>
            </span>
          </label>
        ))}
      </fieldset>
      <fieldset>
        <legend>Motor de reconocimiento</legend>
        {engines.engines.map(({ name, label, unavailable_reason, is_paid }) => (
          <label key={name} className="choice">
            <input type="radio" name={`${group}-engine`} checked={choice.engine === name}
              disabled={unavailable_reason !== null} onChange={() => onChange({ ...choice, engine: name })} />
            <span>
              {label}
              <small>{unavailable_reason ?? (is_paid ? "De pago" : "Gratis")}</small>
            </span>
          </label>
        ))}
      </fieldset>
    </div>
  );
}

export function findEstimate(estimates: Estimate[] | undefined, choice: AnalysisChoice): Estimate | undefined {
  return estimates?.find((item) => item.engine === choice.engine && item.precision === choice.precision);
}

/**
 * "Tardará entre 45 min y 1 h 30 min", si se conoce el ritmo del motor.
 *
 * Con canciones en la biblioteca solo se sabe el máximo: por las que reconozca no se pregunta.
 */
export function duration(engine: Engine | undefined, estimate: Estimate | undefined, indexedSongs: number): string {
  if (!engine?.seconds_per_request || !estimate) return "";
  const [shortest, longest] = [estimate.requests, estimate.max_requests].map((n) => n * engine.seconds_per_request!);
  return indexedSongs
    ? `Tardará como mucho ${formatEstimate(longest!)}.`
    : `Tardará ${formatTimeRange(shortest!, longest!)}.`;
}

/** Que las canciones se buscarán primero en la biblioteca, si las hay. */
export function LibraryNotice() {
  const songs = useIndexedSongs();
  return songs > 0 && <p>Primero se buscará en {count(songs, "canción", "canciones")} de tu biblioteca.</p>;
}

/** Coste de un motor de pago, o por qué no se puede usar. */
export function CostNotice({ engine, estimate }: { engine?: Engine; estimate?: Estimate }) {
  if (!estimate || estimate.cost === null || estimate.max_cost === null) return null;
  if (estimate.over_limit) {
    return (
      <p role="alert" className="message message-error">
        Puede necesitar {count(estimate.max_requests, "petición", "peticiones")} y el tope
        es {engine?.request_limit?.toLocaleString("es-ES")}. Elige una precisión menor.
      </p>
    );
  }
  return (
    <p className="message">
      Serán {count(estimate.requests, "petición", "peticiones")} ({formatCost(estimate.cost)}) y,
      como máximo, {estimate.max_requests.toLocaleString("es-ES")} ({formatCost(estimate.max_cost)}).
    </p>
  );
}
