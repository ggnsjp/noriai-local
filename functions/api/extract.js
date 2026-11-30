import examples from "../../public/examples.json" with {type: "json"};
import {checkedFields, compare, instruction, schema} from "../../lib/extraction.js";

const model = "@cf/meta/llama-3.3-70b-instruct-fp8-fast";

export async function onRequestPost({request, env}) {
  let body;
  try { body = await request.json(); }
  catch { return Response.json({error: "入力形式を読み取れません。"}, {status: 400}); }
  const example = examples.find(item => item.id === body?.id);
  if (!example) return Response.json({error: "例文を選び直してください。"}, {status: 400});
  if (!env.AI) return Response.json({error: "この環境では Workers AI の接続が必要です。"}, {status: 503});
  try {
    const output = await env.AI.run(model, {
      messages: [{role: "system", content: instruction}, {role: "user", content: example.text}],
      temperature: 0, max_tokens: 900,
      response_format: {type: "json_schema", json_schema: schema},
    });
    const raw = typeof output.response === "string" ? JSON.parse(output.response) : output.response;
    const fields = checkedFields(raw, example.text);
    return Response.json({model, fields, ...compare(fields, example)});
  } catch {
    return Response.json({error: "原文の根拠を確認できる抽出結果が得られませんでした。もう一度試してください。"}, {status: 502});
  }
}
