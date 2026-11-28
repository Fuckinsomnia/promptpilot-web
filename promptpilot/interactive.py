from __future__ import annotations

from typing import Any

from .engine import TYPE_ORDER, get_preset


def _ask(label: str, fallback: str = "") -> str:
    default = f" [{fallback}]" if fallback else ""
    answer = input(f"{label}{default}: ").strip()
    return answer or fallback


def run_wizard(default_type: str = "general") -> dict[str, Any]:
    print("PromptPilot interactive builder")
    print("Answer each question, or press Enter to accept the default.\n")
    for index, prompt_type in enumerate(TYPE_ORDER, 1):
        print(f"  {index}. {get_preset(prompt_type).label}")

    default_number = str(TYPE_ORDER.index(default_type) + 1 if default_type in TYPE_ORDER else len(TYPE_ORDER))
    choice = _ask(f"Choose a prompt type [1-{len(TYPE_ORDER)}]", default_number).lower()
    try:
        prompt_type = TYPE_ORDER[int(choice) - 1]
    except (ValueError, IndexError):
        prompt_type = next((item for item in TYPE_ORDER if get_preset(item).label.lower() == choice), default_type)
    preset = get_preset(prompt_type)

    print(f"\nBuilding a {preset.label.lower()} prompt.")
    idea = _ask("\nWhat do you want to create?")
    if not idea:
        raise ValueError("A task description is required.")

    options: dict[str, Any] = {"type": prompt_type}
    for item in preset.questions:
        hint = f" ({item.hint})" if item.hint else ""
        options[item.key] = _ask(f"\n{item.label}{hint}", item.fallback)

    save = _ask("\nSave the result to local history? [y/N]").lower() in {"y", "yes"}
    copy = _ask("Copy the result to the clipboard? [y/N]").lower() in {"y", "yes"}
    return {"idea": idea, "options": options, "save": save, "copy": copy}
