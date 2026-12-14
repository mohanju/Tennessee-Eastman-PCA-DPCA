"""Cross-check exported scores with a separate row-by-row alarm counter."""
import argparse
import csv
import json
import math
from pathlib import Path


def read(folder, name):
    """Keep CSV values as strings so blank delays can be distinguished from zero."""
    with (folder / name).open(encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def require(actual, expected, label):
    if actual != expected:
        raise ValueError(f"{label}: expected {expected}, got {actual}")


def check(folder):
    """Reconstruct all 48 persistence rows without calling the model or NumPy."""
    protocol = json.loads((folder / "protocol.json").read_text(encoding="utf-8"))
    policies = read(folder, "persistence.csv")
    require(len(policies), 48, "number of policies")
    for rule in policies:
        fault, name, k = int(rule["fault"]), rule["model"], int(rule["consecutive"])
        limit = protocol["models"][name]["q_limit"]
        scores = read(folder, f"fault_{fault:02}_scores.csv")
        require(len(scores), 958, "score count")
        run, pre, post, delay, live = 0, 0, 0, "", ""
        for sample, item in enumerate(scores, 3):
            require(int(item["sample"]), sample, "index")
            require(int(item["minutes_from_onset"]), (sample-161)*3, "time")
            require(int(item["fault_active"]), int(sample >= 161), "onset")
            q = float(item[name+"_Q"])
            if not math.isfinite(q) or q < 0:
                raise ValueError("Invalid Q statistic")
            require(int(item[name+"_alarm"]), int(q > limit), "alarm")
            run = run+1 if q > limit else 0
            if run < k:
                continue
            if sample < 161:
                pre += 1
            else:
                post += 1
                if live == "":
                    live = str((sample-161)*3)
                if delay == "" and sample-k+1 >= 161:
                    delay = str((sample-161)*3)
        require(rule["pre_alarms"], str(pre), "false alarms")
        require(rule["fault_alarms"], str(post), "detections")
        require(rule["delay_min"], delay, "confirmation")
        require(rule["live_delay_min"], live, "live delay")
    print("PASS: 48 persistence settings reconstructed from six score files.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    check(parser.parse_args().run)
