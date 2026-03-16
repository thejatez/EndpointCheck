import pytest
import json
from endpoint_check import check_endpoint, generate_report


# ── Unit Tests ────────────────────────────────────────────────────────────────

class TestCheckEndpoint:

    def test_get_valid_endpoint(self):
        result = check_endpoint("GET", "https://jsonplaceholder.typicode.com/posts/1")
        assert result["result"] == "PASS"
        assert result["status_code"] == 200
        assert result["response_time_ms"] is not None

    def test_post_valid_endpoint(self):
        result = check_endpoint(
            "POST",
            "https://jsonplaceholder.typicode.com/posts",
            payload={"title": "Test", "body": "Body", "userId": 1}
        )
        assert result["result"] == "PASS"
        assert result["status_code"] == 201

    def test_invalid_endpoint_returns_fail(self):
        result = check_endpoint("GET", "https://jsonplaceholder.typicode.com/posts/999999")
        assert result["result"] == "FAIL"
        assert result["status_code"] == 404

    def test_connection_error_returns_fail(self):
        result = check_endpoint("GET", "http://localhost:9999/nonexistent")
        assert result["result"] == "FAIL"
        assert result["error"] is not None

    def test_response_time_tracked(self):
        result = check_endpoint("GET", "https://jsonplaceholder.typicode.com/posts/1")
        assert result["response_time_ms"] > 0

    def test_method_stored_correctly(self):
        result = check_endpoint("get", "https://jsonplaceholder.typicode.com/posts/1")
        assert result["method"] == "GET"


class TestGenerateReport:

    def test_report_summary_counts(self, tmp_path):
        results = [
            {"url": "http://a.com", "method": "GET", "status_code": 200, "response_time_ms": 100, "result": "PASS", "error": None},
            {"url": "http://b.com", "method": "GET", "status_code": 404, "response_time_ms": 50,  "result": "FAIL", "error": None},
            {"url": "http://c.com", "method": "GET", "status_code": 200, "response_time_ms": 80,  "result": "PASS", "error": None},
        ]
        report_file = tmp_path / "test_report.json"
        report = generate_report(results, output_file=str(report_file))
        assert report["summary"]["total"] == 3
        assert report["summary"]["passed"] == 2
        assert report["summary"]["failed"] == 1
        assert report["summary"]["pass_rate"] == "66.67%"

    def test_report_file_created(self, tmp_path):
        results = [
            {"url": "http://a.com", "method": "GET", "status_code": 200, "response_time_ms": 100, "result": "PASS", "error": None},
        ]
        report_file = tmp_path / "report.json"
        generate_report(results, output_file=str(report_file))
        assert report_file.exists()
        with open(report_file) as f:
            data = json.load(f)
        assert "summary" in data
        assert "results" in data
