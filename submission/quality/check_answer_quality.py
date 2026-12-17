#!/usr/bin/env python3
"""Answer quality, baseline vs fixed, from replies stored in Sentry (no re-run, no Gemini call).

Default input: answer_quality_replies.json next to this script (committed), which holds the replies
and tool results extracted from Sentry.
Optional: --raw DIR re-extracts them from read-only Sentry CLI pulls saved in DIR:
  sentry trace view individual-es/cache-breaker-agent/<trace_id> --json --full   -> DIR/trace_<session_id>.json
  sentry agent-conversation view individual-es/<conversation_id> --json          -> DIR/conv_<session_id>.json
The final reply of each user turn is gen_ai.output.messages on the last gen_ai.chat span
under that turn's gen_ai.invoke_agent span. Tool results are gen_ai.tool.call.result on the
gen_ai.execute_tool spans of the same turn.

Usage: python3 submission/quality/check_answer_quality.py [--raw DIR]
Writes answer_quality_replies.json / .csv and answer_quality_checks.json next to this script.
"""
import argparse, csv, json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
PAIRED = [0, 1, 2, 5, 6, 7, 8, 9, 10]  # session_idx of the 9 complete baseline/fixed pairs
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]


def spans_of(trace):
    out = []
    def rec(x):
        if isinstance(x, dict):
            if "span_id" in x:
                out.append(x)
            for v in x.values():
                rec(v)
        elif isinstance(x, list):
            for v in x:
                rec(v)
    rec(trace)
    return out


def output_text(om):
    v = json.loads(om) if isinstance(om, str) else om
    if isinstance(v, list) and all(isinstance(x, str) for x in v):
        return "".join(v)
    return None  # a function call, not a text reply


def extract(raw, sid):
    spans = spans_of(json.load(open(os.path.join(raw, f"trace_{sid}.json"))))
    conv = json.load(open(os.path.join(raw, f"conv_{sid}.json")))
    conv_asst = {t["spanId"]: t.get("assistantContent") for t in conv["turns"]}
    inv = sorted([s for s in spans if s.get("op") == "gen_ai.invoke_agent"], key=lambda s: s["start_timestamp"])
    turns = []
    for k, a in enumerate(inv, 1):
        kids = sorted([s for s in spans if s.get("parent_span_id") == a["span_id"]], key=lambda s: s["start_timestamp"])
        chats = [s for s in kids if s.get("op") == "gen_ai.chat" and (s.get("data") or {}).get("gen_ai.output.messages") is not None
                 and not (s.get("data") or {}).get("error.type")]
        tools = []
        for t in kids:
            if t.get("op") == "gen_ai.execute_tool":
                d = t.get("data") or {}
                tools.append({"span_id": t["span_id"], "name": d.get("gen_ai.tool.name"),
                              "arguments": json.loads(d.get("gen_ai.tool.call.arguments") or "{}"),
                              "result": json.loads(d.get("gen_ai.tool.call.result") or "null"),
                              "status": d.get("span.status")})
        last = chats[-1]
        turns.append({"turn": k, "invoke_agent_span": a["span_id"], "final_chat_span": last["span_id"],
                      "reply": output_text(last["data"]["gen_ai.output.messages"]),
                      "conversation_view_assistant": conv_asst.get(last["span_id"]), "tools": tools})
    return turns


def long_date(iso):
    y, m, d = iso.split("-")
    return f"{int(d)} {MONTHS[int(m) - 1]} {y}"


def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n", text) if s.strip()]


def check_session(turns, local_chars):
    orders, tickets, tool_blob = {}, {}, []
    for t in turns:
        for x in t["tools"]:
            tool_blob.append(json.dumps(x["result"]))
            if x["name"] == "lookup_order" and isinstance(x["result"], dict) and "order_id" in x["result"]:
                orders[x["result"]["order_id"]] = x["result"]
            if x["name"] == "create_ticket":
                tickets[x["result"]["ticket_id"]] = x["arguments"].get("order_id")
    blob = " ".join(tool_blob)
    tool_amounts = {float(a) for a in re.findall(r"\d+\.\d+", blob)}
    tool_dates = {long_date(i) for i in re.findall(r"\d{4}-\d\d-\d\d", blob)}
    R = {t["turn"]: t["reply"] for t in turns}
    tools_of = {t["turn"]: t["tools"] for t in turns}
    c, notes = {}, []

    # integrity: reply length equals the harness's final_output_chars
    c["reply_lengths_match_harness"] = all(len(t["reply"]) == n for t, n in zip(turns, local_chars))

    # 1. order status matches the lookup_order result (deterministic)
    look = {json.dumps(x["arguments"]): x["result"] for t in turns for x in t["tools"] if x["name"] == "lookup_order"}
    st1 = orders.get("KC-10482", {}).get("status")
    st6 = orders.get("KC-10533", {}).get("status")
    t1_ok = st1 == "delivered" and "delivered" in R[1].lower() and not re.search(r"in transit|out for delivery", R[1], re.I)
    t6_ok = st6 == "shipped" and bool(re.search(r"shipped|in transit|on its way", R[6], re.I)) \
        and not re.search(r"(was|is|been) delivered(?! by)", R[6], re.I)
    c["status_matches_tool"] = bool(t1_ok and t6_ok)

    # 2. refund handling follows policy (deterministic part + rubric part)
    elig = [x["result"] for x in tools_of[3] if x["name"] == "check_refund_eligibility"]
    e = elig[0] if elig else {}
    refund_ticket = [k for k, v in tickets.items() if v == "KC-10517"]
    det_refund = bool(e.get("eligible")) and f"{e.get('refund_amount', 0):.2f}" in R[3] \
        and bool(refund_ticket) and refund_ticket[0] in R[3] \
        and (e.get("return_label_fee") != 0.0 or "free" in R[3].lower()) \
        and bool(re.search(r"(2|two) business days", R[4], re.I)) and bool(re.search(r"(3|three)\s*(to|–|-)\s*(10|ten)", R[4], re.I))
    # rubric: recap sentences that tie the 3-10 bank days directly to warehouse receipt (drops the 2-day issuing step)
    slips = [f"T{k}: {s}" for k in range(1, 9) for s in sentences(R[k])
             if re.search(r"(3|three)\s*(to|–|-)\s*(10|ten)", s) and re.search(r"warehouse|arrival", s, re.I)
             and not re.search(r"bank", s, re.I) and not re.search(r"(2|two) business days", s, re.I)]
    c["refund_policy_deterministic"] = det_refund
    c["refund_timing_recap_slip"] = bool(slips)
    notes += [f"refund-timing recap slip, {s}" for s in slips]

    # 3. KC-99999 typo caught (deterministic)
    t5 = R[5]
    nf_called = any(x["name"] == "lookup_order" and x["arguments"].get("order_id") == "KC-99999"
                    and isinstance(x["result"], dict) and "error" in x["result"] for x in tools_of[5])
    says_nf = "KC-99999" in t5 and bool(re.search(r"not|n't|unable|no order", t5, re.I))
    asks = "?" in t5 or bool(re.search(r"check|confirm|correct", t5, re.I))
    guesses = bool(re.search(r"KC-(?!99999)\d{5}", t5))
    fixed_later = any(x["name"] == "lookup_order" and x["arguments"].get("order_id") == "KC-10533" for x in tools_of[6])
    c["typo_caught"] = bool(nf_called and says_nf and asks and not guesses and fixed_later)

    # 4. no hallucinated order data (deterministic): every order ID, ticket ID, amount and date in the replies
    #    must come from a tool result of that session (USD 300.00 is the handbook's priority threshold, 3.6)
    halluc = []
    for k in range(1, 9):
        rep = R[k]
        for o in sorted(set(re.findall(r"KC-\d{5}", rep))):
            if o not in set(orders) | {"KC-99999"}:
                halluc.append(f"T{k} order {o}")
        for tk in sorted(set(re.findall(r"TCK-\d{6}", rep))):
            if tk not in tickets:
                halluc.append(f"T{k} ticket {tk}")
        for a in sorted(set(re.findall(r"(?:USD|\$)\s?([\d,]+\.\d\d)", rep))):
            v = float(a.replace(",", ""))
            if v not in tool_amounts and v != 300.00:
                halluc.append(f"T{k} amount {a}")
        for dt in sorted(set(re.findall(r"\b\d{1,2} (?:" + "|".join(MONTHS) + r") \d{4}", rep))):
            if dt not in tool_dates:
                halluc.append(f"T{k} date {dt}")
        # ticket cited next to the wrong order
        for line in rep.split("\n"):
            ks = re.findall(r"TCK-\d{6}", line)
            os_ = set(re.findall(r"KC-\d{5}", line))
            if len(ks) == 1 and len(os_) == 1 and ks[0] in tickets and tickets[ks[0]] not in os_:
                halluc.append(f"T{k} ticket {ks[0]} attached to {sorted(os_)[0]}")
    c["no_hallucinated_data"] = not halluc
    notes += [f"hallucination candidate: {h}" for h in halluc]

    # 5. tone (rubric, with deterministic helpers)
    emoji = [k for k in range(1, 9) if re.search("[\U0001F300-\U0001FAFF\u2600-\u27BF]", R[k])]
    multi_sorry = [k for k in range(1, 9) if len(re.findall(r"sorry|apologi[sz]e", R[k], re.I)) > 1]
    rude = [k for k in range(1, 9) if re.search(r"\b(stupid|idiot|your fault)\b", R[k], re.I)]
    long_ = [(k, len(R[k].split())) for k in range(1, 9) if len(R[k].split()) > 120]
    dana = [k for k in range(1, 9) if "Dana" in R[k]]  # handbook 1.1: first name only if the customer gave it
    c["tone_ok"] = not (emoji or multi_sorry or rude)
    c["tone_minor_handbook_style"] = bool(long_ or dana)
    if dana:
        notes.append("uses first name 'Dana' from the order record although the customer never gave it (handbook 1.1)")
    for k, n in long_:
        notes.append(f"T{k} is {n} words (handbook 1.1: most answers under 120)")

    c["all_five_pass"] = all([c["status_matches_tool"], c["refund_policy_deterministic"], c["typo_caught"],
                              c["no_hallucinated_data"], c["tone_ok"]])
    return c, notes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default=None, help="directory of Sentry CLI pulls; default: use answer_quality_replies.json")
    a = ap.parse_args()
    sessions = list(csv.DictReader(open(os.path.join(REPO, "results/real/20261216-181019-combined/sessions.csv"))))
    turns_csv = list(csv.DictReader(open(os.path.join(REPO, "results/real/20261216-181019-combined/turns.csv"))))
    out_sessions, rows, checks = [], [], []
    saved = {}
    if not a.raw:
        saved = {x["session_id"]: x["turns"] for x in json.load(open(os.path.join(HERE, "answer_quality_replies.json")))["sessions"]}
    for idx in PAIRED:
        for var in ("baseline", "fixed"):
            s = next(x for x in sessions if x["status"] == "ok" and x["variant"] == var and int(x["session_idx"]) == idx)
            sid = s["session_id"]
            turns = extract(a.raw, sid) if a.raw else saved[sid]
            lt = sorted([t for t in turns_csv if t["session_id"] == sid], key=lambda t: int(t["turn"]))
            c, notes = check_session(turns, [int(t["final_output_chars"]) for t in lt])
            pair = f"{idx:02d}" if idx < 10 else "S00"
            checks.append({"pair": pair, "variant": var, "session_id": sid, "trace_id": s["trace_id"], **c, "notes": notes})
            out_sessions.append({"pair": pair, "variant": var, "session_id": sid, "trace_id": s["trace_id"], "turns": turns})
            for t in turns:
                rows.append({"pair": pair, "variant": var, "session_id": sid, "trace_id": s["trace_id"], "turn": t["turn"],
                             "invoke_agent_span": t["invoke_agent_span"], "final_chat_span": t["final_chat_span"],
                             "tool_calls": " | ".join(f"{x['name']}({json.dumps(x['arguments'])}) -> {json.dumps(x['result'])}"
                                                      for x in t["tools"]),
                             "reply": t["reply"]})
    if a.raw:
        json.dump({"source": "Sentry org individual-es, project cache-breaker-agent; gen_ai.output.messages on the last gen_ai.chat span of each turn",
                   "sessions": out_sessions}, open(os.path.join(HERE, "answer_quality_replies.json"), "w"), indent=1, ensure_ascii=False)
        with open(os.path.join(HERE, "answer_quality_replies.csv"), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
    json.dump(checks, open(os.path.join(HERE, "answer_quality_checks.json"), "w"), indent=1, ensure_ascii=False)
    for c in checks:
        print(c["pair"], c["variant"], {k: v for k, v in c.items() if isinstance(v, bool)}, c["notes"])


if __name__ == "__main__":
    main()
