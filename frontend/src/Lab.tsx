import { useEffect, useMemo, useState } from "react";
import { call, message, SearchRuns, Step, Winnowed } from "./api";

export default function Lab() {
  return <div className="lab"><SearchRace /><Winnow /><Buckets /></div>;
}

const NAMES = {
  naive: ["Naive", "Tries every position and starts again after each miss."],
  kmp: ["KMP", "After a miss, slides the pattern using what it already matched. It never goes back in the text."],
  rabin_karp: ["Rabin-Karp", "Compares one number per window, and letters only when the numbers agree."],
  horspool: ["Horspool", "Starts from the right end of the pattern, so it can jump far."],
} as const;
const PRESETS = [
  ["usne nakal ki, nakal nakal nakalchi pakda gaya", "nakal nakalchi"], ["aaaaaaaaaaaaaaaaaaaaaaab", "aaaab"], ["ababcababdababcababcabab", "ababcabab"],
];

function SearchRace() {
  const [text, setText] = useState(PRESETS[0][0]);
  const [pattern, setPattern] = useState(PRESETS[0][1]);
  const [data, setData] = useState<{ text: string; pattern: string } & SearchRuns>();
  const [at, setAt] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [problem, setProblem] = useState("");
  useEffect(() => {
    if (!text || !pattern) return;
    let live = true;
    const t = setTimeout(() => call<SearchRuns>("lab/search", { text, pattern }).then(
      (r) => { if (live) { setData({ text, pattern, ...r }); setAt(0); setProblem(""); } },
      (e) => { if (live) { setProblem(message(e)); setPlaying(false); } }), 200);
    return () => { live = false; clearTimeout(t); };
  }, [text, pattern]);
  const longest = data ? Math.max(...Object.values(data.runs).map((r) => r.length)) : 0;
  useEffect(() => {
    if (!playing) return;
    if (at >= longest) return setPlaying(false);
    const t = setTimeout(() => setAt(at + 1), 170);
    return () => clearTimeout(t);
  }, [playing, at, longest]);

  return (
    <section className="card wide">
      <h2>Four ways to find a phrase</h2>
      <p>Each takes one step at a time on the same text. Fewer steps is better.</p>
      <div className="labform">
        <label className="field">Text<input value={text} maxLength={60} onChange={(e) => setText(e.target.value)} /></label>
        <label className="field">Phrase<input value={pattern} maxLength={20} onChange={(e) => setPattern(e.target.value)} /></label>
        <div className="presets">{["Hinglish", "Worst case for naive", "Repeating pattern"].map((n, i) => (
          <button key={n} className="plain" onClick={() => { setText(PRESETS[i][0]); setPattern(PRESETS[i][1]); }}>{n}</button>))}</div>
      </div>
      {problem && <p className="problem" role="alert">{problem}</p>}
      {data && (
        <>
          <div className="player">
            <button className="go" onClick={() => { if (at >= longest) setAt(0); setPlaying(!playing); }}>{playing ? "Pause" : at >= longest ? "Play again" : "Play"}</button>
            <button className="step" aria-label="One step back" disabled={at === 0} onClick={() => { setPlaying(false); setAt(at - 1); }}>‹</button>
            <button className="step" aria-label="One step forward" disabled={at >= longest} onClick={() => { setPlaying(false); setAt(at + 1); }}>›</button>
            <input type="range" min={0} max={longest} value={at} aria-label="Step" onChange={(e) => { setPlaying(false); setAt(+e.target.value); }} />
            <span className="num">Step {at} of {longest}</span>
          </div>
          <div className="race">
            {(Object.keys(NAMES) as (keyof typeof NAMES)[]).map((k) => (
              <Runner key={k} name={NAMES[k][0]} about={NAMES[k][1]} steps={data.runs[k]} at={at} text={data.text} pattern={data.pattern}
                table={k === "kmp" ? data.table : undefined} />
            ))}
          </div>
        </>
      )}
    </section>
  );
}

function Runner({ name, about, steps, at, text, pattern, table }: {
  name: string; about: string; steps: Step[]; at: number; text: string; pattern: string; table?: number[];
}) {
  const done = at >= steps.length;
  const now = Math.min(at, steps.length) - 1;
  const [shift, j, kind] = now >= 0 ? steps[now] : [0, null, "hash" as const];
  const found = new Set(steps.slice(0, now + 1).filter((s) => s[2] === "found").map((s) => s[0]));
  const inFound = (i: number) => [...found].some((s) => i >= s && i < s + pattern.length);
  // Letters of the pattern already matched at this position.
  const good = new Set<number>();
  for (let i = now; i >= 0 && steps[i][0] === shift; i--) if (steps[i][2] === "same") good.add(steps[i][1]!);
  if (table && j !== null) for (let i = 0; i < j; i++) good.add(i);     // KMP remembers these without looking again
  const look = j === null ? -1 : shift + j;
  return (
    <div className="runner">
      <div className="runner-head"><h3>{name}</h3><b className="num">{done ? `${steps.length} steps` : `Step ${now + 1}`}</b><span className="soft">{about}</span></div>
      <div className="strip" tabIndex={0} role="group" aria-label={`${name} at step ${now + 1}`}>
        <div className="cells">{[...text].map((c, i) => <i key={i} className={(inFound(i) ? "found " : "") + (i === look ? "look" : "")}>{c}</i>)}</div>
        <div className="cells" style={{ marginLeft: `calc(${shift} * var(--cell))` }}>
          {[...pattern].map((c, i) => <i key={i} className={i === j && kind === "different" ? "bad" : good.has(i) || kind === "found" ? "good" : kind === "hash" && now >= 0 ? "dim" : kind === "hash-hit" ? "hashhit" : ""}>{c}</i>)}
        </div>
        {table && <div className="cells table" style={{ marginLeft: `calc(${shift} * var(--cell))` }}>{table.map((n, i) => <i key={i}>{n}</i>)}</div>}
      </div>
      <p className="soft say">{now < 0 ? (table ? "The small numbers say where to continue after a miss." : "Ready.")
        : kind === "found" ? "Found."
        : kind === "hash" ? "The numbers differ, so move on."
        : kind === "hash-hit" ? "The numbers agree. Check the letters."
        : kind === "same" ? "Same letter." : name === "Rabin-Karp" ? "A false alarm: equal numbers, different letters." : "Different letter."}</p>
    </div>
  );
}

function Winnow() {
  const [text, setText] = useState("Compression reduces bits by identifying and eliminating statistical redundancy in the file");
  const [k, setK] = useState(3);
  const [t, setT] = useState(6);
  const [data, setData] = useState<Winnowed>();
  const [win, setWin] = useState(0);
  useEffect(() => {
    if (!text.trim()) return;
    let live = true;
    const timer = setTimeout(() => call<Winnowed>("lab/winnow", { text, k, t: Math.max(k, t) }).then((r) => { if (live) { setData(r); setWin(0); } }, () => {}), 200);
    return () => { live = false; clearTimeout(timer); };
  }, [text, k, t]);
  const kept = new Set(data?.kept);
  const last = data ? Math.max(0, data.hashes.length - data.window) : 0;
  return (
    <section className="card">
      <h2>Winnowing: keep a few fingerprints</h2>
      <p>Every run of {k} words becomes a number. In each window only the smallest is kept, and yet two texts that share {Math.max(k, t)} words in a row always share a fingerprint.</p>
      <label className="field">Text<textarea rows={2} maxLength={300} value={text} onChange={(e) => setText(e.target.value)} /></label>
      <div className="two">
        <label className="slide"><span>Words in a run <b>{k}</b></span><input type="range" min={1} max={6} value={k} onChange={(e) => setK(+e.target.value)} /></label>
        <label className="slide"><span>Guaranteed match <b>{Math.max(k, t)} words</b></span><input type="range" min={1} max={12} value={t} onChange={(e) => setT(+e.target.value)} /></label>
      </div>
      {data && data.hashes.length === 0 && <p>Write at least {k} words.</p>}
      {data && data.hashes.length > 0 && (
        <>
          <label className="slide"><span>Window <b>{win + 1} of {last + 1}</b></span><input type="range" min={0} max={last} value={win} onChange={(e) => setWin(+e.target.value)} /></label>
          <ol className="grams">
            {data.hashes.map((h, i) => <li key={i} className={(kept.has(i) ? "kept " : "") + (i >= win && i < win + data.window ? "in" : "")}><span>{data.shingles[i]}</span><b className="num">{h}</b></li>)}
          </ol>
          <p className="soft">{kept.size} of {data.hashes.length} kept. The shaded rows are the current window.</p>
        </>
      )}
    </section>
  );
}

function Buckets() {
  const [bands, setBands] = useState(20);
  const [rows, setRows] = useState(5);
  const [curve, setCurve] = useState<number[]>();
  const [hover, setHover] = useState<number>();
  useEffect(() => {
    let live = true;
    call<number[]>(`lab/lsh?bands=${bands}&rows=${rows}`).then((c) => { if (live) setCurve(c); }, () => {});
    return () => { live = false; };
  }, [bands, rows]);
  const W = 440, H = 250, L = 44, B = 40, T = 12;
  const x = (i: number) => L + (i / 50) * (W - L - 12), y = (v: number) => T + (1 - v) * (H - T - B);
  const half = useMemo(() => curve?.findIndex((v) => v >= 0.5), [curve]);
  const i = hover ?? half ?? 0;
  return (
    <section className="card">
      <h2>LSH: which pairs are worth comparing?</h2>
      <p>A signature of {bands * rows} numbers is cut into {bands} bands. Two documents are compared only if a whole band is equal.</p>
      <div className="two">
        <label className="slide"><span>Bands <b>{bands}</b></span><input type="range" min={1} max={50} value={bands} onChange={(e) => setBands(+e.target.value)} /></label>
        <label className="slide"><span>Numbers in a band <b>{rows}</b></span><input type="range" min={1} max={12} value={rows} onChange={(e) => setRows(+e.target.value)} /></label>
      </div>
      {curve && (
        <svg className="chart" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Half of the pairs with ${2 * (half ?? 0)}% similarity are compared.`}
          onPointerMove={(e) => { const r = e.currentTarget.getBoundingClientRect(); setHover(Math.max(0, Math.min(50, Math.round((((e.clientX - r.left) / r.width) * W - L) / (W - L - 12) * 50)))); }}
          onPointerLeave={() => setHover(undefined)}>
          {[0, 0.5, 1].map((v) => <g key={v}><line x1={L} x2={W - 12} y1={y(v)} y2={y(v)} className="grid" /><text x={L - 6} y={y(v) + 5} textAnchor="end">{v * 100}%</text></g>)}
          {[0, 25, 50].map((v) => <text key={v} x={x(v)} y={H - B + 18} textAnchor={v === 50 ? "end" : "middle"}>{v * 2}%</text>)}
          <text x={(L + W) / 2} y={H - 4} textAnchor="middle">Similarity of the two documents</text>
          <path d={"M" + curve.map((v, n) => `${x(n)} ${y(v)}`).join("L")} className="line" />
          <line x1={x(i)} x2={x(i)} y1={T} y2={H - B} className="cross" /><circle cx={x(i)} cy={y(curve[i])} r={5} className="dot" />
        </svg>
      )}
      {curve && <p>At {i * 2}% similarity, {(100 * curve[i]).toFixed(curve[i] > 0.01 && curve[i] < 0.99 ? 0 : 1)}% of pairs are compared.</p>}
    </section>
  );
}
