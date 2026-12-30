import { Link } from "react-router";

import { useDocumentTitle } from "../hooks/useDocumentTitle";

export function NotFoundPage({ message = "Esta página no existe" }: { message?: string }) {
  useDocumentTitle(message);
  return (
    <div className="empty">
      <h1>{message}</h1>
      <p><Link to="/sesiones">Ver todas las sesiones</Link></p>
    </div>
  );
}
