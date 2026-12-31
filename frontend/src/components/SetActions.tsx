import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router";

import { api } from "../api/client";
import type { AnalysisChoice, SetDetail } from "../api/types";
import { count } from "../format";
import { AnalysisOptions, LibraryNotice } from "./AnalysisOptions";
import { Dialog } from "./Dialog";
import { ErrorMessage } from "./ErrorMessage";

/** Copiar, exportar, volver a analizar y borrar. */
export function SetActions({ set, busy }: { set: SetDetail; busy: boolean }) {
  const [open, setOpen] = useState<"export" | "analyze" | "delete" | null>(null);
  const copy = useMutation({ mutationFn: () => copyText(api.tracklistText(set.id)) });
  const close = () => setOpen(null);

  return (
    <>
      <div className="actions">
        {set.track_count > 0 && (
          <>
            <button type="button" onClick={() => copy.mutate()}>Copiar tracklist</button>
            <button type="button" onClick={() => setOpen("export")}>Exportar</button>
          </>
        )}
        {!busy && set.analysis && <button type="button" onClick={() => setOpen("analyze")}>Volver a analizar</button>}
        {!busy && <button type="button" onClick={() => setOpen("delete")}>Borrar sesión</button>}
        <p role="status" className="copied">{copy.isSuccess && "Tracklist copiado"}</p>
      </div>
      <ErrorMessage error={copy.error} />
      {open === "export" && <ExportDialog set={set} onClose={close} />}
      {open === "analyze" && <AnalyzeDialog set={set} onClose={close} />}
      {open === "delete" && <DeleteDialog set={set} onClose={close} />}
    </>
  );
}

async function copyText(text: Promise<string>): Promise<void> {
  try {
    // Safari solo deja copiar durante el clic: hay que darle la promesa, no esperar al texto
    const blob = text.then((value) => new Blob([value], { type: "text/plain" }));
    await navigator.clipboard.write([new ClipboardItem({ "text/plain": blob })]);
  } catch {
    await text;   // si lo que ha fallado es la aplicación, este error lo explica mejor
    throw new Error("El navegador no ha permitido copiar. Puedes exportar el tracklist como texto");
  }
}

function ExportDialog({ set, onClose }: { set: SetDetail; onClose: () => void }) {
  const [includeDoubtful, setIncludeDoubtful] = useState(true);
  const doubtful = set.entries.filter((entry) => entry.confidence === "doubtful").length;
  const songs = set.track_count - (includeDoubtful ? 0 : doubtful);

  return (
    <Dialog title="Exportar tracklist" onClose={onClose}>
      {doubtful > 0 && (
        <label className="choice">
          <input type="checkbox" checked={includeDoubtful} onChange={(event) => setIncludeDoubtful(event.target.checked)} />
          Incluir {count(doubtful, "canción dudosa", "canciones dudosas")}
        </label>
      )}
      {songs === 0 ? (
        <p className="message">Todas las canciones son dudosas. Inclúyelas o confirma alguna antes de exportar.</p>
      ) : (
        <ul className="formats">
          <li>
            <a href={api.exportUrl(set.id, "xlsx", includeDoubtful)} download>Excel</a>
            <small>Para fake-music-hunter o una hoja de cálculo</small>
          </li>
          <li>
            <a href={api.exportUrl(set.id, "csv", includeDoubtful)} download>CSV</a>
            <small>Los mismos datos, sin formato</small>
          </li>
          <li>
            <a href={api.exportUrl(set.id, "txt", includeDoubtful)} download>Texto</a>
            <small>Una línea por canción, con su minuto</small>
          </li>
        </ul>
      )}
      <div className="actions"><button type="button" onClick={onClose}>Cerrar</button></div>
    </Dialog>
  );
}

function AnalyzeDialog({ set, onClose }: { set: SetDetail; onClose: () => void }) {
  const queryClient = useQueryClient();
  const engines = useQuery({ queryKey: ["engines"], queryFn: api.engines });
  const [choice, setChoice] = useState<AnalysisChoice>(
    { engine: set.analysis!.engine, precision: set.analysis!.precision });
  const analyze = useMutation({
    mutationFn: () => api.analyzeAgain(set.id, choice, set.has_edits),
    onSuccess: async () => { await queryClient.invalidateQueries({ queryKey: ["set", set.id] }); onClose(); },
  });

  return (
    <Dialog title="Volver a analizar" onClose={onClose}>
      {set.has_edits ? (
        <p className="message message-warning">
          Has corregido este tracklist. Cuando el nuevo análisis termine, tus correcciones se perderán.
        </p>
      ) : set.analysis!.is_complete ? (
        <p>El tracklist actual se conserva hasta que el nuevo análisis termine bien.</p>
      ) : (
        <p>
          Con el mismo motor y la misma precisión, el análisis continúa donde se quedó. Con otros empieza de nuevo, y el
          tracklist actual se conserva hasta que llegue igual de lejos.
        </p>
      )}
      <LibraryNotice />
      {engines.data && <AnalysisOptions engines={engines.data} choice={choice} onChange={setChoice} />}
      <ErrorMessage error={analyze.error ?? engines.error} />
      <div className="actions">
        <button type="button" onClick={onClose} autoFocus>Cancelar</button>
        <button type="button" className={set.has_edits ? "danger" : "primary"} disabled={analyze.isPending || !engines.data}
          onClick={() => analyze.mutate()}>
          {set.has_edits ? "Volver a analizar y perder correcciones" : "Volver a analizar"}
        </button>
      </div>
    </Dialog>
  );
}

function DeleteDialog({ set, onClose }: { set: SetDetail; onClose: () => void }) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const remove = useMutation({
    mutationFn: () => api.deleteSet(set.id),
    onSuccess: async () => {
      await navigate("/sesiones");
      queryClient.removeQueries({ queryKey: ["set", set.id] });
      await queryClient.invalidateQueries({ queryKey: ["sets"] });
    },
  });

  return (
    <Dialog title="Borrar sesión" onClose={onClose}>
      <p>Se borrarán «{set.title}», su tracklist y tus correcciones. No se puede deshacer.</p>
      <ErrorMessage error={remove.error} />
      <div className="actions">
        <button type="button" onClick={onClose} autoFocus>Cancelar</button>
        <button type="button" className="danger" disabled={remove.isPending} onClick={() => remove.mutate()}>
          Borrar sesión
        </button>
      </div>
    </Dialog>
  );
}
