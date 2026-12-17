"""Probe local services without changing the policy unless explicitly requested."""
import argparse
import json
from urllib.request import Request, urlopen


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--with-goal", action="store_true", help="replace the current goal with gallery")
    args = parser.parse_args()
    base = "http://127.0.0.1:"
    with urlopen(base + "18000/interactive.html", timeout=5) as response:
        print("console", response.status)
    with urlopen(base + "18765/api/status", timeout=5) as response:
        print("bridge", json.load(response)["service"])
    with urlopen(base + "8780/health", timeout=5) as response:
        health = json.load(response)
        if not health.get("ok"):
            raise SystemExit(f"Unhealthy policy: {health}")
        print("policy", health)
    if args.with_goal:
        request = Request(base + "8780/api/goal", b'{"node":"gallery"}',
                          {"Content-Type": "application/json"})
        with urlopen(request, timeout=5) as response:
            print("goal", json.load(response))


if __name__ == "__main__":
    main()
