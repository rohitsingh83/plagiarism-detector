import { useEffect, useState } from "react";
import { Accuracy as Data, call, count, message } from "./api";

export default function Accuracy() {
  const [data, setData] = useState<Data>();
  const [problem, setProblem] = useState("");
  const [version, setVersion] = useState<"nakal" | "template">("nakal");
  const [cut, setCut] = useState(10);
  useEffect(() => { call<Data>("accuracy").then((d) => { setData(d); setCut(d.essays.nakal.cut); }, (e) => setProblem(message(e))); }, []);
  if (problem) return <p className="problem">{problem}</p>;
  if (!data) return null;
  const { essays, java } = data;
  const rows = essays.levels.map((l) => ({ ...l, s: version === "nakal" ? l.scores : l.template }));
  const honest = rows[0].s, copies = rows.slice(1).flatMap((r) => r.s);
  const caught = copies.filter((s) => s >= cut).length, wrong = honest.filter((s) => s >= cut).length;
  const choose = (v: typeof version) => { setVersion(v); setCut(essays[v].cut); };
  const x = (s: number) => 8 + (s / 100) * 584;
  return (
    <div className="accuracy">
      <section className="card wide">
        <h2>Tested on {essays.answers} real essays</h2>
        <p>In a published study (Clough and Stevenson, 2011) people answered five questions. Some wrote in their own words, and others were told to copy, edit or reword a Wikipedia article. Each dot is one answer.</p>
        <div className="switch" role="group" aria-label="Scoring method">
          <button aria-pressed={version === "nakal"} onClick={() => choose("nakal")}>Nakal</button>
          <button aria-pressed={version === "template"} onClick={() => choose("template")}>Simple blended score</button>
        </div>
        <svg className="dots" viewBox="0 0 600 372" role="img" aria-label="Scores of the essays by how they were written. The table below has the averages.">
          {rows.map((r, n) => {
            const { dots, tall } = stack(r.s);
            return (
              <g key={r.key} transform={`translate(0 ${n * 84})`}>
                <text x={8} y={16}>{r.name}</text>
                <line x1={8} x2={592} y1={76} y2={76} className="grid" />
                <line x1={x(cut) - 3} x2={x(cut) - 3} y1={24} y2={76} className="cut" />
                {dots.map(([s, up], i) => <circle key={i} cx={x(s)} cy={69 - up * 9} r={4} className={(s >= cut) === (n > 0) ? "right" : "wrong"}><title>{s}%</title></circle>)}
                {tall.map(([s, many]) => <text key={s} x={x(s) + (s > 50 ? -9 : 9)} y={37} textAnchor={s > 50 ? "end" : "start"}>{many} at {s}%</text>)}
              </g>
            );
          })}
          {[0, 25, 50, 75, 100].map((v) => <text key={v} x={x(v)} y={360} textAnchor={v === 0 ? "start" : v === 100 ? "end" : "middle"}>{v}%</text>)}
        </svg>
        <label className="slide"><span>Flag an essay from this score <b>{cut}%</b></span><input type="range" min={1} max={99} value={cut} onChange={(e) => setCut(+e.target.value)} /></label>
        <p className="outcome"><b>{caught} of {copies.length}</b> copied essays caught. <b>{wrong} of {honest.length}</b> honest essays wrongly flagged.</p>
        <p className="soft">Filled dots are judged correctly at this cut-off, and hollow dots are not.
          {version === "nakal" && cut >= 9 && cut <= 12 && " The two copied essays near zero took their text from pages that are not in the library."}</p>
        <p>When the settings are chosen on four questions and tested on the fifth, Nakal is right for {(100 * essays.nakal.accuracy).toFixed(0)}% of the essays. The simple blend of TF-IDF and Jaccard is right for {(100 * essays.template.accuracy).toFixed(0)}%.</p>
      </section>
      <section className="card">
        <h2>Tested on {java.files} Java programs</h2>
        <p>Karnalim and others (2019) asked programmers to disguise a copy in six ways, each harder to spot. The bar shows how often a copy scores above an honest answer. 50% is a coin toss.</p>
        <ul className="bars">
          {java.levels.map((l) => (
            <li key={l.key}><span>{l.name}</span><span className="track"><i style={{ width: 100 * l.auc + "%" }} /></span><b className="num">{Math.round(100 * l.auc)}%</b></li>
          ))}
        </ul>
        <p>Renaming and commenting do not help the copier. Rewriting the logic does: nothing here can tell those from honest work. These exercises are tiny (about {count(java.median_tokens, "token")}), so honest answers look alike too.</p>
      </section>
      <section className="card">
        <h2>What a score cannot tell you</h2>
        <ul className="bullets">
          <li>It finds only sources that are in the library or the class. It does not search the web.</li>
          <li>A match says that two texts agree. It does not say who copied, or why.</li>
          <li>Text in another language, or fully rethought in new words, can pass.</li>
          <li>It does not detect writing by AI.</li>
        </ul>
        <table>
          <caption>Average score by type of answer</caption>
          <thead><tr><th>Answer</th><th>Essays</th><th>Nakal</th><th>Simple blend</th></tr></thead>
          <tbody>{essays.levels.map((l) => <tr key={l.key}><th>{l.name}</th><td>{l.scores.length}</td><td>{Math.round(l.mean)}%</td><td>{Math.round(l.template.reduce((a, b) => a + b, 0) / l.template.length)}%</td></tr>)}</tbody>
        </table>
      </section>
    </div>
  );
}

/** Dots that would overlap are piled up. A pile taller than five gets its size written beside it. */
function stack(scores: number[]) {
  const dots: [number, number][] = [], tall: [number, number][] = [];
  for (const s of scores) {
    let up = 0;
    while (dots.some(([t, u]) => u === up && Math.abs(t - s) < 1.7)) up++;
    dots.push([s, up]);
  }
  for (const s of new Set(dots.filter((d) => d[1] > 4).map((d) => d[0]))) tall.push([s, scores.filter((t) => t === s).length]);
  return { dots: dots.filter((d) => d[1] <= 4), tall };
}
