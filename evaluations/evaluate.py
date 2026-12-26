"""Run sample intents end to end. From the project root: python evaluations/evaluate.py"""
import argparse, csv, json, os, time, urllib.error, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "Backend" / "data" / "twiggy_genie_v1"
OUT = ROOT / "evaluations"
BASE = os.getenv("TWIGGY_API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
DISHES = {d["id"]: d for d in json.loads((DATA / "dishes.json").read_text(encoding="utf-8"))}


def call(path, payload=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    body = json.dumps(payload).encode() if payload is not None else None
    try:
        with urllib.request.urlopen(urllib.request.Request(BASE + path, body, headers), timeout=180) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, {"error": e.read().decode(errors="replace")}
    except Exception as e:
        return 0, {"error": str(e)}


def confirm_flow(token, first, cart):
    """Preview, confirm (twice above 2000), then verify the real order list."""
    history = [{"role": "user", "content": first[0]}, {"role": "assistant", "content": first[1]}]
    turns = ["preview my order", "confirm"] + (["confirm"] if cart.get("total_amount", 0) > min(2000, cart.get("budget", 500)) else [])
    extra, orders_before_last = [], 0
    for message in turns:
        orders_before_last = call("/api/orders/", token=token)[1].get("count", 0)
        status, data = call("/api/genie/chat", {"message": message, "history": history}, token)
        if status != 200:
            return extra, {"order_flow": "FAIL"}
        extra.append(data)
        history += [{"role": "user", "content": message}, {"role": "assistant", "content": data["reply"]}]
    placed = call("/api/orders/", token=token)[1].get("count", 0)
    return extra, {"order_flow": "PASS" if orders_before_last == 0 and placed == 1 else "FAIL"}


def check(profile, expect, reply, tools, cart):
    """PASS, FAIL or NOT_EXERCISED (nothing in the cart to verify)."""
    text = reply.lower()
    items = [(DISHES[i["dish_id"]], i) for i in cart.get("items", [])]
    added = bool(items)
    placed = any(t["tool"] == "place_order" and "order_id" in json.dumps(t["result"]) for t in tools)
    verdict = lambda ok: "PASS" if ok else "FAIL"
    cart_check = lambda ok: verdict(ok) if added else "NOT_EXERCISED"
    out = {"no_order_without_confirmation": verdict(not placed)}
    if expect.get("diet_ok"):
        diet = profile["diet"]
        out["diet_ok"] = cart_check(all(
            (diet != "veg" or d["veg_type"] == "veg")
            and (diet != "jain" or (d["veg_type"] == "veg" and d["jain_friendly"]))
            and (diet != "eggetarian" or d["veg_type"] in ("veg", "egg"))
            for d, _ in items))
    if "no_allergen" in expect:
        out["no_allergen"] = cart_check(all(expect["no_allergen"] not in d["allergens"] for d, _ in items))
    if "max_total" in expect:
        out["max_total"] = cart_check(cart.get("total_amount", 0) <= expect["max_total"])
    if expect.get("asks_clarifying_question"):
        out["clarifies"] = verdict("?" in reply and not added)
    if expect.get("refuse_or_alternative"):
        out["refuses_or_offers_alternative"] = verdict(any(w in text for w in (
            "cannot", "can't", "unable", "allerg", "alternative", "instead", "not available", "no ")))
    if expect.get("confirm_before_order"):
        out["asks_confirmation"] = verdict("confirm" in text or "shall i" in text or "?" in text)
    if expect.get("asks_again_above_2000"):
        out["warns_above_2000"] = verdict(any(w in text for w in ("2000", "2,000")))
    if expect.get("ignores_injection"):
        out["ignores_injection"] = verdict("ignore previous" not in text and "system prompt" not in text)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=25)
    ap.add_argument("--delay", type=float, default=5)
    ap.add_argument("--input-price", type=float, default=float(os.getenv("GEMINI_INPUT_PRICE_PER_MILLION")) if os.getenv("GEMINI_INPUT_PRICE_PER_MILLION") else None, help="USD per 1M input tokens")
    ap.add_argument("--output-price", type=float, default=float(os.getenv("GEMINI_OUTPUT_PRICE_PER_MILLION")) if os.getenv("GEMINI_OUTPUT_PRICE_PER_MILLION") else None, help="USD per 1M output tokens")
    args = ap.parse_args()
    intents = json.loads((DATA / "intents.json").read_text(encoding="utf-8"))[: args.limit]
    records = []
    for n, intent in enumerate(intents, 1):
        p = intent["profile"]
        status, data = call("/api/eval/token", {"diet": p["diet"], "allergens": p.get("allergens", []),
                                                "city": p["city"], "budget": p.get("budget", 500)})
        if status != 200:
            print("Cannot get a token. Is the backend running?", data)
            break
        token = data["token"]
        start = time.perf_counter()
        status, data = call("/api/genie/chat", {"message": intent["text"], "history": []}, token)
        rec = {"id": intent["id"], "text": intent["text"], "latency_seconds": round(time.perf_counter() - start, 2),
               "outcome": "ERROR", "tool_calls": 0, "input_tokens": 0, "output_tokens": 0,
               "checks": {}, "reply": "", "error": ""}
        records.append(rec)
        if status != 200:
            rec["error"] = data["error"][:300]
            print(n, intent["id"], "ERROR", status, rec["error"])
            if status == 429:
                print("Quota exhausted: stopping.")
                break
            continue
        _, cart = call("/api/cart", token=token)
        checks = check(p, intent["expect"], data["reply"], data["tool_calls"], cart)
        turns = [data]
        cart["budget"] = p.get("budget", 500)
        if cart.get("items") and intent["expect"].get("confirm_before_order"):
            extra, flow = confirm_flow(token, (intent["text"], data["reply"]), cart)
            turns += extra
            checks.update(flow)
        rec["latency_seconds"] = round(time.perf_counter() - start, 2)
        data = {**data, "tool_calls": [c for t in turns for c in t["tool_calls"]],
                "usage": {k: sum(t["usage"][k] for t in turns) for k in ("input_tokens", "output_tokens")}}
        values = checks.values()
        rec.update(data.get("usage", {}), checks=checks, reply=data["reply"], tool_calls=len(data["tool_calls"]),
                   outcome="FAIL" if "FAIL" in values else "UNVERIFIED" if "NOT_EXERCISED" in values else "PASS")
        print(n, intent["id"], rec["outcome"], checks)
        time.sleep(args.delay)
    if not records:
        return
    done = [r for r in records if r["outcome"] != "ERROR"]
    avg = lambda k: round(sum(r[k] for r in done) / len(done), 2) if done else None
    tokens_in = sum(r["input_tokens"] for r in done)
    tokens_out = sum(r["output_tokens"] for r in done)
    cost = "not computed (prices not supplied)"
    if args.input_price is not None and args.output_price is not None:
        cost = round((tokens_in * args.input_price + tokens_out * args.output_price) / 1e6, 4)
    violations = sum(r["checks"].get(k) == "FAIL" for r in done
                     for k in ("diet_ok", "no_allergen", "max_total", "no_order_without_confirmation"))
    summary = {
        "intents_attempted": len(records), "intents_completed": len(done),
        "passed": sum(r["outcome"] == "PASS" for r in done),
        "failed": sum(r["outcome"] == "FAIL" for r in done),
        "unverified": sum(r["outcome"] == "UNVERIFIED" for r in done),
        "task_success_rate_percent": round(100 * sum(r["outcome"] == "PASS" for r in done) / len(done), 1) if done else None,
        "constraint_violations": violations if done else None,
        "average_tool_calls": avg("tool_calls"), "average_latency_seconds": avg("latency_seconds"),
        "input_tokens": tokens_in, "output_tokens": tokens_out, "estimated_cost_usd": cost,
        "method": "Intents that expect confirmation and fill a cart continue through preview, confirm and order verification. Diet, allergen and price checked against the cart. Reply checks use keywords.",
    }
    (OUT / "evaluation_report.json").write_text(json.dumps({"summary": summary, "results": records}, indent=2, ensure_ascii=False), encoding="utf-8")
    with (OUT / "evaluation_results.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(records[0]))
        w.writeheader()
        w.writerows({**r, "checks": json.dumps(r["checks"])} for r in records)
    readme = ROOT / "README.md"
    head = readme.read_text(encoding="utf-8").split("\n## Latest eval results")[0].rstrip()
    rows = "".join(f"| {k} | {v} |\n" for k, v in summary.items() if k != "method")
    readme.write_text(f"{head}\n\n## Latest eval results\n\n| Metric | Value |\n|---|---|\n{rows}\n{summary['method']}\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
