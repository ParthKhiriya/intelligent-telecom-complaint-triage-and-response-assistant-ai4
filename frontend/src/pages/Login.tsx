// Owner: M2 (Data & Console)
import { FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ApiError, login, setRole, setToken } from "../api/client";

export default function Login() {
  const [email, setEmail] = useState("agent@demo.local");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      const r = await login(email, password);
      setToken(r.access_token); setRole(r.role);
      navigate("/");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Cannot reach the server. Is the backend running?");
    }
  }

  return (
    <div className="grid min-h-screen place-items-center bg-gradient-to-br from-indigo-50 via-slate-100 to-slate-200 p-4">
      <form onSubmit={submit} className="card w-full max-w-sm space-y-4 p-7">
        <div className="flex items-center gap-3"><div className="grid h-10 w-10 place-items-center rounded-xl bg-indigo-600 text-lg font-bold text-white">T</div>
          <div><h1 className="text-lg font-bold leading-5">TriageAssist</h1><p className="text-xs text-slate-500">Telecom complaint triage and response assistant</p></div></div>
        <div><div className="label mb-1">Email</div><input className="input" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></div>
        <div><div className="label mb-1">Password</div><input className="input" type="password" minLength={8} required value={password} onChange={(e) => setPassword(e.target.value)} /></div>
        {error && <p role="alert" className="rounded-lg bg-red-50 p-2 text-sm text-red-700">{error}</p>}
        <button className="btn btn-primary w-full py-2">Sign in</button>
        <p className="text-center text-[11px] text-slate-400">agent@demo.local (agent) or lead@demo.local (supervisor)</p>
      </form>
    </div>
  );
}
