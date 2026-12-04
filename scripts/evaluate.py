"""Evaluate the assistant on reference questions, against the running API.

Usage:
    python scripts/evaluate.py --api-key change-me
    python scripts/evaluate.py --url http://localhost:8000 --api-key change-me

Each question has the answer we expect (any of the listed strings must appear
in the answer). "NOT_FOUND" means the assistant must say it does not know.
Only the standard library is used, so no install is needed.
"""

import argparse
import json
import sys
import urllib.request

NOT_FOUND = "I could not find this information"

CASES = [
    ("Quel est le délai de prise en charge pour une criticité haute ?", ["15"]),
    ("What AbuseIPDB confidence score is considered malicious?", ["75"]),
    ("Dans quel délai faut-il notifier une fuite de données personnelles ?", ["72"]),
    ("Quelle valeur de maxretry est recommandée pour fail2ban ?", ["5"]),
    ("A user entered his password on a phishing page. What must I do?", ["reset", "MFA", "revoke"]),
    ("Comment configurer un cluster Kubernetes ?", ["NOT_FOUND"]),
]


def ask(url: str, api_key: str, question: str) -> dict:
    request = urllib.request.Request(
        f"{url}/ask",
        data=json.dumps({"question": question}).encode(),
        headers={"Content-Type": "application/json", "X-API-Key": api_key},
    )
    with urllib.request.urlopen(request, timeout=180) as response:
        return json.load(response)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--api-key", required=True)
    args = parser.parse_args()

    passed = 0
    for question, expected in CASES:
        result = ask(args.url, args.api_key, question)
        answer = result["answer"]
        if expected == ["NOT_FOUND"]:
            ok = NOT_FOUND in answer
        else:
            ok = NOT_FOUND not in answer and any(e.lower() in answer.lower() for e in expected)
        passed += ok
        print(f"[{'PASS' if ok else 'FAIL'}] {question}")
        print(f"        expected: {expected}")
        print(f"        answer:   {answer[:200]}")
        print(f"        steps:    {result['steps']}\n")

    print(f"Score: {passed}/{len(CASES)}")
    return 0 if passed == len(CASES) else 1


if __name__ == "__main__":
    sys.exit(main())
