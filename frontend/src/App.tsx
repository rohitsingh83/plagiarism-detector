import { useEffect, useState } from "react";
import { call, Info, message } from "./api";
import Accuracy from "./Accuracy";
import Check from "./Check";
import ClassView from "./ClassView";
import Lab from "./Lab";
import Library from "./Library";

const TABS = { check: "Check", class: "Class", library: "Library", lab: "Lab", accuracy: "Accuracy" };
type Tab = keyof typeof TABS;
const fromHash = (): Tab => (location.hash.slice(1) in TABS ? (location.hash.slice(1) as Tab) : "check");

export default function App() {
  const [tab, setTab] = useState<Tab>(fromHash);
  const [info, setInfo] = useState<Info>();
  const [problem, setProblem] = useState("");
  const refresh = () => call<Info>("info").then((i) => { setInfo(i); setProblem(""); }, (e) => setProblem(message(e)));
  useEffect(() => {
    refresh();
    const f = () => setTab(fromHash());
    addEventListener("hashchange", f);
    return () => removeEventListener("hashchange", f);
  }, []);
  return (
    <>
      <header className="top">
        <h1>Nakal <span lang="hi">नकल</span></h1>
        <nav aria-label="Pages">
          {Object.entries(TABS).map(([k, name]) => (
            <a key={k} href={"#" + k} aria-current={tab === k ? "page" : undefined}>{name}</a>
          ))}
        </nav>
      </header>
      <main>
        {problem && <p className="problem" role="alert">{problem} <button className="plain" onClick={refresh}>Try again</button></p>}
        {/* Check and Class stay mounted, so a result is still there after a look at another page. */}
        <div hidden={tab !== "check"}><Check info={info} /></div>
        <div hidden={tab !== "class"}><ClassView look={info?.look ?? 10} /></div>
        {tab === "library" && <Library info={info} changed={refresh} />}
        {tab === "lab" && <Lab />}
        {tab === "accuracy" && <Accuracy />}
      </main>
    </>
  );
}
