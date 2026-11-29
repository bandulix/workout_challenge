"""AI health report: missing, rejected, and accepted keys. Never leaks the key."""

from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.test import SimpleTestCase, override_settings

from drill_instructor.llm_client import llm_health_report


def _client(reply="OK", error=None):
    client = mock.Mock()
    if error is not None:
        client.chat.completions.create.side_effect = error
    else:
        message = mock.Mock()
        message.content = reply
        choice = mock.Mock()
        choice.message = message
        response = mock.Mock()
        response.choices = [choice]
        client.chat.completions.create.return_value = response
    return client


@override_settings(
    OPENAI_API_KEY="",
    LLM_PROVIDER="custom",
    LLM_BASE_URL="https://llm.example.com/v1",
    LLM_MODEL="chat-model",
    LLM_EMAIL_MODEL="email-model",
    LLM_IMAGE_BASE_URL="",
    LLM_IMAGE_MODEL="",
    LLM_IMAGE_API_KEY="",
)
class LlmHealthTests(SimpleTestCase):
    def test_missing_key_does_not_call_the_provider(self):
        with mock.patch("openai.OpenAI") as openai:
            report = llm_health_report()
        openai.assert_not_called()
        self.assertEqual(report["chat"], "missing")
        self.assertFalse(report["key_set"])
        self.assertEqual(report["image"], "not_configured")
        self.assertNotIn("sk-", str(report))

    @override_settings(OPENAI_API_KEY="sk-live-secret-value")
    def test_accepted_key_is_ok_and_the_secret_stays_out(self):
        with mock.patch("drill_instructor.llm_client._safe_base_url", side_effect=lambda url: url), \
                mock.patch("openai.OpenAI", return_value=_client("OK")):
            report = llm_health_report()
        self.assertEqual(report["chat"], "ok")
        self.assertEqual(report["key_length"], len("sk-live-secret-value"))
        self.assertNotIn("sk-live-secret-value", str(report))

    @override_settings(OPENAI_API_KEY="sk-live-secret-value")
    def test_invalid_and_billing_failures_are_labelled(self):
        invalid = Exception("Incorrect API key sk-live-secret-value")
        invalid.status_code = 401
        with mock.patch("drill_instructor.llm_client._safe_base_url", side_effect=lambda url: url), \
                mock.patch("openai.OpenAI", return_value=_client(error=invalid)):
            report = llm_health_report()
        self.assertEqual(report["chat"], "invalid")
        self.assertNotIn("sk-live-secret-value", report["chat_detail"])
        self.assertIn("[redacted]", report["chat_detail"])

        billing = Exception("insufficient_quota")
        billing.status_code = 402
        with mock.patch("drill_instructor.llm_client._safe_base_url", side_effect=lambda url: url), \
                mock.patch("openai.OpenAI", return_value=_client(error=billing)):
            report = llm_health_report()
        self.assertEqual(report["chat"], "billing")

    @override_settings(
        OPENAI_API_KEY="sk-chat",
        LLM_IMAGE_BASE_URL="https://api.x.ai/v1",
        LLM_IMAGE_MODEL="grok-imagine-image",
        LLM_IMAGE_API_KEY="sk-image-secret",
    )
    def test_image_endpoint_auth_is_a_models_get(self):
        response = mock.Mock(status_code=401)
        with mock.patch("drill_instructor.llm_client._safe_base_url", side_effect=lambda url: url), \
                mock.patch("openai.OpenAI", return_value=_client("OK")), \
                mock.patch("requests.get", return_value=response) as getter:
            report = llm_health_report()
        self.assertEqual(report["chat"], "ok")
        self.assertEqual(report["image"], "invalid")
        self.assertIn("/models", getter.call_args.args[0])
        self.assertNotIn("sk-image-secret", str(report))
        out = StringIO()
        err = StringIO()
        with mock.patch("drill_instructor.llm_client._safe_base_url", side_effect=lambda url: url), \
                mock.patch("openai.OpenAI", return_value=_client("OK")), \
                mock.patch("requests.get", return_value=response):
            with self.assertRaises(SystemExit) as raised:
                call_command("check_llm", stdout=out, stderr=err)
        self.assertEqual(raised.exception.code, 1)
        self.assertNotIn("sk-image-secret", out.getvalue())
        self.assertIn("image key: invalid", out.getvalue())
