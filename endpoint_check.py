import requests
import time
import json
from datetime import datetime


def check_endpoint(method, url, headers=None, payload=None, timeout=10):
    """
    Validates a REST API endpoint and returns status, response time, and result.
    """
    start_time = time.time()
    try:
        response = requests.request(
            method=method.upper(),
            url=url,
            headers=headers or {"Content-Type": "application/json"},
            json=payload,
            timeout=timeout
        )
        elapsed = round((time.time() - start_time) * 1000, 2)  # ms
        return {
            "url": url,
            "method": method.upper(),
            "status_code": response.status_code,
            "response_time_ms": elapsed,
            "result": "PASS" if response.status_code < 400 else "FAIL",
            "error": None
        }
    except requests.exceptions.ConnectionError:
        return {
            "url": url,
            "method": method.upper(),
            "status_code": None,
            "response_time_ms": None,
            "result": "FAIL",
            "error": "Connection Error"
        }
    except requests.exceptions.Timeout:
        return {
            "url": url,
            "method": method.upper(),
            "status_code": None,
            "response_time_ms": None,
            "result": "FAIL",
            "error": "Timeout"
        }
    except Exception as e:
        return {
            "url": url,
            "method": method.upper(),
            "status_code": None,
            "response_time_ms": None,
            "result": "FAIL",
            "error": str(e)
        }


def run_checks(endpoints):
    """
    Runs validation checks on a list of endpoints and returns results.
    """
    results = []
    for ep in endpoints:
        result = check_endpoint(
            method=ep.get("method", "GET"),
            url=ep["url"],
            headers=ep.get("headers"),
            payload=ep.get("payload"),
            timeout=ep.get("timeout", 10)
        )
        results.append(result)
        status = result["result"]
        time_ms = result["response_time_ms"]
        print(f"[{status}] {result['method']} {result['url']} | "
              f"Status: {result['status_code']} | Time: {time_ms}ms | "
              f"Error: {result['error']}")
    return results


def generate_report(results, output_file="report.json"):
    """
    Generates a pass/fail report and saves to a JSON file.
    """
    total = len(results)
    passed = sum(1 for r in results if r["result"] == "PASS")
    failed = total - passed

    report = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "summary": {
            "total": total,
            "passed": passed,
            "failed": failed,
            "pass_rate": f"{round((passed / total) * 100, 2)}%" if total > 0 else "0%"
        },
        "results": results
    }

    with open(output_file, "w") as f:
        json.dump(report, f, indent=4)

    print(f"\n{'='*50}")
    print(f"REPORT SUMMARY")
    print(f"{'='*50}")
    print(f"Total   : {total}")
    print(f"Passed  : {passed}")
    print(f"Failed  : {failed}")
    print(f"Pass Rate: {report['summary']['pass_rate']}")
    print(f"Report saved to: {output_file}")
    print(f"{'='*50}")

    return report


if __name__ == "__main__":
    # Load endpoints from config
    with open("endpoints.json", "r") as f:
        endpoints = json.load(f)

    print(f"Running checks on {len(endpoints)} endpoints...\n")
    results = run_checks(endpoints)
    generate_report(results, output_file="report.json")
