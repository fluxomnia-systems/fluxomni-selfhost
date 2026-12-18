"""Compare documented API evidence with read-only observations on a local lab."""
import argparse
import json
from pathlib import Path
from urllib.request import Request, urlopen

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--port", type=int, required=True)
parser.add_argument("--route-id", required=True)
args = parser.parse_args()
base = f"http://127.0.0.1:{args.port}/api"
docs = Path(__file__).resolve().parents[2] / "docs/src"
regular = "\n".join(p.read_text() for p in docs.rglob("*.md")
                    if p.relative_to(docs).parts[0] not in {"ai", "agent-context"})
distilled = (docs / "llms-full.txt").read_text()


def observe(task, terms, result):
    print(task, result)
    for name, text in [("guides", regular), ("distilled", distilled)]:
        missing = [term for term in terms if term not in text]
        print(" ", name, "missing " + ", ".join(missing) if missing else "all terms present")


with urlopen(base + "/auth/status", timeout=10) as response:
    session = json.load(response)
observe("Session", ["/api/auth/status"], {"authenticated": session["authenticated"]})
query = """query Inspect($id: RouteId!) {
  routes {
    allRoutes { id }
    readiness(id: $id, input: {intent: PLAYLIST}) {
      evaluatedAt validUntil readyToAttempt findings { code status message preventsAttempt }
    }
  }
  fleet { mediaNodes { state acceptsNewWork assignedRouteCount
    assignedRoutes { id desiredState { assignmentEpoch appliedEpoch manifestDeliveryState } }
  } }
}"""
payload = json.dumps({"query": query, "variables": {"id": args.route_id}}).encode()
with urlopen(Request(base, payload, {"Content-Type": "application/json"}), timeout=10) as response:
    result = json.load(response)
if result.get("errors"):
    raise SystemExit("Inspection failed. Check access and the running API schema.")
data = result["data"]
routes = data["routes"]
if not any(route["id"] == args.route_id for route in routes["allRoutes"]):
    raise SystemExit("The requested route is not visible.")
observe("Route lookup", ["routes.allRoutes"], "visible")
observe("Fleet", ["fleet.mediaNodes", "acceptsNewWork", "assignedRouteCount"],
        [{key: value for key, value in node.items() if key != "assignedRoutes"}
         for node in data["fleet"]["mediaNodes"]])
for node in data["fleet"]["mediaNodes"]:
    for route in node["assignedRoutes"]:
        if route["id"] == args.route_id:
            observe("Delivery", ["assignmentEpoch", "appliedEpoch", "manifestDeliveryState"],
                    route["desiredState"])
report = routes["readiness"]
observe("Playlist", ["evaluatedAt", "validUntil", "readyToAttempt", "preventsAttempt", "message"],
        {"ready": report["readyToAttempt"], "blockers": [
            (item["code"], item["message"]) for item in report["findings"] if item["preventsAttempt"]]})
