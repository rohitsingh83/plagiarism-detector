import { useEffect, useMemo, useRef, useState } from "react";
import { call, ClassFile, ClassPair, ClassResult, count, message, openFiles, slicer, Tile } from "./api";

type Mode = "essays" | "code";

export default function ClassView({ look }: { look: number }) {
  const [mode, setMode] = useState<Mode>("essays");
  const [files, setFiles] = useState<ClassFile[]>([]);
  const [ignore, setIgnore] = useState("");
  const [result, setResult] = useState<ClassResult>();
  const [cut, setCut] = useState(30);
  const [chosen, setChosen] = useState<ClassPair>();
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const pairBox = useRef<HTMLElement>(null);

  async function compare(f = files, kind = mode, skip = ignore) {
    setBusy(true);
    setProblem("");
    try {
      const r = await call<ClassResult>("class", { kind, files: f, ignore: skip });
      setResult(r);
      setCut(kind === "code" ? 60 : 30);
      setChosen(r.pairs[0]);
    } catch (e) { setProblem(message(e)); }
    setBusy(false);
  }
  async function sample(kind: Mode) {
    try {
      const s = await call<{ files: ClassFile[]; ignore: string }>("samples/class/" + kind);
      setMode(kind); setFiles(s.files); setIgnore(s.ignore);
      compare(s.files, kind, s.ignore);
    } catch (e) { setProblem(message(e)); }
  }
  async function add(list: FileList | null) {
    if (!list?.length) return;
    try {
      const got = await openFiles(list);
      const bad = got.filter((f) => f.error).map((f) => f.error);
      const good = got.filter((f) => f.text).map((f) => ({ name: f.name, text: f.text!.slice(0, 50_000) }));
      setProblem(bad.join(" "));
      setResult(undefined);
      setFiles((old) => [...old.filter((o) => !good.some((g) => g.name === o.name)), ...good].slice(0, 60));
    } catch (e) { setProblem(message(e)); }
  }
  function clear() { setFiles([]); setResult(undefined); setChosen(undefined); setIgnore(""); }
  function pick(p: ClassPair) {
    setChosen(p);
    pairBox.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  const shown = result?.pairs.filter((p) => p.score >= cut) ?? [];
  const groups = useMemo(() => (result ? grouped(files.map((f) => f.name), result.tree, cut) : []), [result, cut, files]);

  if (!result) {
    return (
      <div className="setup">
        <section className="card">
          <h2>Compare a whole class</h2>
          <p>Add everyone's work. Each submission is compared with the others, so you can see who shares text with whom.</p>
          <div className="switch" role="group" aria-label="Type of work">
            <button aria-pressed={mode === "essays"} onClick={() => setMode("essays")}>Essays</button>
            <button aria-pressed={mode === "code"} onClick={() => setMode("code")}>Code</button>
          </div>
          <label className="file big">Add files<input type="file" multiple accept={mode === "code" ? ".py,.java,.c,.cpp,.cc,.h,.cs,.js,.ts,.jsx,.tsx,.go" : ".txt,.md,.docx,.pdf"}
            onChange={(e) => { add(e.target.files); e.target.value = ""; }} /></label>
          {files.length > 0 && (
            <ul className="files">{files.map((f) => <li key={f.name}>{f.name}
              <button className="plain" aria-label={`Remove ${f.name}`} onClick={() => setFiles(files.filter((x) => x !== f))}>Remove</button></li>)}</ul>
          )}
          <label className="field">{mode === "code" ? "Starter code (optional)" : "Question paper (optional)"}
            <textarea rows={3} value={ignore} onChange={(e) => setIgnore(e.target.value)} placeholder="Text that everyone is allowed to repeat." />
          </label>
          {problem && <p className="problem" role="alert">{problem}</p>}
          <button className="go" disabled={busy || files.length < 2} onClick={() => compare()}>{busy ? "Comparing" : files.length < 2 ? "Add at least two files" : `Compare ${files.length} files`}</button>
        </section>
        <section>
          <h2>Or open an example</h2>
          <ul className="samples">
            <li><button onClick={() => sample("essays")}><b>12 essays on data compression</b><span>Made-up students. Some copied from each other, two from the same article.</span></button></li>
            <li><button onClick={() => sample("code")}><b>5 Python programs</b><span>One was copied, then every name and the order of the functions were changed.</span></button></li>
          </ul>
        </section>
      </div>
    );
  }

  return (
    <div className="class">
      <section className="card ring-card">
        <div className="row"><h2>{groups.length ? `${count(groups.length, "group")} ${groups.length === 1 ? "shares" : "share"} text` : "No shared text at this level"}</h2>
          <button className="plain" onClick={clear}>Start again</button></div>
        <Ring names={files.map((f) => f.name)} groups={groups} pairs={shown} chosen={chosen} pick={pick} library={result.library} />
        <label className="slide"><span>Show pairs that share at least <b>{cut}%</b></span>
          <input type="range" min={look} max={100} value={cut} onChange={(e) => setCut(+e.target.value)} /></label>
        <p className="soft">Read closely: {result.compared} of {count(result.possible, "possible pair")}, in {result.ms} ms.{result.compared < result.possible && " MinHash and fingerprints ruled out the rest."}</p>
      </section>
      <section className="card">
        <h2>Pairs</h2>
        {shown.length === 0 && <p>Move the slider left to see weaker links.</p>}
        <ul className="pairs">
          {shown.slice(0, 40).map((p) => (
            <li key={p.a + "|" + p.b}><button aria-pressed={p === chosen} onClick={() => pick(p)}><span>{p.a}<br />{p.b}</span><b>{p.score}%</b></button></li>
          ))}
        </ul>
        {Object.keys(result.library).length > 0 && (
          <>
            <h2>Also in the library</h2>
            <ul className="plainlist">{Object.entries(result.library).map(([n, l]) => <li key={n}>{n}: {l.score}% matches {l.title}</li>)}</ul>
            <p className="soft">Two students can match each other because both used the same source.</p>
          </>
        )}
      </section>
      <section className="pair" ref={pairBox}>
        {chosen && shown.includes(chosen) && <Pair key={chosen.a + chosen.b} pair={chosen} files={files} mode={mode} />}
      </section>
    </div>
  );
}

/** Groups at a cut-off: drop the weaker links of the forest and see who is still connected. */
function grouped(names: string[], tree: ClassResult["tree"], cut: number): string[][] {
  const near = new Map<string, string[]>(names.map((n) => [n, []]));
  for (const [a, b, s] of tree) if (s >= cut) { near.get(a)!.push(b); near.get(b)!.push(a); }
  const seen = new Set<string>(), out: string[][] = [];
  for (const n of names) {
    if (seen.has(n)) continue;
    const group = [], stack = [n];
    seen.add(n);
    while (stack.length) {
      const x = stack.pop()!;
      group.push(x);
      for (const y of near.get(x)!) if (!seen.has(y)) { seen.add(y); stack.push(y); }
    }
    if (group.length > 1) out.push(group);
  }
  return out;
}

const W = 640, H = 460, R = 150;
function Ring({ names, groups, pairs, chosen, pick, library }: {
  names: string[]; groups: string[][]; pairs: ClassPair[]; chosen?: ClassPair; pick: (p: ClassPair) => void; library: ClassResult["library"];
}) {
  // Members of a group sit side by side, so the lines rarely cross.
  const order = [...groups.flat(), ...names.filter((n) => !groups.some((g) => g.includes(n)))];
  const at = new Map(order.map((n, i) => {
    const t = (2 * Math.PI * i) / order.length - Math.PI / 2;
    return [n, { x: W / 2 + R * Math.cos(t), y: H / 2 + R * Math.sin(t), t }];
  }));
  const size = order.length > 30 ? 11 : 15;
  return (
    <svg className="ring" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Lines join students who share text. The list of pairs has the same information.">
      {[...pairs].reverse().map((p) => {
        const a = at.get(p.a)!, b = at.get(p.b)!;
        const d = `M${a.x} ${a.y}Q${W / 2 + (a.x + b.x - W) / 6} ${H / 2 + (a.y + b.y - H) / 6} ${b.x} ${b.y}`;
        return (
          <g key={p.a + "|" + p.b} className={p === chosen ? "link on" : "link"} onClick={() => pick(p)}>
            <path d={d} strokeWidth={1.5 + p.score / 14} /><path d={d} className="hit" /><title>{`${p.a} and ${p.b}: ${p.score}%`}</title>
          </g>
        );
      })}
      {order.map((n) => {
        const { x, y, t } = at.get(n)!;
        const right = Math.cos(t) > 0.05, middle = Math.abs(Math.cos(t)) <= 0.05;
        const busy = groups.some((g) => g.includes(n));
        const label = n.replace(/\.\w+$/, "");
        return (
          <g key={n} className={busy ? "who busy" : "who"}>
            <circle cx={x} cy={y} r={6} />
            {library[n] && <circle cx={x} cy={y} r={10.5} className="lib"><title>Also matches {library[n].title}</title></circle>}
            <text x={W / 2 + (R + 18) * Math.cos(t)} y={H / 2 + (R + 18) * Math.sin(t) + (middle ? (Math.sin(t) > 0 ? 12 : -4) : 5)}
              fontSize={size} textAnchor={middle ? "middle" : right ? "start" : "end"}>{label.length > 20 ? label.slice(0, 19) + "…" : label}</text>
          </g>
        );
      })}
    </svg>
  );
}

function Pair({ pair, files, mode }: { pair: ClassPair; files: ClassFile[]; mode: Mode }) {
  const [on, setOn] = useState<number>();
  const text = (n: string) => files.find((f) => f.name === n)!.text;
  return (
    <>
      <div className="pair-head">
        <h2>{pair.a} and {pair.b}</h2>
        <p>{mode === "code"
          ? <>{pair.score}% of the structure is the same{pair.tree != null && <>, and {pair.tree}% of the syntax trees</>}. Names, comments and layout are not counted.</>
          : <>{pair.score}% of {pair.a}'s words match {pair.b}. The longest shared run is {count(pair.longest, "word")}.</>} Click a mark to find it on the other side.</p>
      </div>
      {[true, false].map((left) => (
        <Side key={String(left)} name={left ? pair.a : pair.b} text={text(left ? pair.a : pair.b)} left={left} tiles={pair.matches} on={on} setOn={setOn} code={mode === "code"} />
      ))}
    </>
  );
}

function Side({ name, text, left, tiles, on, setOn, code }: {
  name: string; text: string; left: boolean; tiles: Tile[]; on?: number; setOn: (n: number) => void; code: boolean;
}) {
  const box = useRef<HTMLDivElement>(null);
  const cut = useMemo(() => slicer(text), [text]);
  useEffect(() => {
    const el = box.current!, m = el.querySelector<HTMLElement>(`[data-id="${on}"]`);
    if (m) el.scrollTo({ top: m.offsetTop - el.clientHeight / 3, behavior: "smooth" });
  }, [on]);
  const spans = tiles.map((t) => (left ? { a: t.start, b: t.end, t } : { a: t.s_start, b: t.s_end, t })).sort((x, y) => x.a - y.a);
  let at = 0;
  const out = [];
  for (const { a, b, t } of spans) {
    const from = Math.max(a, at);     // on the source side two copies may share a few words
    if (b <= from) continue;
    out.push(<span key={at + "s"}>{cut(at, from)}</span>,
      <mark key={from} data-id={t.id} role="button" tabIndex={0} aria-pressed={t.id === on} className={`k-${t.kind}${t.id === on ? " on" : ""}`}
        onClick={() => setOn(t.id)} onKeyDown={(e) => { if (e.key === "Enter") setOn(t.id); }}>{cut(from, b)}</mark>);
    at = b;
  }
  out.push(<span key="end">{cut(at)}</span>);
  return <div className="paper"><h3>{name}</h3><div className={code ? "scroll code" : "scroll"} ref={box}>{out}</div></div>;
}
