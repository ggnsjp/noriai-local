import test from "node:test";
import assert from "node:assert/strict";
import examples from "../public/examples.json" with {type: "json"};
import plans from "../public/plans.json" with {type: "json"};
import {onRequestPost} from "../functions/api/extract.js";
import {checkedFields, compare, fields} from "../lib/extraction.js";

const sato = examples.find(e => e.id === "sato");
const satoEvidence = ["木曜","うちから","渡邉医院","乗せてもらえる","予約","朝9時","一人",""];
const mockResult = Object.fromEntries(Object.keys(fields).map((name,i) =>
  [name,{value:sato.expected[name] ?? "不明",evidence:satoEvidence[i]}]));
const call = (id, env) => onRequestPost({request:new Request("https://example.test/api/extract", {
  method:"POST", body:JSON.stringify({id}),
}), env});

test("same trip in three dialects, and five actual passengers in the public plan", () => {
  for (const id of ["tosa","tsugaru"]) assert.deepEqual(examples.find(e => e.id === id).expected, sato.expected);
  assert.equal(examples.length, new Set(examples.map(e => e.id)).size);
  assert.deepEqual(examples.filter(e => e.message).map(e => e.message[0]), plans.optimized.riders.map(r => r["利用者"]));
  for (const example of examples) assert.deepEqual(Object.keys(example.expected),Object.keys(fields));
});
test("valid extraction is grounded in the original transcript", async () => {
  const response = await call("sato",{AI:{run: async (_,payload) => {
    assert.equal(payload.messages.at(-1).content, sato.text);
    assert.equal(payload.response_format.type,"json_schema");
    return {response:mockResult};
  }}});
  assert.equal(response.status,200);
  const extraction = await response.json();
  assert.equal(extraction.requestId,"r1");
  assert.deepEqual(extraction.fields["車いす"],{value:null,evidence:""});
});
test("quote not in source, missing field and invalid clock time are rejected", () => {
  for (const replacement of [
    {value:"木曜",evidence:"別の発話"}, {value:"水曜",evidence:""}, {value:"不明",evidence:"木曜"},
  ]) assert.throws(() => checkedFields({...mockResult,"曜日":replacement},sato.text));
  assert.throws(() => checkedFields({...mockResult,"時刻・時間帯":{value:"25:70",evidence:"朝9時"}},sato.text));
  assert.throws(() => checkedFields({},sato.text));
});
test("valid shapes with a wrong interpretation, or an explicitly unresolved request, cannot open a plan", () => {
  const bad = checkedFields({...mockResult,"片道区分":{value:"帰り",evidence:"乗せてもらえる"}}, sato.text);
  assert.deepEqual(compare(bad,sato),{differences:["片道区分"],needs:[],requestId:null});
  const example = examples.find(e => e.id === "unknown");
  const blank = Object.fromEntries(Object.entries(example.expected).map(([k,value]) => [k,{value}]));
  assert.equal(compare(blank,example).requestId,null);
  assert.ok(compare(blank,example).needs.includes("時刻・時間帯"));
});
test("API reports missing model binding, unknown example and unusable model result", async () => {
  assert.equal((await call("sato",{})).status,503);
  assert.equal((await call("missing",{})).status,400);
  assert.equal((await call("sato",{AI:{run:async () => ({response:"{}"})}})).status,502);
});
