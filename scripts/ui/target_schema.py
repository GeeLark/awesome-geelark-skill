#!/usr/bin/env python3
"""
Configurable target-page evidence matching for GeeLark app automation.

Task goals vary. This module defines the shared, app-agnostic contract for
checking whether the observed mobile UI satisfies a configured target.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List


def _as_list(value) -> List[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    return [str(item) for item in value if item is not None]


@dataclass
class TargetSpec:
    required_texts: List[str] = field(default_factory=list)
    required_edit_fields: List[str] = field(default_factory=list)
    expected_texts: List[str] = field(default_factory=list)
    forbidden_texts: List[str] = field(default_factory=list)
    blockers: List[Any] = field(default_factory=list)

    @classmethod
    def from_config(cls, config: Dict[str, Any]):
        target = config.get("target") or {}
        merged = {**config, **target}
        return cls(
            required_texts=_as_list(merged.get("required_texts")),
            required_edit_fields=_as_list(merged.get("required_edit_fields") or merged.get("required_fields")),
            expected_texts=_as_list(merged.get("expected_texts")),
            forbidden_texts=_as_list(merged.get("forbidden_texts")),
            blockers=merged.get("blockers") or [],
        )

    def has_evidence(self) -> bool:
        return bool(
            self.required_texts
            or self.required_edit_fields
            or self.expected_texts
            or self.forbidden_texts
            or self.blockers
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "required_texts": self.required_texts,
            "required_edit_fields": self.required_edit_fields,
            "expected_texts": self.expected_texts,
            "forbidden_texts": self.forbidden_texts,
            "blockers": self.blockers,
        }


def _state_texts(ui_state) -> List[str]:
    texts = list(getattr(ui_state, "visible_texts", []) or [])
    for node in getattr(ui_state, "clickable_nodes", []) or []:
        label = node.label()
        if label:
            texts.append(label)
    return texts


def _matches_from_texts(texts, needles) -> List[str]:
    lowered = [(text or "").lower() for text in texts]
    matches = []
    for needle in needles:
        needle_lower = str(needle).lower()
        if any(needle_lower in text for text in lowered):
            matches.append(needle)
    return matches


def _matches_required_edit_fields(ui_state, hints) -> List[str]:
    if not hints:
        return []
    matches = []
    for hint in hints:
        needle = str(hint).lower()
        for node in getattr(ui_state, "clickable_nodes", []) or []:
            label = node.label().lower()
            class_name = (node.class_name or "").lower()
            if "edittext" in class_name and needle in label:
                matches.append(hint)
                break
    return matches


def _blocker_matches(texts, blockers) -> List[Dict[str, Any]]:
    matches = []
    for blocker in blockers:
        if isinstance(blocker, str):
            needles = [blocker]
            reason = blocker
            status = "blocked"
        else:
            needles = _as_list(blocker.get("texts") or blocker.get("text"))
            reason = blocker.get("reason") or ", ".join(needles)
            status = blocker.get("status") or "blocked"
        matched = _matches_from_texts(texts, needles)
        if matched:
            matches.append({"status": status, "reason": reason, "matched_texts": matched})
    return matches


def match_target_state(ui_state, spec: TargetSpec) -> Dict[str, Any]:
    if not spec.has_evidence():
        return {
            "satisfied": False,
            "status": "invalid_target",
            "evidence": [],
            "required_texts": [],
            "required_edit_fields": [],
            "expected_texts": [],
            "forbidden_texts": [],
            "blockers": [],
            "error": "target config has no evidence fields",
        }

    texts = _state_texts(ui_state)
    required_matches = _matches_from_texts(texts, spec.required_texts)
    field_matches = _matches_required_edit_fields(ui_state, spec.required_edit_fields)
    expected_matches = _matches_from_texts(texts, spec.expected_texts)
    forbidden_matches = _matches_from_texts(texts, spec.forbidden_texts)
    blocker_matches = _blocker_matches(texts, spec.blockers)

    evidence = []
    seen = set()
    for item in required_matches + field_matches + expected_matches:
        if item not in seen:
            evidence.append(item)
            seen.add(item)

    if blocker_matches:
        status = blocker_matches[0]["status"]
        satisfied = False
    elif forbidden_matches:
        status = "wrong_page"
        satisfied = False
    else:
        required_ok = len(required_matches) == len(spec.required_texts)
        fields_ok = len(field_matches) == len(spec.required_edit_fields)
        expected_ok = bool(expected_matches) if spec.expected_texts else True
        satisfied = required_ok and fields_ok and expected_ok
        if not spec.required_texts and not spec.required_edit_fields and spec.expected_texts:
            satisfied = bool(expected_matches)
        status = "satisfied" if satisfied else "not_satisfied"

    return {
        "satisfied": satisfied,
        "status": status,
        "evidence": evidence,
        "required_texts": required_matches,
        "required_edit_fields": field_matches,
        "expected_texts": expected_matches,
        "forbidden_texts": forbidden_matches,
        "blockers": blocker_matches,
    }
