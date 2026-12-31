import { useEffect, useRef } from "react";
import { Link, NavLink, Route, Routes, useLocation } from "react-router";

import { useIsOffline } from "./hooks/useHealth";
import { ArchivePage } from "./pages/ArchivePage";
import { HomePage } from "./pages/HomePage";
import { LibraryPage } from "./pages/LibraryPage";
import { NotFoundPage } from "./pages/NotFoundPage";
import { SetPage } from "./pages/SetPage";

export function App() {
  const offline = useIsOffline();
  const main = useRef<HTMLElement>(null);
  const { pathname } = useLocation();
  const previousPath = useRef(pathname);

  // Al cambiar de pantalla, el teclado y el lector siguen desde el contenido nuevo
  useEffect(() => {
    if (previousPath.current === pathname) return;
    previousPath.current = pathname;
    window.scrollTo(0, 0);
    main.current?.focus();
  }, [pathname]);

  return (
    <>
      <a className="skip-link" href="#contenido">Saltar al contenido</a>
      <header className="site-header">
        <Link to="/" className="brand">Tracklist Magician</Link>
        <nav aria-label="Principal">
          <NavLink to="/" end>Analizar</NavLink>
          <NavLink to="/sesiones">Historial</NavLink>
          <NavLink to="/biblioteca">Biblioteca</NavLink>
        </nav>
      </header>
      <div role="status" className="connection">
        {offline && <p>Sin conexión. La aplicación no responde: comprueba que Docker está en marcha.</p>}
      </div>
      <main id="contenido" ref={main} tabIndex={-1}>
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/sesiones" element={<ArchivePage />} />
          <Route path="/sesiones/:id" element={<SetPage />} />
          <Route path="/biblioteca" element={<LibraryPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </main>
    </>
  );
}
