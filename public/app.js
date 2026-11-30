const byId = id => document.getElementById(id);
const node = (tag, text) => {
  const element = document.createElement(tag);
  element.textContent = text;
  return element;
};
const [examples, plans] = await Promise.all(["examples.json","plans.json"].map(async file => {
  const response = await fetch(file);
  if (!response.ok) throw Error(file);
  return response.json();
}));
for (const item of examples) byId("example").add(new Option(item.region + " · " + item.title, item.id));
let generation = 0;
let confirmed = null;

function showFields(entries) {
  byId("fields").replaceChildren();
  for (const [key, {value,evidence}] of Object.entries(entries)) {
    const dd = node("dd",value ?? "発話からは不明");
    if (evidence) dd.append(node("small","「" + evidence + "」"));
    byId("fields").append(node("dt",key),dd);
  }
}
function showExample() {
  generation++;
  confirmed = null;
  const item = examples.find(e => e.id === byId("example").value);
  byId("speech").textContent = item.text;
  byId("field-title").textContent = "例文の読み取り見本";
  byId("extract").disabled = false;
  byId("accept").hidden = true;
  byId("status").textContent = item.needs.length ? "聞き返す項目　" + item.needs.join("、") : "";
  showFields(Object.fromEntries(Object.entries(item.expected).map(([k,value]) => [k,{value}])));
}
function showPlan() {
  const key = byId("scenario").value;
  const plan = plans[key];
  byId("metrics").replaceChildren();
  for (const [name, value] of [["車",plan.cars+"台"],["追加運転",plan.extraMinutes+"分"],["バス",plan.bus+"人"],["未手配",plan.unserved+"人"]]) {
    const li = node("li",name);
    li.append(node("b",value));
    byId("metrics").append(li);
  }
  byId("map").src = "maps/" + key + ".html";
  byId("rows").replaceChildren();
  for (const rider of plan.riders) {
    const tr = document.createElement("tr");
    for (const k of ["利用者","行き先","手段","迎え","到着","予約"]) tr.append(node("td",rider[k]));
    byId("rows").append(tr);
  }
}
byId("extract").onclick = async () => {
  const version = ++generation;
  const id = byId("example").value;
  byId("extract").disabled = true;
  byId("accept").hidden = true;
  byId("status").textContent = "原文から読み取っています…";
  try {
    const response = await fetch("/api/extract",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({id})});
    if (!response.headers.get("content-type")?.includes("application/json")) throw Error("LLM の読み取りには Cloudflare の接続が必要です。");
    const result = await response.json();
    if (version !== generation) return;
    if (!response.ok) throw Error(result.error);
    byId("field-title").textContent = "LLM の読み取りと原文の根拠";
    showFields(result.fields);
    confirmed = result.requestId;
    byId("accept").hidden = !confirmed;
    if (result.differences.length) byId("status").textContent = "見本と異なる項目　" + result.differences.join("、") + "。内容を確認してください。";
    else if (result.needs.length) byId("status").textContent = "聞き返す項目　" + result.needs.join("、");
    else byId("status").textContent = confirmed ? "8項目が見本と一致しました。配車例に進む前に内容を確認してください。" : "8項目が見本と一致しました。この例は聞き取りの検証用です。";
  } catch (e) {
    if (version === generation) byId("status").textContent = e.message;
  } finally {
    if (version === generation) byId("extract").disabled = false;
  }
};
byId("accept").onclick = () => {
  if (!confirmed) return;
  byId("scenario").value = confirmed === "r1" ? "sato" : "optimized";
  showPlan();
  byId("plan").scrollIntoView();
};
byId("example").onchange = showExample;
byId("scenario").onchange = showPlan;
showExample();
showPlan();
