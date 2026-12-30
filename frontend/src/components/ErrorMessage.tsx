import { ApiError } from "../api/client";
import { UpdateHelp } from "./UpdateHelp";

interface Props {
  error: Error | null;
  onRetry?: () => void;
}

/** Motivo de un fallo, que también se lee en voz alta. */
export function ErrorMessage({ error, onRetry }: Props) {
  if (!error) return null;
  return (
    <div role="alert" className="message message-error">
      <p>{error.message}</p>
      {error instanceof ApiError && <UpdateHelp errorCode={error.code} />}
      {onRetry && <button type="button" onClick={onRetry}>Reintentar</button>}
    </div>
  );
}
