"""Synthetic inventory and schema regression cases. No real CLI or network calls."""
import unittest
from unittest.mock import Mock
from scripts.runtime.readiness import rows, proxy_usage, unused_configured_ips


def read(cmd, item, key="items", identity="id"):
    return rows(cmd.split(), key, identity=identity,
                fetch=Mock(return_value={"total": 1, key: [item]}))[0]


class InventoryTests(unittest.TestCase):
    def test_environment_projection(self):
        for cmd in ("browser list", "phone list"):
            item = {"id": "a", "serialNo": "b", "equipmentInfo": {"imei": "fixture"},
                    "accountInfo": {"passWord": "fixture", "totpSecret": "fixture"},
                    "proxy": {"server": "192.0.2.1", "password": "fixture"}}
            self.assertEqual(read(cmd, item), {"id": "a", "serialNo": "b",
                                              "proxy": {"server": "192.0.2.1"}})

    def test_saved_proxy_projection(self):
        clean = {"id": "p", "serialNo": 1, "server": "192.0.2.2"}
        self.assertEqual(read("proxy list", dict(clean, password="fixture"), "list"), clean)

    def test_unverified_server_not_returned(self):
        for host in ("private.invalid", "not-an-ip", "fe80::1%fixture"):
            row = read("phone list", {"id": "a", "proxy": {"server": host}})
            self.assertIsNone(row["proxy"]["server"])

    def test_partial_coverage(self):
        unknown = [{}, {"proxy": None}, {"proxy": {}}, {"proxy": {"server": ""}}]
        known = [{"proxy": {"server": "::ffff:192.0.2.1"}}]
        self.assertEqual(proxy_usage(known, unknown), {"used": ["192.0.2.1"], "unknown_count": 4})
        with self.assertRaises(ValueError):
            unused_configured_ips([], known, unknown)

    def test_catalog_projection(self):
        version = {"id": "v", "versionName": "2"}
        item = {"id": "a", "packageName": "pkg", "appVersionInfoList": [dict(version, url="fixture")]}
        self.assertEqual(read("phone app installable-list", item)["appVersionInfoList"], [version])

    def test_changed_schema(self):
        with self.assertRaises(ValueError):
            read("phone app installable-list", {"id": "a", "packageName": "pkg", "versions": []})
        with self.assertRaises(ValueError):
            read("phone app list", {"packageName": "pkg", "versionName": "2"}, identity="packageName")
        with self.assertRaises(ValueError):
            read("browser list", {"id": {"value": "fixture"}})

    def test_schema_errors_give_next_steps_without_raw_values(self):
        cases = [
            ("phone app list", {"packageName": "fixture", "versionName": "2"}, "installStatus"),
            ("phone app installable-list", {"id": "fixture", "packageName": "pkg"}, "appVersionInfoList"),
            ("phone app installable-list", {"id": "a", "packageName": "pkg",
                                            "appVersionInfoList": [{"id": "fixture"}]}, "versionName"),
            ("browser list", {"id": {"value": "fixture"}}, "selected inventory field"),
        ]
        for command, row, field in cases:
            with self.subTest(command=command, field=field), self.assertRaises(ValueError) as caught:
                read(command, row)
            message = str(caught.exception)
            self.assertIn(field, message)
            self.assertIn("Update the skill", message)
            self.assertIn("python3 scripts/checks/run_all.py", message)
            self.assertNotIn("fixture", message)

    def test_pagination_schema_errors_give_next_steps(self):
        for data in (None, {"total": 1}, {"items": [], "total": "fixture"}):
            with self.assertRaises(ValueError) as caught:
                rows(["phone", "list"], "items", fetch=Mock(return_value=data))
            self.assertIn("python3 scripts/checks/run_all.py", str(caught.exception))
            self.assertNotIn("fixture", str(caught.exception))

    def test_unsupported_command_never_executed(self):
        fetch = Mock()
        with self.assertRaises(ValueError):
            rows(["phone", "start"], "items", fetch=fetch)
        fetch.assert_not_called()

    def test_second_page_also_projected(self):
        pages = [{"total": 2, "items": [{"id": ident, "accountInfo": {"passWord": "fixture"}}]}
                 for ident in ("a", "b")]
        result = rows(["browser", "list"], "items", fetch=Mock(side_effect=pages))
        self.assertEqual([r["id"] for r in result], ["a", "b"])
        self.assertNotIn("fixture", repr(result))
