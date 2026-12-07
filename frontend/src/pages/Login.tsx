// Owner: M2 (Data & Console)
import { FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ApiError, login, setToken } from "../api/client";

export default function Login() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      setToken((await login(email, password)).access_token);
      navigate("/");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Cannot reach the server.");
    }
  }

  return (
    <form onSubmit={submit} className="mx-auto mt-24 w-80 space-y-3 rounded-lg bg-white p-6 shadow">
      <h1 className="text-xl font-semibold">TriageAssist login</h1>
      <input className="w-full rounded border p-2" placeholder="Email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
      <input className="w-full rounded border p-2" placeholder="Password" type="password" minLength={8} required value={password} onChange={(e) => setPassword(e.target.value)} />
      {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
      <button className="w-full rounded bg-slate-900 p-2 text-white">Sign in</button>
    </form>
  );
}
