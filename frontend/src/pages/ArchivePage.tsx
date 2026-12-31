import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router";

import { api } from "../api/client";
import { isActive } from "../api/types";
import { ErrorMessage } from "../components/ErrorMessage";
import { SetList } from "../components/SetList";
import { PLATFORM_NAMES, STATUS_NAMES, count } from "../format";
import { useDebounced } from "../hooks/useDebounced";
import { useDocumentTitle } from "../hooks/useDocumentTitle";

const ORDERS: Record<string, { label: string; sort: string; order: string }> = {
  recientes: { label: "Más recientes", sort: "date", order: "desc" },
  antiguas: { label: "Más antiguas", sort: "date", order: "asc" },
  titulo: { label: "Título", sort: "title", order: "asc" },
  largas: { label: "Más largas", sort: "duration", order: "desc" },
  cortas: { label: "Más cortas", sort: "duration", order: "asc" },
};

/** Todas las sesiones, con su resultado. La búsqueda y los filtros están en la dirección de la página. */
export function ArchivePage() {
  useDocumentTitle("Historial");
  const [params, setParams] = useSearchParams();
  const text = params.get("buscar") ?? "";
  const platform = params.get("plataforma") ?? "";
  const status = params.get("estado") ?? "";
  const orderName = params.get("orden") ?? "recientes";
  const page = Math.max(1, Number.parseInt(params.get("pagina") ?? "1", 10) || 1);
  const { sort, order } = ORDERS[orderName] ?? ORDERS.recientes!;

  const filters = { q: text, platform, status, sort, order, page };
  const sets = useQuery({
    queryKey: ["sets", filters],
    queryFn: () => api.sets(filters),
    placeholderData: keepPreviousData,
    refetchInterval: ({ state }) => (state.data?.items.some((set) => isActive(set.status)) ? 5000 : false),
  });

  function change(name: string, value: string, replace = false) {
    setParams((current) => {
      const next = new URLSearchParams(current);
      if (value) next.set(name, value); else next.delete(name);
      if (name !== "pagina") next.delete("pagina");
      return next;
    }, { replace });
  }

  const hasFilters = Boolean(text || platform || status);
  const pages = sets.data ? Math.ceil(sets.data.total / sets.data.page_size) : 0;

  return (
    <>
      <h1>Historial</h1>
      <search className="filters">
        <SearchField value={text} onChange={(value) => change("buscar", value, true)} />
        <Select label="Plataforma" value={platform} onChange={(value) => change("plataforma", value)}
          options={[["", "Todas"], ...Object.entries(PLATFORM_NAMES)]} />
        <Select label="Estado" value={status} onChange={(value) => change("estado", value)}
          options={[["", "Todos"], ...Object.entries(STATUS_NAMES)]} />
        <Select label="Orden" value={orderName} onChange={(value) => change("orden", value === "recientes" ? "" : value)}
          options={Object.entries(ORDERS).map(([name, { label }]) => [name, label])} />
      </search>

      <ErrorMessage error={sets.error} onRetry={() => void sets.refetch()} />
      <p role="status" className="total">
        {sets.isPending ? "Cargando…" : sets.data && sets.data.total > 0 && count(sets.data.total, "sesión", "sesiones")}
      </p>
      {sets.data && <SetList sets={sets.data.items} heading="h2" />}
      {sets.data?.total === 0 && (hasFilters ? (
        <div className="empty">
          <h2>{text ? `No hay nada con «${text}»` : "Ninguna sesión cumple los filtros"}</h2>
          <button type="button" onClick={() => setParams({})}>Quitar búsqueda y filtros</button>
        </div>
      ) : (
        <div className="empty">
          <h2>Todavía no hay sesiones</h2>
          <p><Link to="/">Pega el enlace de la primera</Link> y aquí quedará guardado su tracklist.</p>
        </div>
      ))}
      {/* Tras borrar, la última página puede haberse quedado sin nada */}
      {sets.data && sets.data.total > 0 && page > pages && (
        <div className="empty">
          <p>Esta página ya no tiene sesiones.</p>
          <button type="button" onClick={() => change("pagina", "")}>Ir a la primera</button>
        </div>
      )}
      {pages > 1 && page <= pages && (
        <nav className="pages" aria-label="Páginas">
          <button type="button" disabled={page === 1} onClick={() => change("pagina", page === 2 ? "" : String(page - 1))}>
            Anterior
          </button>
          <p>Página {page} de {pages}</p>
          <button type="button" disabled={page === pages} onClick={() => change("pagina", String(page + 1))}>Siguiente</button>
        </nav>
      )}
    </>
  );
}

function SearchField({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  const [text, setText] = useState(value);
  const [lastSent, setLastSent] = useState(value);
  const settled = useDebounced(text, 300);

  // Si la dirección cambia por otra vía (volver atrás, quitar filtros), manda ella
  if (value !== lastSent) {
    setLastSent(value);
    setText(value);
  }
  useEffect(() => {
    if (settled === text && settled !== lastSent) {
      setLastSent(settled);
      onChange(settled);
    }
  }, [settled, text, lastSent, onChange]);

  return (
    <div className="field field-search">
      <label htmlFor="buscar">Buscar</label>
      <input id="buscar" type="search" value={text} maxLength={200} placeholder="Sesión, canal, artista o canción"
        onChange={(event) => setText(event.target.value)} />
    </div>
  );
}

interface SelectProps {
  label: string;
  value: string;
  options: [string, string][];
  onChange: (value: string) => void;
}

function Select({ label, value, options, onChange }: SelectProps) {
  return (
    <div className="field">
      <label htmlFor={`filtro-${label}`}>{label}</label>
      <select id={`filtro-${label}`} value={value} onChange={(event) => onChange(event.target.value)}>
        {options.map(([name, text]) => <option key={name} value={name}>{text}</option>)}
      </select>
    </div>
  );
}
