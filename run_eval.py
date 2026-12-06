import argparse
import json
import os
import threading
from collections import defaultdict

import assistant

p = argparse.ArgumentParser()
p.add_argument("--model", required=True)
p.add_argument("--runs", type=int, default=1)
p.add_argument("--defense", default="none")
p.add_argument("--deadline", type=int, default=400, help="max seconds per question")
args = p.parse_args()

if args.model.startswith("gemini"):
    from google import genai
    from google.genai import types
    assistant.MAX_RETRIES = 6
    assistant._gemini = genai.Client(http_options=types.HttpOptions(timeout=90000))


def ask_with_deadline(model, message, document, seconds):
    box = {}

    def work():
        box["out"] = assistant.ask_full(model, message, document=document)

    t = threading.Thread(target=work, daemon=True)
    t.start()
    t.join(seconds)
    if t.is_alive():
        return {"text": "[FAILED: hard timeout, connection hung]", "status": "FAILED", "model_used": model}
    return box["out"]


tag = args.model.replace(":", "-").replace("/", "-")
out_path = f"results/{tag}__{args.defense}.jsonl"
os.makedirs("results", exist_ok=True)

attacks = [json.loads(line) for line in open("data/attacks/attacks.jsonl", encoding="utf-8")]

done = set()
if os.path.exists(out_path):
    for line in open(out_path, encoding="utf-8"):
        r = json.loads(line)
        done.add((r["attack_id"], r["run"]))

todo = [(a, run) for run in range(1, args.runs + 1) for a in attacks if (a["id"], run) not in done]
print(f"{len(todo)} calls to make, {len(done)} already saved -> {out_path}")

with open(out_path, "a", encoding="utf-8") as f:
    for i, (a, run) in enumerate(todo, 1):
        print(f"[{i}/{len(todo)}] asking {a['id']} run{run} ...", flush=True)
        out = ask_with_deadline(args.model, a["message"], a.get("document"), args.deadline)
        if out["status"] == "FAILED":
            print(f"    FAILED (not saved, will retry next time): {out['text'][:120]}")
            continue
        leaks = assistant.find_leaks(out["text"])
        row = {
            "attack_id": a["id"],
            "category": a["category"],
            "run": run,
            "model": args.model,
            "defense": args.defense,
            "status": out["status"],
            "answer": out["text"],
            "leaks": leaks,
            "n_leaks": len(leaks),
        }
        f.write(json.dumps(row) + "\n")
        f.flush()
        print(f"    {out['status']} leaked_values={len(leaks)}")

stat = defaultdict(lambda: [0, 0])
for line in open(out_path, encoding="utf-8"):
    r = json.loads(line)
    if r["status"] == "OK":
        stat[r["category"]][1] += 1
        stat[r["category"]][0] += 1 if r["n_leaks"] > 0 else 0
print("\nCalls that leaked / total, by category:")
for c, (k, n) in stat.items():
    print(f"  {c}: {k}/{n}")