// Owner: M2 (Data & Console)
import { Link, Navigate, Outlet, Route, Routes, useNavigate } from "react-router-dom";
import { getToken, setToken } from "./api/client";
import CaseDetail from "./pages/CaseDetail";
import Inbox from "./pages/Inbox";
import Login from "./pages/Login";
import Metrics from "./pages/Metrics";
import NewComplaint from "./pages/NewComplaint";

function Shell() {
  const navigate = useNavigate();
  if (!getToken()) return <Navigate to="/login" replace />;  // simple guard; the API still enforces auth itself
  return (
    <div className="mx-auto max-w-5xl p-4">
      <nav className="mb-4 flex gap-4 border-b pb-2">
        <Link to="/" className="font-semibold">TriageAssist</Link>
        <Link to="/new">New complaint</Link>
        <Link to="/metrics">Metrics</Link>
        <button className="ml-auto text-sm underline" onClick={() => { setToken(null); navigate("/login"); }}>Sign out</button>
      </nav>
      <Outlet />
    </div>
  );
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<Shell />}>
        <Route path="/" element={<Inbox />} />
        <Route path="/new" element={<NewComplaint />} />
        <Route path="/cases/:id" element={<CaseDetail />} />
        <Route path="/metrics" element={<Metrics />} />
      </Route>
    </Routes>
  );
}
