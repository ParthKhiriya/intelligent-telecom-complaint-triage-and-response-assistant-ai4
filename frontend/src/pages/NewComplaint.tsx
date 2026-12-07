// Owner: M2 (Data & Console)
import { FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ApiError, createComplaint } from "../api/client";

export default function NewComplaint() {
  const [text, setText] = useState("");
  const [service, setService] = useState("mobile_data");
  const [location, setLocation] = useState("");
  const [customerRef, setCustomerRef] = useState("");
  const [errors, setErrors] = useState<string[]>([]);
  const navigate = useNavigate();

  async function submit(e: FormEvent) {
    e.preventDefault();
    setErrors([]);
    try {
      const created = await createComplaint({ text, channel: "web", service, location: location || undefined,
                                              customer_ref: customerRef || undefined });
      navigate(`/cases/${created.id}`);  // show the triaged case straight away: that is the demo moment
    } catch (err) {
      if (err instanceof ApiError) {
        // Show the field-level reasons from the standard error shape, not just a generic message.
        setErrors(err.body.details.length ? err.body.details.map((d) => `${d.field ?? ""} ${d.issue}`) : [err.message]);
      } else setErrors(["Cannot reach the server."]);
    }
  }

  return (
    <form onSubmit={submit} className="max-w-xl space-y-3 rounded bg-white p-6 shadow">
      <h1 className="text-lg font-semibold">New complaint</h1>
      <textarea className="h-32 w-full rounded border p-2" placeholder="Describe the problem (10 to 2000 characters)"
        minLength={10} maxLength={2000} required value={text} onChange={(e) => setText(e.target.value)} />
      <select className="w-full rounded border p-2" value={service} onChange={(e) => setService(e.target.value)}>
        {["mobile_data", "voice", "sms", "broadband", "prepaid", "postpaid", "other"].map((s) => <option key={s}>{s}</option>)}
      </select>
      <input className="w-full rounded border p-2" placeholder="Location, e.g. Sardarpura, Jodhpur" value={location} onChange={(e) => setLocation(e.target.value)} />
      <input className="w-full rounded border p-2" placeholder="Customer ID, e.g. CUST-12345 (same ID twice = repeat complaint)" value={customerRef} onChange={(e) => setCustomerRef(e.target.value)} />
      {errors.length > 0 && <ul role="alert" className="text-sm text-red-700">{errors.map((m) => <li key={m}>{m}</li>)}</ul>}
      <button className="rounded bg-slate-900 px-4 py-2 text-white">Submit</button>
    </form>
  );
}
