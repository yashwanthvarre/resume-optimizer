import { describe, expect, it } from "vitest";
import { diffOps, diffView, heavy, insertedSpans } from "../diff";

const join = (ops: { s: string }[]) => ops.map((o) => o.s).join("");

describe("diffOps", () => {
  it("returns a single equal run for identical text", () => {
    expect(diffOps("Built APIs in Python", "Built APIs in Python")).toEqual([{ t: "=", s: "Built APIs in Python" }]);
  });

  it("marks inserted and removed words", () => {
    const ops = diffOps("Built APIs in Python", "Built REST APIs in Python");
    expect(ops.filter((o) => o.t === "+").map((o) => o.s.trim())).toEqual(["REST"]);
    expect(ops.some((o) => o.t === "-")).toBe(false);
  });

  it("can always rebuild both sides", () => {
    const a = "Led a team of four to migrate services to AWS";
    const b = "Led five engineers migrating Python services to AWS Lambda";
    const ops = diffOps(a, b);
    expect(join(ops.filter((o) => o.t !== "+"))).toBe(a);
    expect(join(ops.filter((o) => o.t !== "-"))).toBe(b);
  });

  it("merges adjacent ops of the same kind", () => {
    const ops = diffOps("", "one two three");
    expect(ops).toEqual([{ t: "+", s: "one two three" }]);
  });
});

describe("diffView", () => {
  it("folds a space between two changed words into one highlighted phrase", () => {
    const after = diffView(diffOps("Built APIs", "Built Python REST APIs"), "-");
    expect(after.filter((o) => o.t === "+").map((o) => o.s)).toEqual(["Python REST "]);
  });
});

describe("insertedSpans", () => {
  it("returns trimmed [start, end) offsets of added text in the new string", () => {
    const b = "Built Python REST APIs on AWS";
    const spans = insertedSpans("Built APIs on AWS", b);
    expect(spans.map(([s, e]) => b.slice(s, e))).toEqual(["Python REST"]);
  });

  it("is empty when nothing was added", () => {
    expect(insertedSpans("Built APIs on AWS", "Built APIs")).toEqual([]);
  });
});

describe("heavy", () => {
  it("is false for a light touch-up", () => {
    const a = "Built services in Python and Flask that handled customer orders";
    const b = "Built REST services in Python and Flask that handled customer orders";
    expect(heavy(diffOps(a, b), a, b)).toBe(false);
  });

  it("is true for a rewrite", () => {
    const a = "Helped teammates with code reviews";
    const b = "Mentored four engineers through weekly design and code reviews";
    expect(heavy(diffOps(a, b), a, b)).toBe(true);
  });
});
