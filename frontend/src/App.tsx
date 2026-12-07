// Owner: M2 (Data & Console)
import { NavLink, Navigate, Outlet, Route, Routes, useNavigate } from "react-router-dom";
import { getRole, getToken, setToken } from "./api/client";
import CaseDetail from "./pages/CaseDetail";
import Inbox from "./pages/Inbox";
import Login from "./pages/Login";
import Metrics from "./pages/Metrics";
import NewComplaint from "./pages/NewComplaint";

const link = ({ isActive }: { isActive: boolean }) =>
  `rounded-lg px-3 py-1.5 text-sm font-medium ${isActive ? "bg-indigo-600 text-white" : "text-slate-600 hover:bg-slate-200"}`;

function Shell() {
  const navigate = useNavigate();
  if (!getToken()) return <Navigate to="/login" replace />;  // simple guard; the API still enforces auth itself
  return (
    <div>
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center gap-2 px-4 py-3">
          <div className="mr-4 flex items-center gap-2"><div className="grid h-8 w-8 place-items-center rounded-lg bg-indigo-600 font-bold text-white">T</div>
            <div><div className="text-sm font-bold leading-4">TriageAssist</div><div className="text-[10px] text-slate-500">Complaint triage co-pilot</div></div></div>
          <NavLink to="/" end className={link}>Inbox</NavLink>
          <NavLink to="/new" className={link}>New complaint</NavLink>
          <NavLink to="/metrics" className={link}>Metrics & evaluation</NavLink>
          <span className="ml-auto rounded-full bg-slate-100 px-2.5 py-1 text-xs text-slate-600">{getRole() ?? "user"}</span>
          <button className="btn btn-ghost" onClick={() => { setToken(null); navigate("/login"); }}>Sign out</button>
        </div>
      </header>
      <main className="mx-auto max-w-6xl p-4"><Outlet /></main>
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
