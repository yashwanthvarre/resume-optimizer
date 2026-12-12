import { describe, expect, it } from "vitest";
import { coverage, justifyOk, kwBase, kwRegex, kwSpans, looseOnly, misspelled, prepKeywords } from "../keywords";
import type { Keyword } from "../../api/types";

const kw = (term: string, extra: Partial<Keyword> = {}) => ({ term, ...extra }) as Keyword;

describe("kwBase", () => {
  it.each([["APIs", "API"], ["pipelines", "pipeline"], ["AWS", "AWS"], ["Python", "Python"]])(
    "%s -> %s", (term, base) => expect(kwBase(term)).toBe(base),
  );
});

describe("kwRegex", () => {
  const has = (re: RegExp, s: string) => { re.lastIndex = 0; return re.test(s); };

  it("exact mode keeps the JD's spelling but allows simple plurals", () => {
    expect(has(kwRegex("REST API"), "Built REST APIs")).toBe(true);
    expect(has(kwRegex("Node.js"), "Built on nodejs")).toBe(false);
  });

  it("exact mode lets a lowercase term start a sentence", () => {
    expect(has(kwRegex("microservices"), "Microservices on AWS")).toBe(true);
  });

  it("loose mode ignores case and separators", () => {
    expect(has(kwRegex("Node.js", true), "Built on nodejs")).toBe(true);
    expect(has(kwRegex("CI/CD", true), "ci/cd pipelines")).toBe(true);
  });

  it("matches whole words only", () => {
    expect(has(kwRegex("Java"), "JavaScript developer")).toBe(false);
    expect(has(kwRegex("Go"), "Google Cloud")).toBe(false);
  });

  it("escapes regex characters in terms", () => {
    expect(has(kwRegex("C++"), "Wrote C++ daily")).toBe(true);
    expect(has(kwRegex("C#"), "Wrote C# daily")).toBe(true);
  });
});

describe("looseOnly", () => {
  it("finds other spellings but not the exact one", () => {
    const hits = looseOnly("Used nodejs and Node.js", "Node.js");
    expect(hits.map((h) => h.found)).toEqual(["nodejs"]);
  });

  it("finds declared variants", () => {
    expect(looseOnly("Deployed on k8s", "Kubernetes", ["k8s"]).map((h) => h.form)).toEqual(["k8s"]);
  });

  it("ignores ordinary English words and URLs", () => {
    expect(looseOnly("We react to incidents", "React")).toEqual([]);
    expect(looseOnly("See github.com/me/java-app", "Java")).toEqual([]);
  });
});

describe("prepKeywords / coverage / misspelled", () => {
  const { kws, all } = prepKeywords([
    kw("Python", { importance: "nice" } as Partial<Keyword>),
    kw("JavaScript", { variants: ["JS"], importance: "required" } as Partial<Keyword>),
    kw("Node.js", { importance: "preferred" } as Partial<Keyword>),
  ]);

  it("sorts keywords by importance", () => {
    expect(kws.map((k) => k.term)).toEqual(["JavaScript", "Node.js", "Python"]);
  });

  it("counts only exact spellings as covered", () => {
    expect([...coverage("Python and javascript", kws)]).toEqual(["Python"]);
  });

  it("reports keywords present only in another spelling", () => {
    expect(Object.fromEntries(misspelled("python and JS", kws))).toEqual({ Python: ["python"], JavaScript: ["JS"] });
  });

  it("does not treat the 'js' in Node.js as a misspelling of JavaScript", () => {
    expect(misspelled("Shipped Node.js services", kws).has("JavaScript")).toBe(false);
  });

  it("merges overlapping keyword spans", () => {
    const text = "Python and Node.js";
    expect(kwSpans(text, all).map(([a, b]) => text.slice(a, b))).toEqual(["Python", "Node.js"]);
  });
});

describe("justifyOk", () => {
  const long = "Designed and shipped a service in Python and Flask that handled customer orders for many regions.";
  it("justifies long body text", () => expect(justifyOk("bullet", long)).toBe(true));
  it("skips headings, short lines and tab rows", () => {
    expect(justifyOk("heading", long)).toBe(false);
    expect(justifyOk("bullet", "Short.")).toBe(false);
    expect(justifyOk("text", `Acme\tEngineer\t2022 ${long}`)).toBe(false);
  });
});

describe("regex state", () => {
  it("highlights still work right after a coverage check on the same keywords", () => {
    // Regression: hasExact() leaves lastIndex set on the shared global regex, and matchAll() used to resume from it
    const { kws, all } = prepKeywords([kw("Node.js")]);
    const text = "Python and Node.js";
    expect(coverage(text, kws).has("Node.js")).toBe(true);
    expect(kwSpans(text, all).map(([a, b]) => text.slice(a, b))).toEqual(["Node.js"]);
  });

  it("matches plural forms of terms ending in s", () => {
    const re = kwRegex("Kubernetes");
    expect([..."Kubernetes clusters".matchAll(re)].length).toBe(1);
  });
});
