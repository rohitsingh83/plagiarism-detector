import { FormEvent, useEffect, useState } from "react";
import { call, count, Doc, Hit, Info, message, openFiles } from "./api";

export default function Library({ info, changed }: { info?: Info; changed: () => void }) {
  const [docs, setDocs] = useState<Doc[]>([]);
  const [phrase, setPhrase] = useState("");
  const [hits, setHits] = useState<{ q: string; list: Hit[] }>();
  const [filter, setFilter] = useState("");
  const [open, setOpen] = useState<Doc & { text: string }>();
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);
  const fail = (e: unknown) => setProblem(message(e));
  const load = () => call<Doc[]>("library").then(setDocs, fail);
  useEffect(() => { load(); }, []);

  async function add(list: FileList | null) {
    if (!list?.length) return;
    setBusy(true);
    const wrong: string[] = [];
    try {
      for (const f of await openFiles(list)) {
        if (f.error) { wrong.push(f.error); continue; }
        await call("index", { title: f.name.replace(/\.\w+$/, ""), text: f.text }).catch((e) => wrong.push(`${f.name}: ${message(e)}`));
      }
    } catch (e) { wrong.push(message(e)); }
    setProblem(wrong.join(" "));
    setBusy(false);
    load(); changed();
  }
  async function find(e: FormEvent) {
    e.preventDefault();
    if (!phrase.trim()) return;
    call<Hit[]>("find?q=" + encodeURIComponent(phrase)).then((list) => { setHits({ q: phrase, list }); setProblem(""); }, fail);
  }
  const remove = (d: Doc) => call("library/" + d.id, undefined, "DELETE").then(() => { setOpen(undefined); load(); changed(); }, fail);
  const list = docs.filter((d) => d.title.toLowerCase().includes(filter.toLowerCase()));

  return (
    <div className="library">
      <section className="card">
        <div className="row"><h2>Library</h2>
          {info && !info.public && <label className="file">{busy ? "Adding" : "Add documents"}<input type="file" multiple disabled={busy} accept=".txt,.md,.docx,.pdf" onChange={(e) => { add(e.target.files); e.target.value = ""; }} /></label>}</div>
        {info && <p className="soft">{count(info.documents, "document")}, {count(info.words, "word")}, {count(info.fingerprints, "fingerprint")}. Essays are only checked against what is here.{info.public && " Nobody can change the library of this public copy, so your essays stay private."}</p>}
        {problem && <p className="problem" role="alert">{problem}</p>}
        <label className="field">Filter by title<input type="search" value={filter} onChange={(e) => setFilter(e.target.value)} /></label>
        <ul className="docs">
          {list.map((d) => (
            <li key={d.id}><button aria-pressed={open?.id === d.id} onClick={() => call<Doc & { text: string }>("library/" + d.id).then((x) => { setOpen(x); setHits(undefined); }, fail)}>{d.title}</button>
              <span className="soft">{d.words.toLocaleString("en-IN")} words</span>
              {d.mine && <button className="plain" onClick={() => remove(d)} aria-label={`Remove ${d.title}`}>Remove</button>}</li>
          ))}
        </ul>
      </section>
      <section className="card">
        <form className="find" onSubmit={find}>
          <label className="field">Find a phrase in every document<input type="search" value={phrase} onChange={(e) => setPhrase(e.target.value)} placeholder="converts sunlight into" /></label>
          <button className="go">Find</button>
        </form>
        {hits && (
          <>
            <h2>{hits.list.length ? count(hits.list.length, "place") : "Not found"} for “{hits.q}”{hits.list.length === 50 && ", first 50"}</h2>
            <ul className="hits">{hits.list.map((h, i) => <li key={i}><b>{h.title}</b><p>… {h.before}<mark className="k-reworded">{h.hit}</mark>{h.after} …</p></li>)}</ul>
          </>
        )}
        {!hits && open && (
          <article className="reading" lang={open.lang}><h2>{open.title}</h2>
            {open.source.startsWith("http") && <p><a href={open.source} target="_blank" rel="noreferrer">Original page</a></p>}
            {open.text.split(/\n\s*\n/).map((p, i) => <p key={i}>{p}</p>)}</article>
        )}
        {!hits && !open && <p className="soft">Choose a document to read it, or search for a phrase. Capitals and punctuation do not matter.</p>}
      </section>
    </div>
  );
}
