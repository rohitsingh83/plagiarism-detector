export type Kind = "copied" | "edited" | "reworded" | "quoted" | "cited";
export type Pair = [number, number, number, number, "same" | "form" | "synonym"];
export type Match = {
  id: number; kind: Kind; source: string; start: number; end: number; s_start: number; s_end: number;
  words: number; likeness: number; note: string; pairs: Pair[]; passage: string; passage_at: number;
};
export type Source = { id: string; title: string; link: string; words: number; jaccard: number; contained: number };
export type Result = {
  score: number; level: "clear" | "look" | "serious"; total: number; words: Partial<Record<Kind, number>>;
  matches: Match[]; sources: Source[]; ignored: [number, number][]; ms: number;
  tricks: Partial<Record<"invisible" | "lookalike", [number, number][]>>;
};
export type Info = {
  documents: number; words: number; fingerprints: number; public: boolean; look: number; serious: number; run: number;
  samples: { id: string; title: string; about: string }[];
};
export type Doc = { id: string; title: string; lang: string; source: string; words: number; mine: boolean };
export type Hit = { id: string; title: string; before: string; hit: string; after: string };
export type Upload = { name: string; text?: string; notes?: string[]; error?: string };
export type ClassFile = { name: string; text: string };
export type Tile = { id: number; kind: Kind; start: number; end: number; s_start: number; s_end: number };
export type ClassPair = {
  a: string; b: string; score: number; back: number; longest: number; tree?: number | null; matches: Tile[];
};
export type ClassResult = {
  pairs: ClassPair[]; tree: [string, string, number][]; compared: number; possible: number; ms: number;
  library: Record<string, { score: number; title: string }>; sizes: Record<string, number>;
};
export type Step = [number, number | null, "same" | "different" | "found" | "hash" | "hash-hit"];
export type SearchRuns = { table: number[]; runs: Record<"naive" | "kmp" | "rabin_karp" | "horspool", Step[]> };
export type Winnowed = { words: string[]; shingles: string[]; hashes: number[]; window: number; kept: number[] };
type Scored = { accuracy: number; cut: number; f1: number; auc: number };
export type Accuracy = {
  essays: {
    answers: number; library: number; ms: number; nakal: Scored; template: Scored;
    levels: { key: string; name: string; mean: number; scores: number[]; template: number[] }[];
  };
  java: { files: number; median_tokens: number; honest: number[]; levels: { key: string; name: string; auc: number }[] };
};

export async function call<T>(path: string, body?: unknown, method = body ? "POST" : "GET"): Promise<T> {
  const form = body instanceof FormData;
  let r: Response;
  try {
    r = await fetch("/api/" + path, {
      method, body: form ? body : body ? JSON.stringify(body) : undefined,
      headers: body && !form ? { "Content-Type": "application/json" } : undefined,
    });
  } catch {
    throw new Error("The server did not answer. Check that it is running, then try again.");
  }
  if (!r.ok) {
    const detail = await r.json().then((j) => j.detail, () => null);
    throw new Error(typeof detail === "string" ? detail : "Something in this text or file could not be used. Check it and try again.");
  }
  return r.status === 204 ? (undefined as T) : r.json();
}

export async function openFiles(files: FileList | File[]): Promise<Upload[]> {
  const form = new FormData();
  for (const f of files) form.append("files", f);
  return call<Upload[]>("extract", form);
}

/** Python counts characters, JavaScript counts UTF-16 units. They differ after an emoji. */
export function slicer(text: string): (a: number, b?: number) => string {
  if (!/[\ud800-\udfff]/.test(text)) return (a, b) => text.slice(a, b);
  const points = Array.from(text);
  return (a, b) => points.slice(a, b).join("");
}

export const KINDS: Record<Kind, string> = {
  copied: "Word for word", edited: "Edited", reworded: "Reworded", quoted: "Quoted, no source", cited: "Credited",
};
export const count = (n: number, one: string, many = one + "s") => `${n.toLocaleString("en-IN")} ${n === 1 ? one : many}`;
export const message = (e: unknown) => (e instanceof Error ? e.message : "Something went wrong. Try again.");
