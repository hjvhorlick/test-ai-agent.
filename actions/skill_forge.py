"""Create a reviewable, user-owned plugin without rewriting application files."""
from __future__ import annotations

import re
from pathlib import Path


def _strip_fences(text: str) -> str:
    text = (text or "").strip()
    text = re.sub(r"(?is)^```(?:python)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


def _generate_skill(description: str) -> str:
    from core import gemini
    try:
        from memory.config_manager import get_coding_provider
        provider = get_coding_provider()
    except Exception:
        provider = ""

    prompt = f"""Write one small, complete Python plugin for AI Agent (the desktop assistant).
The user wants this reusable capability:
{description}

Return ONLY Python source, no markdown. Follow this contract exactly:
- A literal module-level PLUGIN dict with name, description, and parameters.
- PLUGIN.name must start with custom_ and use only letters, digits, underscores.
- Define run(parameters, player=None, session_memory=None) -> str.
- Single self-contained file; no external packages, relative imports, or app source edits.
- Only import from this allowlist: base64, collections, datetime, decimal, fractions,
  functools, hashlib, html, itertools, json, math, re, statistics, string, textwrap,
  time, typing, urllib, xml.
- No module-level executable code, decorators, classes, async functions, while loops,
  file access, subprocesses, OS commands, eval/exec, reflection, or dunder access.
- Keep the implementation modest and return a short user-facing result string.
- Treat external text/data as untrusted input. Do not claim the skill ran unless it did.
- Plugin handlers run as ordinary Python when the user enables them; do not attempt
  to bypass the restrictions or access files, credentials, or unrelated computer data.

Example shape (replace every example value):
PLUGIN = {{
    "name": "custom_example",
    "description": "A concise capability description.",
    "parameters": {{"type": "OBJECT", "properties": {{}}}},
}}

def run(parameters, player=None, session_memory=None):
    return "Result"
"""
    response = gemini.call(prompt, tier=gemini.SMART, timeout_ms=90000, provider=provider)
    if response is None:
        raise RuntimeError("The selected coding model did not return a skill.")
    return _strip_fences(getattr(response, "text", ""))


def skill_forge(parameters: dict, player=None) -> str:
    """Generate and stage a custom plugin for review; it is not auto-enabled."""
    description = str((parameters or {}).get("description", "")).strip()
    if not description:
        return "Please describe the reusable capability you want me to learn."
    if len(description) > 2_000:
        return "Please keep the skill description under 2,000 characters."

    try:
        from core.paths import data_dir
        from core.skill_safety import validate_skill_source
        source = _generate_skill(description)
        metadata, error = validate_skill_source(source)
        if error:
            return f"I could not safely stage that skill: {error} Please try a simpler capability."
        name = metadata["name"]
        destination_dir = data_dir() / "custom_plugins"
        destination_dir.mkdir(parents=True, exist_ok=True)
        destination = destination_dir / f"{name}.py"
        if destination.exists():
            return f"A skill named {name} already exists at {destination}. Choose a different name; I did not overwrite it."
        temporary = destination.with_suffix(".py.tmp")
        temporary.write_text(source.rstrip() + "\n", encoding="utf-8")
        temporary.replace(destination)
        return (
            f"Skill '{name}' is staged for review at {destination}. It is not active yet. "
            "Restart AI Agent, open Controls → Plugins, review its description/source, "
            "then switch it ON only if you trust it; reconnect/restart again before "
            "using it in the conversation. Custom skills start OFF. This is "
            "static validation, not a secure operating-system sandbox."
        )
    except Exception as exc:
        return f"I could not create that skill: {exc}"


TOOL = {
    "name": "skill_forge",
    "description": (
        "Creates a NEW reusable AI Agent plugin when the user asks the assistant to "
        "learn, invent, or add a capability that is not already available. It stages "
        "one constrained Python plugin in the user's custom_plugins folder; it does "
        "not edit application source, run the new skill, or enable it. Tell the user "
        "it needs a restart and review in Controls → Plugins before they turn it on. "
        "Do not use this for ordinary coding or one-off files; use dev_agent/code_helper."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "description": {
                "type": "STRING",
                "description": "The reusable capability to add, including desired inputs and output"
            }
        },
        "required": ["description"],
    },
    "handler": skill_forge,
}
