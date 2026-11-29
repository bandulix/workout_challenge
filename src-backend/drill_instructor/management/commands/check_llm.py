"""Live check of the AI provider configured in the environment.

Does not print the API key. A chat ping is one short completion. The
image endpoint, when set, is checked with GET /models and no image is
generated.
"""

import sys

from django.core.management.base import BaseCommand

from drill_instructor.llm_client import llm_health_report


class Command(BaseCommand):
    help = "Show the AI provider config and ping it. Never prints the API key."

    def add_arguments(self, parser):
        parser.add_argument(
            "--config-only",
            action="store_true",
            help="Print the configured provider and whether a key is set. Do not call the provider.",
        )

    def handle(self, *args, **options):
        report = llm_health_report(ping=not options["config_only"])
        image = "not configured (image edits use the chat provider)"
        if report["image_base_url"]:
            key_note = "separate LLM_IMAGE_API_KEY" if report["image_separate_key"] else "OPENAI_API_KEY"
            image = f"{report['image_model']} at {report['image_base_url']} (key: {key_note})"
        lines = [
            f"provider: {report['provider']}",
            f"base URL: {report['base_url']}",
            f"chat model: {report['model']}",
            f"email model: {report['email_model']}",
            "API key: " + (f"set ({report['key_length']} characters)" if report["key_set"] else "missing (set OPENAI_API_KEY)"),
            f"image edit: {image}",
            f"chat ping: {report['chat']}" + (f" — {report['chat_detail']}" if report["chat_detail"] else ""),
        ]
        if report["image"] != "not_configured":
            lines.append(
                f"image key: {report['image']}" + (f" — {report['image_detail']}" if report["image_detail"] else "")
            )
        self.stdout.write("\n".join(lines))
        chat = report["chat"]
        image_status = report["image"]
        if chat == "ok" and image_status in ("ok", "not_configured", "unknown", "not_checked"):
            return
        if chat in ("missing", "rejected_url", "unavailable"):
            sys.exit(2)
        sys.exit(1)
