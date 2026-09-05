import os
import json
from typing import Literal

Provider = Literal["groq", "gemini"]


def call_llm(prompt: str, provider: Provider = "groq", json_mode: bool = True, temperature: float = 0.3) -> str:
    if provider == "groq":
        return _call_groq(prompt, json_mode, temperature)
    elif provider == "gemini":
        return _call_gemini(prompt, json_mode, temperature)
    raise ValueError(f"Unknown provider: {provider}")


def _call_groq(prompt: str, json_mode: bool, temperature: float) -> str:
    from groq import Groq
    client = Groq(api_key=os.environ["GROQ_API_KEY"])
    system = "You are a precise data-extraction assistant. Output ONLY valid JSON, no preamble, no markdown fences." if json_mode else "You are a helpful assistant."
    resp = client.chat.completions.create(
        model="openai/gpt-oss-120b",
        messages=[{"role": "system", "content": system}, {"role": "user", "content": prompt}],
        temperature=temperature,
        response_format={"type": "json_object"} if json_mode else None,
    )
    return resp.choices[0].message.content


def _call_gemini(prompt: str, json_mode: bool, temperature: float) -> str:
    import google.generativeai as genai
    genai.configure(api_key=os.environ["GOOGLE_API_KEY"])
    model = genai.GenerativeModel("gemini-2.5-flash")
    full_prompt = prompt + ("\n\nOutput ONLY valid JSON. No preamble, no markdown fences, no explanation." if json_mode else "")
    resp = model.generate_content(full_prompt, generation_config={"temperature": temperature})
    return resp.text


def parse_json_response(raw: str) -> dict:
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("```")[1]
        if cleaned.startswith("json"):
            cleaned = cleaned[4:]
    cleaned = cleaned.strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as e:
        raise ValueError(f"LLM did not return valid JSON. Raw output: {raw!r}") from e