"""Module 6 - Season simulator: replay a season against a hidden truth.

The guesser is an approximation, so the simulation draws each field's TRUE ripe day around the guess
(normal noise, sigma `sim_truth_sigma_days`) and plays the season day by day:

  baseline   today's practice: requests served first come first served; a combine only works a
             field that is really ripe (the operator sees it on the spot).
  optimized  every `commit` days the planner re-plans the next week with what it knows that morning:
             the guess as of that day (weather known up to then, climate normals after), plus
             - fields found not ripe when a combine came (wasted work; the operator reports the true day),
             - with the real queue ON (the farmers' own knowledge):
               * claims: a share `sim_claim_probability` of farmers report the day their field ripens
                 (proof needed, accepted after `sim_proof_delay_days`, when it is more than
                 `proof_threshold_days` before the guess); for a later field they say so near the guess;
               * replies: a farmer told "combine tomorrow" answers "not ripe yet" with probability
                 `sim_reply_probability`, and the planner re-plans before sending the combine.

Everything is scored on the truth: grain lost, the promise, combine work wasted on unripe fields,
road km, and the collection-centre queues for the grain actually harvested.
Output: KPIs + one frame per day (where each combine is and what it does, each field's state).
"""
from __future__ import annotations

import random
import time
from datetime import date, timedelta

from .allocator import _solve_window, _split
from .baseline import plan_baseline
from .planning import UNIT, Result, build_problem, combine_schedule, kpis
from .readiness import predict_all
from .slots import plan_slots


def _shift(pred: dict, ripe: date) -> dict:
    p = dict(pred)
    width = date.fromisoformat(pred["ready_to"]) - date.fromisoformat(pred["ready_from"])
    p["ready_from"], p["ready_to"] = ripe.isoformat(), (ripe + width).isoformat()
    return p


def simulate(scenario: dict, s: dict, policy: str = "optimized", seed: int = 1, proofs: bool = True,
             time_limit_s: float | None = None, workers: int = 4, window: int = 7, commit: int = 2,
             progress=None) -> dict:
    t0 = time.time()
    rng = random.Random(f"sim:{seed}")
    fields = scenario["fields"]
    guess_full = predict_all(fields, scenario["weather"], s)              # what a perfect-weather guess says
    truth = {}
    for f in fields:
        g = date.fromisoformat(guess_full[f["id"]]["ready_from"])
        noise = max(-3 * s["sim_truth_sigma_days"], min(3 * s["sim_truth_sigma_days"], rng.gauss(0, s["sim_truth_sigma_days"])))
        truth[f["id"]] = g + timedelta(days=round(noise))
    claims = {f["id"]: rng.random() < s["sim_claim_probability"] for f in fields}
    replies = {f["id"]: rng.random() < s["sim_reply_probability"] for f in fields}
    truth_preds = {fid: _shift(guess_full[fid], d) for fid, d in truth.items()}
    prob_true = build_problem(scenario, truth_preds, s)
    days, d0, d_end = prob_true.days, prob_true.days[0], prob_true.days[-1]

    if policy == "baseline":
        res = plan_baseline(prob_true)
        wasted_u, info = {}, {"name": "first come first served (on the true ripe days)"}
        knowledge_log = []
    else:
        res, wasted_u, info, knowledge_log = _run_optimized(scenario, s, prob_true, truth, claims, replies, proofs, d0, d_end,
                                                            time_limit_s, workers, window, commit, progress)
    k = kpis(prob_true, res)
    mach = {m.id: m for m in prob_true.machines}
    hours = sum(u / mach[cid].cap_u * s["work_hours_per_day"] for (cid, _d), u in wasted_u.items())
    k["combine_idle_hours"] = round(hours, 1)                 # work planned on fields that were not ripe yet
    sched = combine_schedule(prob_true, res)
    sl = plan_slots(sched, scenario, s, "baseline" if policy == "baseline" else "optimized", d0, workers)
    k.update(sl["kpis"])
    errors = [abs((date.fromisoformat(guess_full[fid]["ready_from"]) - truth[fid]).days) for fid in truth]
    k["guess_mean_error_days"] = round(sum(errors) / len(errors), 2)
    k["fields_with_claims"] = sum(1 for e in knowledge_log if e["kind"] == "claim")
    k["replies_not_ripe"] = sum(1 for e in knowledge_log if e["kind"] == "reply_not_ripe")
    return {"policy": policy, "seed": seed, "proofs": proofs, "kpis": k, "solver": info,
            "time_s": round(time.time() - t0, 1),
            "frames": _frames(prob_true, res, truth, wasted_u, scenario, sl["slots"], days),
            "knowledge": knowledge_log}


def _run_optimized(scenario, s, prob_true, truth, claims, replies, proofs, d0, d_end, time_limit_s, workers,
                   window, commit, progress):
    days = prob_true.days
    known: dict[str, date] = dict(truth) if s.get("sim_foresight") else {}   # ripe days learned (claims, proofs, failed visits)
    log = []
    remaining = {j.id: j.area_u for j in prob_true.jobs}
    loc = {m.id: m.home for m in prob_true.machines}
    true_jobs = {j.id: j for j in prob_true.jobs}
    records, location, wasted = [], {m.id: {} for m in prob_true.machines}, {}
    steps = list(range(0, len(days), commit))
    per_window = max(2.0, time_limit_s / len(steps)) if time_limit_s else s["solver_seconds_per_window"]
    prev, stages_all = None, []
    for n, i in enumerate(steps):
        today = days[i]
        # what the planner knows this morning: the guess as of today, plus what it has learned
        preds = predict_all(scenario["fields"], scenario["weather"], s, as_of=today)
        if proofs:
            for fid, ripe in truth.items():
                if fid in known or not claims[fid]:
                    continue
                guess = date.fromisoformat(preds[fid]["ready_from"])
                needs_proof = (guess - ripe).days > s["proof_threshold_days"]
                if ripe <= guess and today >= ripe + timedelta(days=s["sim_proof_delay_days"] if needs_proof else 0):
                    known[fid] = ripe                                  # "my field is ripe" (with proof if far from the guess)
                elif ripe > guess and today >= guess - timedelta(days=2):
                    known[fid] = ripe                                  # "not before this date" (accepted at once)
                else:
                    continue
                log.append({"day": today.isoformat(), "field_id": fid, "kind": "claim", "proof": needs_proof,
                            "ripe": ripe.isoformat()})
        preds = {fid: (_shift(p, known[fid]) if fid in known else p) for fid, p in preds.items()}
        prob_k = build_problem(scenario, preds, s, date_from=d0, date_to=d_end)
        win = prob_k.days[i:i + window]
        amounts, wloc, arrived, stages = _solve_window(prob_k, win, remaining, loc, per_window, workers, prev_plan=prev)
        if proofs:        # farmers told "combine tomorrow" answer "not ripe yet": learn it and re-plan once
            told = {fid for (fid, t) in amounts if t < commit and win[t] < truth[fid] and replies[fid] and fid not in known}
            if told:
                for fid in told:
                    known[fid] = truth[fid]
                    log.append({"day": today.isoformat(), "field_id": fid, "kind": "reply_not_ripe", "ripe": truth[fid].isoformat()})
                preds = {fid: (_shift(p, known[fid]) if fid in known else p) for fid, p in preds.items()}
                prob_k = build_problem(scenario, preds, s, date_from=d0, date_to=d_end)
                amounts, wloc, arrived, stages = _solve_window(prob_k, win, remaining, loc, per_window, workers, prev_plan=None)
        stages_all.append(stages)
        for t, d in enumerate(win[:commit]):
            for r in _split(prob_k, d, t, amounts, wloc, arrived):
                j = true_jobs[r["field_id"]]
                if d in j.ok_days:                                     # really ripe and dry: harvested
                    records.append(r)
                    remaining[r["field_id"]] -= r["u"]
                else:                                                  # not ripe yet: the work is wasted
                    wasted[r["combine_id"], d] = wasted.get((r["combine_id"], d), 0) + r["u"]
                    if r["field_id"] not in known and d < truth[r["field_id"]]:
                        known[r["field_id"]] = truth[r["field_id"]]
                        log.append({"day": d.isoformat(), "field_id": r["field_id"], "kind": "found_not_ripe",
                                    "ripe": truth[r["field_id"]].isoformat()})
            for m in prob_true.machines:
                location[m.id][d] = wloc[m.id][d]
                loc[m.id] = wloc[m.id][d]
        later = win[commit:]
        prev = {"days": set(later), "location": wloc,
                "amounts": {(fid, win[t]): u for (fid, t), u in amounts.items() if win[t] in later and fid in remaining}}
        if progress:
            progress((n + 1) / len(steps))
    info = {"name": "rolling re-plan on what is known each morning", "windows": len(steps),
            "seconds_per_window": round(per_window, 1), "proofs": proofs}
    return Result("optimized", records, location, info), wasted, info, log


def _frames(prob, res: Result, truth: dict, wasted: dict, scenario: dict, slots: list, days: list) -> list[dict]:
    """One frame per day: combines (commune, position, status), fields (state), centres (loads, waiting)."""
    pos = prob.communes
    done_by_day: dict = {}
    for r in res.records:
        done_by_day.setdefault(r["date"], []).append(r)
    harvested = {j.id: 0 for j in prob.jobs}
    area = {j.id: j.area_u for j in prob.jobs}
    frames = []
    for d in days:
        working = {r["combine_id"] for r in done_by_day.get(d, [])}
        for r in done_by_day.get(d, []):
            harvested[r["field_id"]] += r["u"]
        combines = []
        for m in prob.machines:
            k = res.location[m.id].get(d, m.home)
            status = ("broken" if d in m.down else "harvesting" if m.id in working
                      else "wasted_trip" if (m.id, d) in wasted else "idle")
            combines.append({"id": m.id, "commune": k, "coords": list(pos[k]), "status": status})
        fstate = []
        for j in prob.jobs:
            if harvested[j.id] >= area[j.id]:
                st = "harvested"
            elif harvested[j.id] > 0:
                st = "harvesting"
            elif d >= truth[j.id]:
                st = "ripe_waiting"
            else:
                st = "growing"
            fstate.append({"id": j.id, "status": st})
        today_slots = [x for x in slots if x["start"][:10] == d.isoformat()]
        centres = {}
        for x in today_slots:
            c = centres.setdefault(x["centre_id"], {"id": x["centre_id"], "loads": 0, "waiting_minutes": 0})
            c["loads"] += 1
            c["waiting_minutes"] += x["wait_minutes"]
        frames.append({"t": d.isoformat(), "combines": combines, "fields": fstate, "centres": list(centres.values()),
                       "harvested_t": round(sum(harvested[j.id] / UNIT * j.yield_t_ha for j in prob.jobs), 1)})
    return frames
