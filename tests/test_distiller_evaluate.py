"""Named-session evidence is kept distinct from open fixture observations."""
import importlib.util
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "evaluate", Path(__file__).resolve().parents[1] / ".ai/distiller/evaluate.py"
)
evaluate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(evaluate)


class InspectionTest(unittest.TestCase):
    def responses(self, status, ids=("allowed",)):
        return [
            io.BytesIO(json.dumps(value).encode())
            for value in [
                status, {"data": {"routes": {"allRoutes": [{"id": x} for x in ids]}}},
                {"data": {"routes": {"readiness": {
                    "evaluatedAt": "now", "validUntil": "later", "readyToAttempt": True,
                    "findings": [],
                }}}},
            ]
        ]

    def test_named_session_cookie_attached_but_not_printed(self):
        with patch.object(evaluate, "build_opener") as factory, redirect_stdout(io.StringIO()) as out:
            factory.return_value.open.side_effect = self.responses(
                {"authRequired": True, "authenticated": True, "currentUser": {"id": "operator"}}
            )
            evaluate.inspect(8080, "allowed", "restricted", "fixture-secret")
        requests = [call.args[0] for call in factory.return_value.open.call_args_list]
        self.assertEqual(len(requests), 3)
        self.assertTrue(all(r.get_header("Cookie") == "fluxomni_session=fixture-secret" for r in requests))
        self.assertNotIn("fixture-secret", out.getvalue())
        self.assertIn("not media delivery", out.getvalue())

    def test_open_fixture_does_not_pass_for_a_named_session(self):
        with patch.object(evaluate, "build_opener") as factory:
            factory.return_value.open.side_effect = self.responses(
                {"authRequired": False, "authenticated": True, "currentUser": None}
            )
            with self.assertRaisesRegex(evaluate.InspectionError, "named session"):
                evaluate.inspect(8080, "allowed", "restricted", "fixture-secret")
            self.assertEqual(factory.return_value.open.call_count, 1)

    def test_visible_restricted_route_fails_before_readiness(self):
        with patch.object(evaluate, "build_opener") as factory:
            factory.return_value.open.side_effect = self.responses(
                {"authRequired": True, "authenticated": True, "currentUser": {"id": "operator"}},
                ("allowed", "restricted"),
            )
            with self.assertRaisesRegex(evaluate.InspectionError, "restricted fixture route is visible"):
                evaluate.inspect(8080, "allowed", "restricted", "fixture-secret")
            self.assertEqual(factory.return_value.open.call_count, 2)

    def test_open_mode_labels_fixture_and_sends_no_cookie(self):
        with patch.object(evaluate, "build_opener") as factory, redirect_stdout(io.StringIO()) as out:
            factory.return_value.open.side_effect = self.responses(
                {"authRequired": False, "authenticated": True, "currentUser": None}
            )
            evaluate.inspect(8080, "allowed")
        self.assertIn("open fixture (not secured)", out.getvalue())
        self.assertTrue(all(call.args[0].get_header("Cookie") is None
                            for call in factory.return_value.open.call_args_list))

    def test_redirect_is_not_followed(self):
        self.assertIsNone(evaluate.NoRedirect().redirect_request(
            None, None, 302, "", {}, "https://example.invalid"
        ))
