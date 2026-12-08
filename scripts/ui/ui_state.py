#!/usr/bin/env python3
"""
Mobile UI state extraction for GeeLark RPA execution.

This module turns uiautomator2 hierarchy data into compact page signatures that
can be stored in history, used for interaction graphs, and checked by
assessment gates before risky actions.
"""

import hashlib
import json
import os
import tempfile
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List
from xml.etree import ElementTree as ET


VOLATILE_ATTRS = ("bounds", "index", "focused", "selected")
NOISE_RESOURCE_PREFIXES = ("com.android.systemui:",)
NOISE_TEXT_PATTERNS = (
    re.compile(r"^\d{1,2}:\d{2}$"),
    re.compile(r"^battery \d+ percent\.?$", re.IGNORECASE),
    re.compile(r"^phone signal", re.IGNORECASE),
    re.compile(r"^cloud phone service notification", re.IGNORECASE),
    re.compile(r"^google play store notification", re.IGNORECASE),
    re.compile(r"^LTE$", re.IGNORECASE),
)


@dataclass
class UINode:
    text: str = ""
    content_desc: str = ""
    resource_id: str = ""
    class_name: str = ""
    clickable: bool = False
    enabled: bool = True
    bounds: str = ""

    def label(self) -> str:
        return self.text or self.content_desc or self.resource_id or self.class_name

    def stable_key(self) -> str:
        return "|".join([self.resource_id, self.text, self.content_desc, self.class_name])


@dataclass
class UIState:
    package: str = ""
    activity: str = ""
    xml_hash: str = ""
    semantic_hash: str = ""
    visible_texts: List[str] = field(default_factory=list)
    clickable_nodes: List[UINode] = field(default_factory=list)
    captured_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"))

    def page_key(self) -> str:
        return hashlib.sha256(
            f"{self.package}|{self.activity}|{self.semantic_hash}".encode("utf-8")
        ).hexdigest()[:16]

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["clickable_nodes"] = [asdict(node) for node in self.clickable_nodes]
        return data

    def save(self, path) -> Path:
        output_path = Path(path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        # Create privately before writing any screen text. Replace without following symlinks.
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8",
                                         dir=output_path.parent, delete=False) as temp:
            try:
                json.dump(self.to_dict(), temp, ensure_ascii=False, indent=2)
                temp.close()
                os.replace(temp.name, output_path)
            finally:
                Path(temp.name).unlink(missing_ok=True)
        return output_path


def _hash_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8", errors="ignore")).hexdigest()


def _normalize_xml(xml: str) -> str:
    normalized = xml
    for attr in VOLATILE_ATTRS:
        normalized = re.sub(rf'{attr}="[^"]*"', f'{attr}=""', normalized)
    return normalized


def parse_ui_xml(xml: str, package: str = "", activity: str = "") -> UIState:
    visible_texts: List[str] = []
    clickable_nodes: List[UINode] = []
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return UIState(
            package=package,
            activity=activity,
            xml_hash=_hash_text(xml),
            semantic_hash=_hash_text("parse-error"),
        )

    semantic_parts: List[str] = []
    for node in root.iter("node"):
        item = UINode(
            text=(node.attrib.get("text") or "").strip(),
            content_desc=(node.attrib.get("content-desc") or "").strip(),
            resource_id=(node.attrib.get("resource-id") or "").strip(),
            class_name=(node.attrib.get("class") or "").strip(),
            clickable=node.attrib.get("clickable") == "true",
            enabled=node.attrib.get("enabled", "true") == "true",
            bounds=(node.attrib.get("bounds") or "").strip(),
        )
        label = item.label()
        noise = _is_noise_node(item)
        if label and not noise:
            visible_texts.append(label)
        if item.clickable and item.enabled:
            clickable_nodes.append(item)
        if not noise and (item.text or item.content_desc or item.resource_id):
            semantic_parts.append(item.stable_key())

    return UIState(
        package=package,
        activity=activity,
        xml_hash=_hash_text(_normalize_xml(xml)),
        semantic_hash=_hash_text("\n".join(sorted(semantic_parts)))[:16],
        visible_texts=visible_texts[:80],
        clickable_nodes=clickable_nodes[:80],
    )


def _is_noise_node(item: UINode) -> bool:
    if any(item.resource_id.startswith(prefix) for prefix in NOISE_RESOURCE_PREFIXES):
        return True
    has_human_label = bool(item.text or item.content_desc or item.resource_id)
    if not has_human_label and item.class_name.startswith(("android.widget.", "android.view.")):
        return True
    text = (item.text or item.content_desc or "").strip()
    return bool(text and any(pattern.search(text) for pattern in NOISE_TEXT_PATTERNS))
