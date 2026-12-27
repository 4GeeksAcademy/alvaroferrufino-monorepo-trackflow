import csv
import io
import os
from types import SimpleNamespace
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
import time
from unittest.mock import patch

from fastapi.testclient import TestClient

from packages.incident_analyzer.exporter import export_metrics
from packages.incident_analyzer.metrics import calculate_metrics
from packages.incident_analyzer.parser import parse_incidents
from services.api.main import allowed_origins, app, celery_app
from services.tasks.incident_analysis import analyze_incident_file

ROOT = Path(__file__).resolve().parents[3]
SAMPLE = ROOT / "scripts/incidents-trackflow.csv"


class IncidentsApiTests(unittest.TestCase):
    def test_allowed_origins_are_explicit(self):
        environment = {
            "CODESPACE_NAME": "trackflow-test",
            "GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN": "app.github.dev",
            "TRACKFLOW_CORS_ORIGINS": "https://trackflow.example:3000, *",
        }
        with patch.dict(os.environ, environment, clear=True):
            origins = allowed_origins()
        self.assertIn("https://trackflow-test-3000.app.github.dev", origins)
        self.assertIn("https://trackflow.example:3000", origins)
        self.assertNotIn("*", origins)
        self.assertNotIn("https://otro-3000.app.github.dev", origins)

    def setUp(self):
        self.task_results = {}
        self.submission_patch = patch(
            "services.api.main.analyze_incident_file.apply_async")
        self.submit_task = self.submission_patch.start()
        self.submit_task.side_effect = self._run_task_synchronously
        self.result_patch = patch(
            "services.api.main.AsyncResult", side_effect=self._get_task_result)
        self.result_patch.start()
        import os
        os.environ.setdefault("TRACKFLOW_SECRET_KEY",
                              "test-only-secret-key-that-is-long-enough")
        os.environ.setdefault("TRACKFLOW_AUTH_DB",
                              "/tmp/trackflow-incident-auth-tests.json")
        from services.api.auth_service import create_user
        from services.api.auth_models import UserRole
        try:
            self.test_user = create_user(
                "incidents-test@example.com", "secret-pass-123", UserRole.USER)
        except Exception:
            from services.api.auth_service import get_user_by_email
            self.test_user = get_user_by_email("incidents-test@example.com")
        from services.api.auth import create_access_token
        user_doc_id = self.test_user.doc_id if hasattr(
            self.test_user, "doc_id") else self.test_user["id"]
        self.auth_headers = {
            "Authorization": f"Bearer {create_access_token(user_doc_id)}"}
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.addCleanup(self.submission_patch.stop)
        self.addCleanup(self.result_patch.stop)

    def _run_task_synchronously(self, *args, **kwargs):
        task_id = kwargs.get("task_id", "unit-test-task")
        task_kwargs = kwargs.get("kwargs", {})
        result = analyze_incident_file.apply(
            kwargs=task_kwargs, task_id=task_id, throw=True)
        self.task_results[task_id] = ("SUCCESS", result.result)
        return SimpleNamespace(id=task_id)

    def _get_task_result(self, task_id, **_kwargs):
        state, result = self.task_results.get(task_id, ("PENDING", None))
        return SimpleNamespace(state=state, result=result)

    def upload(self, content: bytes, filename: str = "incidents.csv"):
        return self.client.post(
            "/api/incidents/analyze",
            files={"file": (filename, content, "text/csv")}, headers=self.auth_headers,
        )

    def analyze(self, client, response):
        self.assertEqual(response.status_code, 202, response.text)
        task_id = response.json()["task_id"]
        for _ in range(100):
            status_response = client.get(
                f"/tasks/{task_id}", headers=self.auth_headers)
            self.assertEqual(status_response.status_code, 200)
            status = status_response.json()
            if status["status"] in {"success", "failure"}:
                self.assertEqual(status["status"], "success", status)
                return task_id, status["result"]
            time.sleep(0.1)
        self.fail(f"Task {task_id} did not reach a terminal state")

    def export(self, client, task_id):
        for _ in range(100):
            response = client.get(
                "/api/incidents/results/export",
                headers={**self.auth_headers, "X-Analysis-ID": task_id},
            )
            if response.status_code == 200:
                return response
            time.sleep(0.1)
        return response

    def test_sample_analysis_and_export_use_shared_logic(self):
        self.assertEqual(self.client.get(
            "/api/incidents/results/export", headers=self.auth_headers).status_code, 404)
        task_id, data = self.analyze(
            self.client, self.upload(SAMPLE.read_bytes()))
        metrics = calculate_metrics(parse_incidents(SAMPLE))
        self.assertEqual(data["summary"], {
                         "total": 100, "valid": 95, "invalid": 5})
        self.assertEqual(data["errors"], metrics.errors)
        self.assertEqual(data["categories"], metrics.categories)
        self.assertEqual(data["statuses"], metrics.statuses)
        self.assertEqual(data["countries"], metrics.countries)
        self.assertEqual(data["satisfaction_scores"], {
            str(score): count for score, count in metrics.satisfaction_scores.items()
        })
        self.assertEqual(data["closed_satisfaction_average"], 3.06)
        exported = self.client.get(
            "/api/incidents/results/export", headers={**self.auth_headers, "X-Analysis-ID": task_id})
        self.assertEqual(exported.status_code, 200)
        self.assertTrue(
            exported.headers["content-type"].startswith("text/csv"))
        self.assertEqual(
            exported.headers["content-disposition"], 'attachment; filename="results.csv"')
        with TemporaryDirectory() as directory:
            path = Path(directory) / "results.csv"
            export_metrics(metrics, path)
            actual_rows = list(csv.reader(io.StringIO(exported.text)))
            expected_rows = list(csv.reader(io.StringIO(path.read_text())))
            self.assertEqual(actual_rows, expected_rows)

    def test_invalid_uploads_do_not_replace_last_result(self):
        task_id, _ = self.analyze(
            self.client, self.upload(SAMPLE.read_bytes()))
        headers = {"X-Analysis-ID": task_id}
        previous = self.export(self.client, task_id).content
        for content, filename, message in [
            (b"", "incidents.csv", "vacío"),
            (b"  \n", "incidents.csv", "vacío"),
            (b"not csv", "incidents.txt", ".csv"),
            (b"\xff", "incidents.csv", "UTF-8"),
            (b"incident_id,created_at\nTF-1,2026-01-01\n",
             "incidents.csv", "cabecera"),
            (b"not a CSV file", "incidents.csv", "cabecera"),
        ]:
            with self.subTest(message=message):
                response = self.upload(content, filename)
                self.assertEqual(response.status_code, 400)
                self.assertIn(message, response.json()["detail"])
                self.assertEqual(self.export(
                    self.client, task_id).content, previous)
        self.assertEqual(self.client.post(
            "/api/incidents/analyze", headers=self.auth_headers).status_code, 422)

    def test_latest_analysis_and_empty_average(self):
        self.analyze(self.client, self.upload(SAMPLE.read_bytes()))
        with SAMPLE.open(encoding="utf-8", newline="") as csv_file:
            reader = csv.reader(csv_file)
            header = next(reader)
        output = io.StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(header)
        writer.writerow(["TRF-000101", "2024-02-01", "US", "B2C",
                         "TRACKING101", "UPS", "DAMAGE", "Test description",
                         "OPEN", "test@example.invalid", ""])
        task_id, result = self.analyze(
            self.client, self.upload(output.getvalue().encode()))
        self.assertEqual(result["summary"], {
                         "total": 1, "valid": 1, "invalid": 0})
        self.assertIsNone(result["closed_satisfaction_average"])
        exported = self.export(self.client, task_id)
        rows = dict(csv.reader(io.StringIO(exported.text)))
        self.assertEqual(rows["valid_total"], "1")
        self.assertEqual(rows["closed_satisfaction_average"], "")

    def test_cors_preflight(self):
        origins = ["http://localhost:3000", "http://127.0.0.1:5173"]
        if os.environ.get("CODESPACE_NAME"):
            domain = os.environ.get(
                "GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN", "app.github.dev")
            origins.append(
                f"https://{os.environ['CODESPACE_NAME']}-3000.{domain}")
        for origin in origins:
            with self.subTest(origin=origin):
                response = self.client.options(
                    "/api/incidents/analyze",
                    headers={"Origin": origin,
                             "Access-Control-Request-Method": "POST"},
                )
                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    response.headers["access-control-allow-origin"], origin)
        response = self.client.options(
            "/api/incidents/analyze",
            headers={"Origin": "https://otro-3000.app.github.dev",
                     "Access-Control-Request-Method": "POST"},
        )
        self.assertEqual(response.status_code, 400)
        task_id, _ = self.analyze(
            self.client, self.upload(SAMPLE.read_bytes()))
        response = self.client.get(
            "/api/incidents/results/export", headers={
                **self.auth_headers, "Origin": "http://localhost:3000", "X-Analysis-ID": task_id
            })
        self.assertEqual(
            response.headers["access-control-expose-headers"], "Content-Disposition")

    def test_analysis_results_are_isolated_between_clients(self):
        first_id, first = self.analyze(
            self.client, self.upload(SAMPLE.read_bytes()))
        second_client = TestClient(app)
        self.addCleanup(second_client.close)
        csv_content = (
            "incident_id,date,country,customer_type,tracking_number,carrier,category,description,status,customer_email,satisfaction_score\n"
            "TRF-000102,2024-02-01,US,B2C,TRACKING102,UPS,DAMAGE,Description test,OPEN,test@example.invalid,\n"
        ).encode()
        second_response = second_client.post(
            "/api/incidents/analyze", files={"file": ("incidents.csv", csv_content, "text/csv")}, headers=self.auth_headers
        )
        second_id, second = self.analyze(second_client, second_response)
        self.assertNotEqual(first_id, second_id)
        first_export = self.export(self.client, first_id)
        second_export = self.export(second_client, second_id)
        self.assertEqual(dict(csv.reader(io.StringIO(first_export.text)))[
                         "valid_total"], "95")
        self.assertEqual(dict(csv.reader(io.StringIO(second_export.text)))[
                         "valid_total"], "1")
        self.assertEqual(self.client.get(
            "/api/incidents/results/export", headers=self.auth_headers).status_code, 404)
        self.assertEqual(self.client.get(
            "/api/incidents/results/export", headers={**self.auth_headers, "X-Analysis-ID": "unknown"}
        ).status_code, 404)

    def test_truncated_records_are_reported_by_api(self):
        csv_content = (
            "incident_id,date,country,customer_type,tracking_number,carrier,category,description,status,customer_email,satisfaction_score\n"
            "TRF-000103,2024-02-01,US,B2C,TRACKING103,UPS,DAMAGE,\n"
            "TRF-000104,2024-02-01,US,B2C,TRACKING104,UPS,DAMAGE,Description test,OPEN,test@example.invalid,\n"
        ).encode()
        _, result = self.analyze(self.client, self.upload(csv_content))
        self.assertEqual(result["summary"], {
                         "total": 2, "valid": 1, "invalid": 1})
        self.assertEqual(result["errors"]["invalid_description"], 1)

    def test_cors_preflight_allows_analysis_id_header(self):
        response = self.client.options(
            "/api/incidents/results/export",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "x-analysis-id",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.headers["access-control-allow-origin"], "http://localhost:3000")
        self.assertIn("x-analysis-id",
                      response.headers["access-control-allow-headers"].lower())

    def test_async_results_are_expired_by_celery_backend_policy(self):
        self.assertGreater(celery_app.conf.result_expires, 0)
        self.assertEqual(self.client.get(
            "/api/incidents/results/export", headers={
                **self.auth_headers, "X-Analysis-ID": "unknown-task-id"
            }).status_code, 404)

    def test_retry_backoff_uses_one_two_and_four_seconds(self):
        from services.tasks.incident_analysis import retry_countdown
        self.assertEqual([retry_countdown(retries) for retries in range(3)],
                         [1, 2, 4])

    def test_exhausted_task_is_persisted_to_dead_letter_queue(self):
        from services.tasks import incident_analysis
        from unittest.mock import MagicMock

        connection = MagicMock()
        engine = MagicMock()
        engine.begin.return_value.__enter__.return_value = connection
        with patch.object(incident_analysis.database, "engine", engine):
            with self.assertRaises(ValueError):
                analyze_incident_file.apply(
                    kwargs={
                        "file_path": "/tmp/trackflow-incident-uploads/missing.csv",
                        "upload_id": "unit-upload",
                    },
                    task_id="unit-task",
                    retries=3,
                    throw=True,
                )

        connection.execute.assert_called_once()
        statement, parameters = connection.execute.call_args.args
        self.assertIn(
            "INSERT INTO public.task_dead_letter_queue", str(statement))
        self.assertEqual(parameters["task_id"], "unit-task")
        self.assertEqual(parameters["attempt"], 4)
        self.assertIn("Invalid or missing incident upload reference",
                      parameters["error_message"])
        self.assertEqual(parameters["payload_ref"], "upload_id:unit-upload")
        self.assertIsNotNone(parameters["failed_at"])

    def test_analysis_acceptance_response_is_under_200ms(self):
        started = time.perf_counter()
        with patch("services.api.main.analyze_incident_file.apply_async") as submit:
            submit.return_value.id = "latency-test-id"
            response = self.upload(SAMPLE.read_bytes())
        elapsed_ms = (time.perf_counter() - started) * 1000
        self.assertEqual(response.status_code, 202, response.text)
        self.assertLess(elapsed_ms, 200, f"POST took {elapsed_ms:.1f} ms")


if __name__ == "__main__":
    unittest.main()
