"""Refresh the committed, compact research figure data from immutable repository files."""
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import statistics
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
PROJECTS = {p["id"]: p for p in json.loads((HERE.parent / "config/projects.json").read_text(encoding="utf-8"))["projects"]}


def raw(key, file_path):
    project = PROJECTS[key]
    repo = project["repo"]
    commit = project["source"].split("/blob/")[1].split("/")[0]
    url = f"https://raw.githubusercontent.com/Vlastimir0500/{repo}/{commit}/{file_path}"
    with urlopen(Request(url, headers={"User-Agent":"Vlastimir-profile-research-figures"}), timeout=45) as response:
        return response.read()


def rows(key, path):
    return list(csv.DictReader(io.StringIO(raw(key, path).decode("utf-8-sig"))))


def book_metrics(recording):
    """Ten-second candles, signed L1 OFI and an illustrative buy-intensity kernel."""
    checksum = hashlib.sha256(recording).hexdigest()
    events = [json.loads(line) for line in recording.splitlines()]
    initial = events[0]["data"]
    bids = {float(p):float(q) for p,q in initial["bids"]}
    asks = {float(p):float(q) for p,q in initial["asks"]}
    previous_id = initial["lastUpdateId"]
    start = min(e["data"]["E"] for e in events if e["type"] != "snapshot")
    bins = {}
    buy_times = []
    for event in events[1:]:
        message = event["data"]
        index = (message["E"] - start) // 10_000
        current = bins.setdefault(index, {"trades":[], "ofi":0.0})
        if event["type"] == "trade":
            current["trades"].append((message["T"],message["t"],float(message["p"])))
            if not message["m"]:
                buy_times.append((message["E"]-start)/1000)
            continue
        if message["u"] <= previous_id:
            continue
        if not message["U"] <= previous_id + 1 <= message["u"]:
            raise ValueError("Gap in archived depth stream")
        old_bid, old_ask = max(bids), min(asks)
        old_bq, old_aq = bids[old_bid], asks[old_ask]
        for side, updates in ((bids,message["b"]),(asks,message["a"])):
            for p,q in updates:
                price,size = float(p),float(q)
                if size:
                    side[price] = size
                else:
                    side.pop(price,None)
        previous_id = message["u"]
        bid, ask = max(bids), min(asks)
        current["ofi"] += ((bid >= old_bid)*bids[bid] - (bid <= old_bid)*old_bq
                           - (ask <= old_ask)*asks[ask] + (ask >= old_ask)*old_aq)
    buy_times.sort()
    output, pos, kernel, prev = [],0,0.0,0.0
    for i in sorted(bins):
        endpoint=(i+1)*10
        while pos<len(buy_times) and buy_times[pos]<endpoint:
            now=buy_times[pos]
            kernel=kernel*math.exp(-(now-prev)/3)+0.08
            prev=now
            pos+=1
        trades=sorted(bins[i]["trades"])
        prices=[p for _,_,p in trades]
        candle=[prices[0],max(prices),min(prices),prices[-1]] if prices else None
        output.append([i,candle,round(bins[i]["ofi"],4),round(0.4+kernel*math.exp(-(endpoint-prev)/3),4)])
    return {"sha256":checksum,"start_ms":start,"seconds_per_bin":10,"bins":output}


def main():
    prefix="results/water/biochar_ec/adaptive_drst_final/"
    predictions=rows("drst",prefix+"secondary_effluent_target_predictions.csv")
    ranks=[statistics.quantiles([float(row[key]) for row in predictions],n=100,method="inclusive")
           for key in ("strict_predicted_risk","absolute_error")]
    from bisect import bisect_right
    points=[[bisect_right(edges,float(row[key])) for edges,key in zip(ranks,("strict_predicted_risk","absolute_error"))]
            for row in predictions]
    selective=rows("drst",prefix+"secondary_effluent_selective_curve.csv")
    qselect=rows("qselect","results/FINAL_TABLE_TEST_BENCHMARK.csv")
    greeks=rows("greeks","results/digital_delta_summary.csv")
    result={
        "drst":{"risk_error_percentiles":points,
                "selective":[[float(row["coverage"]),float(row["mae"])] for row in selective]},
        "qselect":{"features":qselect[0]["selected_features"].split("|"),
                   "selected":next(row["selected_features"].split("|") for row in qselect if row["method"]=="QAOA-4"),
                   "test_f1":{row["method"]:float(row["f1"]) for row in qselect}},
        "greeks":{"digital_delta_rmse":{row["method"]:float(row["rmse"]) for row in greeks if row["method"] in ("PathwiseAD","LRM")}},
        "hawkes":book_metrics(raw("hawkes","data/live/capture_04.jsonl")),
        "morph":json.loads(raw("morph","examples/morph_x_pulse_link_challenge.json")),
    }
    target=HERE/"project_data"/"observations.json"
    target.write_text(json.dumps(result, ensure_ascii=False, separators=(",",":"))+"\n",encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
