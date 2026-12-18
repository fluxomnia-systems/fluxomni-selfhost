"""Inspect a disposable local lab. Readiness is not media delivery proof."""
import argparse
import getpass
import json
import re
import sys
import warnings
from pathlib import Path
from urllib.error import URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class InspectionError(Exception):
    pass


def inspect(port, route_id, restricted_route_id=None, session=None):
    if session is not None and not re.fullmatch(r"[A-Za-z0-9._~+/%=-]+", session):
        raise InspectionError("Invalid session cookie value.")
    if session is not None and (not restricted_route_id or route_id == restricted_route_id):
        raise InspectionError("Named mode requires a distinct restricted route ID.")
    opener = build_opener(ProxyHandler({}), NoRedirect())
    base = f"http://127.0.0.1:{port}/api"
    headers = {"Content-Type": "application/json"}
    if session is not None:
        headers["Cookie"] = f"fluxomni_session={session}"

    def request(path="", query=None):
        data = None if query is None else json.dumps(
            {"query": query, "variables": {"id": route_id}}
        ).encode()
        with opener.open(Request(base + path, data, headers), timeout=10) as response:
            result = json.load(response)
        if result.get("errors"):
            raise InspectionError("GraphQL inspection failed. Check access and schema.")
        return result

    status = request("/auth/status")
    if session is not None:
        if not (status.get("authenticated") is True
                and status.get("authRequired") is True
                and status.get("currentUser")):
            raise InspectionError("A named session on an authentication-required lab is required.")
        mode = "named"
    else:
        if status.get("authRequired") is not False or status.get("currentUser"):
            raise InspectionError("Open-fixture mode requires an unauthenticated local lab.")
        mode = "open fixture (not secured)"

    # Check visibility before asking for route-specific evidence. The restricted
    # ID must belong to a real fixture route, established by the lab operator.
    payload = request(query="query { routes { allRoutes { id } } }")
    visible = {route["id"] for route in payload["data"]["routes"]["allRoutes"]}
    if route_id not in visible:
        raise InspectionError("The permitted route is not visible.")
    if restricted_route_id is not None and restricted_route_id in visible:
        raise InspectionError("The restricted fixture route is visible.")

    query = """query Inspect($id: RouteId!) {
      routes {
        readiness(id: $id, input: {intent: PLAYLIST}) {
          evaluatedAt validUntil readyToAttempt findings { code status message preventsAttempt }
        }
      }
    }"""
    report = request(query=query)["data"]["routes"]["readiness"]
    print(f"Session: {mode}")
    print("Permitted fixture route is visible.")
    if restricted_route_id is not None:
        print("Restricted fixture route is absent from the route list.")
    print("Playlist readiness (not media delivery):", {
        "evaluatedAt": report["evaluatedAt"],
        "validUntil": report["validUntil"],
        "readyToAttempt": report["readyToAttempt"],
        "blockingCodes": [item["code"] for item in report["findings"] if item["preventsAttempt"]],
    })

    docs = Path(__file__).resolve().parents[2] / "docs/src"
    regular = "\n".join(p.read_text() for p in docs.rglob("*.md")
                        if p.relative_to(docs).parts[0] not in {"ai", "agent-context"})
    distilled = (docs / "llms-full.txt").read_text()
    terms = ["/api/auth/status", "routes.allRoutes", "evaluatedAt", "validUntil",
             "readyToAttempt", "preventsAttempt"]
    for name, text in [("guides", regular), ("distilled", distilled)]:
        missing = [term for term in terms if term not in text]
        print(f"{name} terminology:", ", ".join(missing) if missing else "all terms present")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--route-id", required=True)
    parser.add_argument("--restricted-route-id")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--open-fixture", action="store_true")
    mode.add_argument("--named-session", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    if args.named_session and (not args.restricted_route_id or args.route_id == args.restricted_route_id):
        parser.error("--named-session requires a distinct --restricted-route-id")
    if args.open_fixture and args.restricted_route_id:
        parser.error("--restricted-route-id is only supported with --named-session")
    try:
        session = None
        if args.named_session:
            if sys.stdin.isatty():
                with warnings.catch_warnings():
                    warnings.simplefilter("error", getpass.GetPassWarning)
                    session = getpass.getpass("Fluxomni session cookie value: ")
            else:
                session = sys.stdin.readline().rstrip("\r\n")
        inspect(args.port, args.route_id, args.restricted_route_id, session)
    except InspectionError as exc:
        parser.exit(1, f"{exc}\n")
    except (OSError, EOFError, ValueError, KeyError, TypeError, URLError, getpass.GetPassWarning):
        parser.exit(1, "Local lab inspection failed. Check session, lab availability and schema.\n")


if __name__ == "__main__":
    main()
