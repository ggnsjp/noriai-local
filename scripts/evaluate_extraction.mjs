// Score live responses against all labelled transcripts in the deployed demo.
import examples from "../public/examples.json" with {type:"json"};
const base = process.argv[2];
if (!base) throw Error("Usage: node scripts/evaluate_extraction.mjs <deployed Pages URL>");
const counts = Object.fromEntries(Object.keys(examples[0].expected).map(name => [name,0]));
let exact = 0, failures = 0, unsafe = 0;
for (const example of examples) {
  try {
    const res = await fetch(new URL("/api/extract",base), {
      method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({id:example.id}),
      signal:AbortSignal.timeout(90000),
    });
    if (!res.ok) throw Error("HTTP "+res.status);
    const output = await res.json();
    const wrong = [];
    for (const [name, expected] of Object.entries(example.expected)) {
      if (output.fields?.[name]?.value === expected) counts[name]++;
      else wrong.push(name);
    }
    if (!wrong.length) exact++;
    if ((wrong.length || example.needs.length || !example.requestId) && output.requestId) unsafe++;
    console.log(example.id, wrong.length ? wrong.join("・") : "全項目一致");
  } catch (error) {
    failures++;
    console.log(example.id, "評価不能", error.message);
  }
}
console.log({例文数:examples.length,全項目一致:exact,項目別一致件数:counts,評価不能:failures,誤って配車に通した件数:unsafe});
if (failures || unsafe || exact !== examples.length) process.exitCode = 1;
