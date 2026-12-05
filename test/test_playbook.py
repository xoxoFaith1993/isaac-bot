"""Validate knowledge/enemy_playbook.json and the tags sent to the mod.

Run: python3 test/test_playbook.py
"""
import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLAYBOOK = ROOT / "knowledge" / "enemy_playbook.json"
HELPER = ROOT / "brain" / "helper.py"
FIELDS = ("movement", "attacks", "defense")
SOURCES = {"hand", "reviewed", "draft"}


def label(key, enemy):
    name = enemy.get("name", "?") if isinstance(enemy, dict) else "?"
    return f"enemy {key} ({name})"


def vocabulary(data):
    raw = data.get("vocabulary", {})
    return {field: set(raw.get(field, {})) for field in FIELDS}


def check_words(enemies, vocab):
    errors = []
    for key, enemy in sorted(enemies.items()):
        if not isinstance(enemy, dict):
            errors.append(f"{label(key, enemy)}: entry must be an object")
            continue
        for field in FIELDS:
            words = enemy.get(field, [])
            if not isinstance(words, list):
                errors.append(f"{label(key, enemy)}: {field} must be a list")
                continue
            for word in words:
                if word not in vocab[field]:
                    errors.append(f"{label(key, enemy)}: {field} word {word!r} is not in vocabulary.{field}")
    return errors


def check_keys(enemies):
    errors = []
    for key, enemy in sorted(enemies.items()):
        if not isinstance(enemy, dict):
            errors.append(f"enemy {key}: entry must be an object")
            continue
        if "type" not in enemy or "variant" not in enemy:
            errors.append(f"{label(key, enemy)}: missing type or variant for key {key!r}")
            continue
        prefix = f"{enemy['type']}.{enemy['variant']}"
        if not key.startswith(prefix):
            errors.append(f"{label(key, enemy)}: key {key!r} does not start with type.variant {prefix!r}")
    return errors


def check_sources(enemies):
    errors = []
    for key, enemy in sorted(enemies.items()):
        if isinstance(enemy, dict) and enemy.get("source") not in SOURCES:
            errors.append(f"{label(key, enemy)}: source {enemy.get('source')!r} is not one of {sorted(SOURCES)}")
    return errors


def check_draft_notes(enemies):
    errors = []
    for key, enemy in sorted(enemies.items()):
        if isinstance(enemy, dict) and enemy.get("source") == "draft" and not enemy.get("unsure"):
            errors.append(f"{label(key, enemy)}: draft entry needs a non-empty unsure note")
    return errors


def helper_tags():
    tree = ast.parse(HELPER.read_text(encoding="utf-8"), filename=str(HELPER))
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, ast.AnnAssign):
            targets = [node.target]
        else:
            continue
        if any(isinstance(target, ast.Name) and target.id == "PLAYBOOK_TAGS" for target in targets):
            return ast.literal_eval(node.value)
    raise ValueError(f"PLAYBOOK_TAGS assignment not found in {HELPER}")


def check_helper_tags(tags, vocab):
    known = set().union(*vocab.values())
    return [f"PLAYBOOK_TAGS contains {tag!r}, which is not in vocabulary" for tag in sorted(tags - known)]


def main():
    try:
        data = json.loads(PLAYBOOK.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"FAIL valid JSON: {PLAYBOOK}:{exc.lineno}:{exc.colno}: {exc.msg}")
        return 1
    except OSError as exc:
        print(f"FAIL cannot read {PLAYBOOK}: {exc}")
        return 1
    print("PASS playbook is valid JSON")

    enemies = data.get("enemies", {})
    if not isinstance(enemies, dict):
        print("FAIL enemies must be an object")
        return 1
    vocab = vocabulary(data)
    try:
        tags = helper_tags()
    except (OSError, SyntaxError, ValueError) as exc:
        print(f"FAIL cannot read PLAYBOOK_TAGS: {exc}")
        return 1

    checks = [
        ("vocabulary words", lambda: check_words(enemies, vocab)),
        ("type.variant keys", lambda: check_keys(enemies)),
        ("sources", lambda: check_sources(enemies)),
        ("draft unsure notes", lambda: check_draft_notes(enemies)),
        ("PLAYBOOK_TAGS", lambda: check_helper_tags(tags, vocab)),
    ]
    failed = 0
    for name, check in checks:
        errors = check()
        if errors:
            failed += 1
            for error in errors:
                print(f"FAIL {name}: {error}")
        else:
            print(f"PASS {name} ({len(enemies)} enemies)")

    if failed:
        print(f"\n{failed} check group(s) failed")
        return 1
    print(f"\nAll playbook checks passed ({len(enemies)} enemies, {len(tags)} helper tags)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
