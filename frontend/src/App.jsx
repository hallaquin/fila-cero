import { NavLink, Route, Routes, useLocation } from "react-router-dom";
import Home from "./pages/Home.jsx";
import RequestTicket from "./pages/RequestTicket.jsx";
import MyTicket from "./pages/MyTicket.jsx";
import FindTicket from "./pages/FindTicket.jsx";
import Operator from "./pages/Operator.jsx";
import Board from "./pages/Board.jsx";
import Manager from "./pages/Manager.jsx";

export default function App() {
  const { pathname } = useLocation();

  // The public screen is shown full-screen on a TV, without navigation.
  if (pathname === "/pantalla") return <Board />;

  return (
    <>
      <header className="topbar">
        <div className="topbar-brand">
          <img src="/logo-gob-mincyt.png" alt="República Bolivariana de Venezuela · Ministerio del Poder Popular para Ciencia y Tecnología" className="gov-logo" />
          <NavLink to="/" className="brand">
            <span className="brand-mark">0</span> Fila Cero
          </NavLink>
        </div>
        <nav>
          <NavLink to="/solicitar">Pedir turno</NavLink>
          <NavLink to="/consultar">Mi turno</NavLink>
        </nav>
      </header>
      <main className="container">
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/solicitar" element={<RequestTicket />} />
          <Route path="/turno/:id" element={<MyTicket />} />
          <Route path="/consultar" element={<FindTicket />} />
          <Route path="/operador" element={<Operator />} />
          <Route path="/encargado" element={<Manager />} />
          <Route path="*" element={<p>Página no encontrada.</p>} />
        </Routes>
      </main>
      <footer className="staff-links">
        <NavLink to="/operador">Operador</NavLink>
        <NavLink to="/pantalla">Pantalla de sala</NavLink>
      </footer>
    </>
  );
}
