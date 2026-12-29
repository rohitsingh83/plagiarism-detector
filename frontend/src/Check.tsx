import { useLayoutEffect, useMemo, useRef, useState } from "react";
import { call, count, Info, Kind, KINDS, Match, message, openFiles, Result, slicer } from "./api";

export default function Check({ info }: { info?: Info }) {
  const [text, setText] = useState("");
  const [ignore, setIgnore] = useState("");
  const [result, setResult] = useState<Result>();
  const [chosen, setChosen] = useState<number>();
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const [notes, setNotes] = useState<string[]>([]);
  const panel = useRef<HTMLElement>(null);

  async function check(t = text, skip = ignore) {
    setBusy(true);
    setProblem("");
    try {
      const r = await call<Result>("analyze", { text: t, ignore: skip });
      setResult(r);
      setChosen(r.matches[0]?.id);
    } catch (e) { setProblem(message(e)); }
    setBusy(false);
  }
  async function sample(id: string) {
    try {
      const { text: t } = await call<{ text: string }>("samples/check/" + id);
      setText(t); setNotes([]); setIgnore("");
      check(t, "");
    } catch (e) { setProblem(message(e)); }
  }
  async function open(files: FileList | null) {
    if (!files?.length) return;
    setProblem("");
    try {
      const [f] = await openFiles([files[0]]);
      if (f.error) return setProblem(f.error);
      setText(f.text!); setNotes(f.notes ?? []); setResult(undefined);
      check(f.text!);
    } catch (e) { setProblem(message(e)); }
  }
  function pick(id: number) {
    setChosen(id);
    if (matchMedia("(max-width: 1000px)").matches) panel.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }
  const match = result?.matches.find((m) => m.id === chosen);

  return (
    <div className="check">
      <section className="sheet" aria-label="Answer sheet" onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => { e.preventDefault(); open(e.dataTransfer.files); }}>
        <div className="sheet-head">
          <div className="tools">
            {result
              ? <button className="go" onClick={() => setResult(undefined)}>Edit text</button>
              : <button className="go" disabled={busy || !text.trim()} onClick={() => check()}>{busy ? "Checking" : "Check this text"}</button>}
            <label className="file">Open a file<input type="file" accept=".txt,.md,.docx,.pdf" onChange={(e) => { open(e.target.files); e.target.value = ""; }} /></label>
            {result && <button className="plain noprint" onClick={() => print()}>Print report</button>}
          </div>
          {result && <Grade result={result} />}
        </div>
        {problem && <p className="problem" role="alert">{problem}</p>}
        {result
          ? <Marked text={text} result={result} chosen={chosen} pick={pick} />
          : <textarea className="ruled" value={text} onChange={(e) => setText(e.target.value)} spellCheck={false}
              aria-label="Text to check" placeholder="Paste an essay here, or drop a Word, PDF or text file." />}
      </section>

      <aside className="side" ref={panel}>
        {!result && (
          <>
            <h2>Try one of these</h2>
            <ul className="samples">
              {info?.samples.map((s) => (
                <li key={s.id}><button onClick={() => sample(s.id)}><b>{s.title}</b><span>{s.about}</span></button></li>
              ))}
            </ul>
            <label className="field">Question paper (optional)
              <textarea rows={3} value={ignore} onChange={(e) => setIgnore(e.target.value)} placeholder="Sentences pasted here will not count as copied." />
            </label>
            {info && <p className="soft">Your text is compared with {count(info.documents, "document")} in the library, {count(info.words, "word")} in all.</p>}
          </>
        )}
        {result && <Summary result={result} notes={notes} />}
        {result && match && <Compare text={text} match={match} title={result.sources.find((s) => s.id === match.source)!.title}
          at={result.matches.indexOf(match)} total={result.matches.length}
          move={(d) => setChosen(result.matches[(result.matches.indexOf(match) + d + result.matches.length) % result.matches.length].id)} />}
        {result && result.sources.length > 0 && <Sources result={result} />}
      </aside>
      {result && <PrintList text={text} result={result} />}
    </div>
  );
}

/** The mark a teacher would circle at the top of the page. */
function Grade({ result }: { result: Result }) {
  const verdict = { clear: "Looks original", look: "Look closer", serious: "Heavy copying" }[result.level];
  return (
    <div className="grade">
      <span className="grade-ring">
        <svg viewBox="0 0 120 80" aria-hidden="true"><path pathLength="1" d="M88 12C60 2 18 10 9 34 1 58 34 76 66 73c30-3 48-20 45-39C108 14 76 4 46 10" /></svg>
        <b>{result.score}%</b>
      </span>
      <span>{verdict}</span>
    </div>
  );
}

type Piece = { a: number; b: number; match?: Match; ignored?: boolean };
const NOTE: Record<Kind, string> = { copied: "word for word", edited: "edited", reworded: "reworded", quoted: "who said this?", cited: "credited, fine" };

function Marked({ text, result, chosen, pick }: { text: string; result: Result; chosen?: number; pick: (id: number) => void }) {
  const box = useRef<HTMLDivElement>(null);
  const cut = useMemo(() => slicer(text), [text]);
  const pieces = useMemo(() => {
    const out: Piece[] = [];
    const spans = [...result.matches.map((m) => ({ a: m.start, b: m.end, match: m })),
      ...result.ignored.map(([a, b]) => ({ a, b, ignored: true }))].sort((x, y) => x.a - y.a);
    let at = 0;
    for (const s of spans as Piece[]) {
      if (s.a < at) continue;
      if (s.a > at) out.push({ a: at, b: s.a });
      out.push(s);
      at = s.b;
    }
    out.push({ a: at, b: Infinity });
    return out;
  }, [result]);

  // Put each margin note beside its line, and push it down when the one above needs the room.
  useLayoutEffect(() => {
    const el = box.current!;
    const place = () => {
      if (!el.offsetParent) return;      // another page is open
      let free = 0;
      for (const note of el.querySelectorAll<HTMLElement>(".pen")) {
        const mark = el.querySelector<HTMLElement>(`[data-id="${note.dataset.for}"]`)!;
        const top = Math.max(free, mark.getClientRects()[0].top - el.getBoundingClientRect().top - 2);
        note.style.top = top + "px";
        free = top + note.offsetHeight + 2;
      }
    };
    place();
    const watch = new ResizeObserver(place);
    watch.observe(el);
    document.fonts.ready.then(place);
    return () => watch.disconnect();
  }, [pieces]);

  const tricks = [...(result.tricks.invisible ?? []), ...(result.tricks.lookalike ?? [])];
  return (
    <div className="ruled marked" ref={box}>
      {pieces.map((p) => p.match
        ? <mark key={p.a} data-id={p.match.id} className={`k-${p.match.kind}${p.match.id === chosen ? " on" : ""}`} role="button" tabIndex={0}
            aria-pressed={p.match.id === chosen} onClick={() => pick(p.match!.id)}
            onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(p.match!.id); } }}>
            <Tricky cut={cut} a={p.a} b={p.b} ranges={tricks} />
          </mark>
        : p.ignored ? <span key={p.a} className="skipped" title="From the question paper, not counted">{cut(p.a, p.b)}</span>
        : <span key={p.a}><Tricky cut={cut} a={p.a} b={p.b} ranges={tricks} /></span>)}
      {result.matches.map((m) => (
        <button key={m.id} className="pen" data-for={m.id} tabIndex={-1} aria-hidden="true" onClick={() => pick(m.id)}>{NOTE[m.kind]}</button>
      ))}
    </div>
  );
}

function Tricky({ cut, a, b, ranges }: { cut: (a: number, b?: number) => string; a: number; b: number; ranges: [number, number][] }) {
  const inside = ranges.filter(([x, y]) => x >= a && y <= b).sort((x, y) => x[0] - y[0]);
  if (!inside.length) return cut(a, b);
  let at = a;
  return (
    <>
      {inside.map(([x, y]) => {
        const before = cut(at, x);
        at = y;
        return <span key={x}>{before}<span className="trick" title="A letter in this word was swapped or hidden">{cut(x, y)}</span></span>;
      })}
      {cut(at, b)}
    </>
  );
}

const ORDER: Kind[] = ["copied", "edited", "reworded", "quoted", "cited"];

function Summary({ result, notes }: { result: Result; notes: string[] }) {
  const { words, total, tricks } = result;
  const used = ORDER.reduce((n, k) => n + (words[k] ?? 0), 0);
  const swapped = tricks.lookalike?.length ?? 0, hidden = tricks.invisible?.length ?? 0;
  return (
    <section>
      <h2>{used ? `${count(used, "word")} of ${total.toLocaleString("en-IN")} match a source` : "No match in the library"}</h2>
      {used > 0 && (
        <>
          <div className="bar" aria-hidden="true">
            {ORDER.map((k) => words[k] ? <i key={k} className={"b-" + k} style={{ flexGrow: words[k] }} /> : null)}
            <i className="b-own" style={{ flexGrow: Math.max(0, total - used) }} />
          </div>
          <ul className="legend">
            {ORDER.map((k) => words[k] ? <li key={k}><i className={"b-" + k} />{KINDS[k]} <b>{words[k]}</b></li> : null)}
            <li><i className="b-own" />Own words <b>{Math.max(0, total - used)}</b></li>
          </ul>
        </>
      )}
      {!used && <p className="soft">This only means that the library has no source for it. Text copied from somewhere else will not show up.</p>}
      {swapped + hidden > 0 && (
        <p className="warn"><b>Someone tried to hide a copy.</b> {swapped > 0 && `${count(swapped, "word")} with look-alike letters from another alphabet. `}
          {hidden > 0 && `${count(hidden, "word")} with invisible characters. `}They are ringed on the sheet.</p>
      )}
      {notes.map((n) => <p className="warn" key={n}>{n}</p>)}
    </section>
  );
}

function Compare({ text, match: m, title, at, total, move }: {
  text: string; match: Match; title: string; at: number; total: number; move: (d: number) => void;
}) {
  const mine = useMemo(() => slicer(text), [text]);
  const theirs = useMemo(() => slicer(m.passage), [m]);
  const off = m.passage_at;
  const synonyms = m.pairs.some((p) => p[4] === "synonym");
  return (
    <section className={"compare c-" + m.kind} aria-live="polite">
      <div className="compare-head">
        <h2><i className={"b-" + m.kind} />{KINDS[m.kind]}</h2>
        {total > 1 && <span className="pager noprint"><button aria-label="Previous match" onClick={() => move(-1)}>‹</button>{at + 1} of {total}<button aria-label="Next match" onClick={() => move(1)}>›</button></span>}
      </div>
      {m.note && <p>{m.note}.</p>}
      <h3>This essay</h3>
      <blockquote><Lined cut={mine} a={m.start} b={m.end} pairs={m.pairs.map((p) => [p[0], p[1], p[4]])} /></blockquote>
      <h3>{title}</h3>
      <blockquote>
        <span className="around">{off > 0 && "… "}{theirs(0, m.s_start - off)}</span>
        <Lined cut={(a, b) => theirs(a - off, b === undefined ? b : b - off)} a={m.s_start} b={m.s_end} pairs={m.pairs.map((p) => [p[2], p[3], p[4]])} />
        <span className="around">{theirs(m.s_end - off)} …</span>
      </blockquote>
      <p className="soft">Bold words are the same in both.{synonyms && " Words with a dotted line have the same meaning."} Grey words differ.</p>
    </section>
  );
}

function Lined({ cut, a, b, pairs }: { cut: (a: number, b?: number) => string; a: number; b: number; pairs: [number, number, string][] }) {
  let at = a;
  const out = [];
  for (const [x, y, kind] of pairs) {
    if (x > at) out.push(<span className="diff" key={at}>{cut(at, x)}</span>);
    out.push(<b className={"p-" + kind} key={x + "k"}>{cut(x, y)}</b>);
    at = y;
  }
  if (at < b) out.push(<span className="diff" key={at}>{cut(at, b)}</span>);
  return <>{out}</>;
}

function Sources({ result }: { result: Result }) {
  const [top] = result.sources;
  return (
    <section>
      <h2>Sources</h2>
      <table>
        <thead><tr><th>Document</th><th>Words matched</th><th>Phrases found in it</th></tr></thead>
        <tbody>
          {result.sources.map((s) => (
            <tr key={s.id}><th>{s.link.startsWith("http") ? <a href={s.link} target="_blank" rel="noreferrer">{s.title}</a> : s.title}</th>
              <td>{s.words}</td><td>{Math.round(100 * s.contained)}%</td></tr>
          ))}
        </tbody>
      </table>
      {top.jaccard < 0.05 && top.contained > 0.1 && (
        <p className="soft">Jaccard similarity with {top.title} is only {(100 * top.jaccard).toFixed(1)}%, because the source is much longer than this essay. That is why the score counts matched words instead.</p>
      )}
      <p className="soft">Checked in {result.ms} ms. A match is evidence to read, not proof of cheating.</p>
    </section>
  );
}

/** On paper there is no clicking, so every match is written out. */
function PrintList({ text, result }: { text: string; result: Result }) {
  const mine = slicer(text);
  return (
    <ol className="printlist">
      {result.matches.map((m) => {
        const theirs = slicer(m.passage);
        return (
          <li key={m.id}><b>{KINDS[m.kind]}, from {result.sources.find((s) => s.id === m.source)!.title}.</b> {m.note}
            <blockquote>{mine(m.start, m.end)}</blockquote><blockquote>{theirs(m.s_start - m.passage_at, m.s_end - m.passage_at)}</blockquote></li>
        );
      })}
    </ol>
  );
}
