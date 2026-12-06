"""Check Gemini with fixed synthetic data. Output contains no prompts, tokens or response text."""

import json
import os
import re


def main():
    from google import genai
    from google.genai import types
    from langchain_google_genai import ChatGoogleGenerativeAI
    from langchain_core.tools import tool

    key = os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY")
    model = os.environ.get("LEGAL_BRAIN_GEMINI_MODEL", "").strip()
    status = {"credential_available": bool(key), "configured_model": model or None,
              "available_generation_models": [], "connectivity": False,
              "tool_calling": False, "streaming": False}
    if not key:
        print(json.dumps(status))
        return 1
    try:
        with genai.Client(api_key=key, http_options=types.HttpOptions(timeout=20000)) as client:
            status["available_generation_models"] = sorted({
                item.name.removeprefix("models/") for item in client.models.list(config={"page_size": 100})
                if item.name and re.fullmatch(r"models/[A-Za-z0-9._-]+", item.name)
                and "generateContent" in (item.supported_actions or [])
            })
        if model not in status["available_generation_models"]:
            print(json.dumps(status))
            return 1
        provider = ChatGoogleGenerativeAI(model=model, google_api_key=key, timeout=25, max_retries=0,
                                          max_output_tokens=256, temperature=0)
        status["connectivity"] = bool(provider.invoke("Reply with the word READY.").text)

        @tool
        def readiness_marker(value: str) -> str:
            """Echo a synthetic readiness marker."""
            return value

        call = provider.bind_tools([readiness_marker], tool_choice="readiness_marker").invoke(
            "Call readiness_marker with value READY."
        )
        status["tool_calling"] = any(
            item.get("name") == "readiness_marker" and item.get("args") == {"value": "READY"}
            for item in call.tool_calls
        )
        status["streaming"] = sum(bool(chunk.text) for chunk in provider.stream(
            "List the first ten Roman numerals separated by spaces."
        )) > 0
    except Exception as exc:
        status["error_class"] = type(exc).__name__
    print(json.dumps(status))
    return int(not all(status[key] for key in ("connectivity", "tool_calling", "streaming")))


if __name__ == "__main__":
    raise SystemExit(main())
