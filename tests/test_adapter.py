"""Юнит-тесты адаптера на фикстурах реальных ответов ha-mcp 9.x."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import mcp_proxy as p  # noqa: E402


def rpc(inner, structured=None):
    """Собирает ответ MCP в том виде, в каком его отдаёт ha-mcp."""
    result = {
        "content": [{"type": "text", "text": json.dumps(inner, ensure_ascii=False)}],
        "isError": False,
    }
    if structured is not None:
        result["structuredContent"] = structured
    return {"jsonrpc": "2.0", "id": 1, "result": result}


BULK = {
    "settings": {"entity_id_parts": None},
    "success": True,
    "exposed_entities": {
        "light.living_room": {"conversation": True},
        "cover.bedroom_curtain": {"conversation": True},
        "switch.garden_pump": {"conversation": False},
    },
    "count": 3,
    "summary": {"conversation": 2},
    "warnings": ["This call used a name from before an ha-mcp update"],
}

SINGLE = {
    "success": True,
    "entity_id": "cover.bedroom_curtain",
    "entity_entry": {
        "entity_id": "cover.bedroom_curtain",
        "area_id": "bedroom",
        "area": "Спальня",
        "options": {"conversation": {"should_expose": True}},
    },
    "warnings": ["stale tool list"],
}


class TestPatchInner(unittest.TestCase):
    def test_bulk_wraps_conversation(self):
        inner = json.loads(json.dumps(BULK))
        self.assertTrue(p.patch_inner(inner))
        for eid, value in inner["exposed_entities"].items():
            self.assertIn("exposed_to", value, eid)
            self.assertEqual(value["exposed_to"], {"conversation": BULK["exposed_entities"][eid]["conversation"]})

    def test_bulk_is_idempotent(self):
        inner = json.loads(json.dumps(BULK))
        p.patch_inner(inner)
        self.assertFalse(p.patch_inner(inner), "второй проход не должен ничего менять")

    def test_single_adds_exposed_to_both_levels(self):
        inner = json.loads(json.dumps(SINGLE))
        self.assertTrue(p.patch_inner(inner))
        self.assertEqual(inner["exposed_to"], {"conversation": True})
        self.assertEqual(inner["entity_entry"]["exposed_to"], {"conversation": True})

    def test_false_permission_stays_false(self):
        inner = json.loads(json.dumps(BULK))
        p.patch_inner(inner)
        self.assertEqual(inner["exposed_entities"]["switch.garden_pump"]["exposed_to"], {"conversation": False})

    def test_warnings_removed(self):
        inner = json.loads(json.dumps(BULK))
        p.patch_inner(inner)
        self.assertNotIn("warnings", inner)

    def test_missing_should_expose_is_noop(self):
        inner = {"success": True, "entity_entry": {"entity_id": "x", "options": {}}}
        self.assertFalse(p.patch_inner(inner))
        self.assertNotIn("exposed_to", inner)

    def test_non_dict_is_safe(self):
        self.assertFalse(p.patch_inner([]))
        self.assertFalse(p.patch_inner("строка"))
        self.assertFalse(p.patch_inner(None))


class TestFix(unittest.TestCase):
    def test_content_text_updated(self):
        obj = rpc(json.loads(json.dumps(BULK)))
        fixed, changed = p.fix(obj)
        self.assertTrue(changed)
        inner = json.loads(fixed["result"]["content"][0]["text"])
        self.assertIn("exposed_to", inner["exposed_entities"]["light.living_room"])

    def test_structured_synced_when_first_block_changed(self):
        bulk = json.loads(json.dumps(BULK))
        obj = rpc(bulk, structured=json.loads(json.dumps(bulk)))
        fixed, changed = p.fix(obj)
        self.assertTrue(changed)
        inner = json.loads(fixed["result"]["content"][0]["text"])
        self.assertEqual(fixed["result"]["structuredContent"], inner)

    def test_structured_untouched_for_second_block(self):
        """Правится второй блок — первый (и structuredContent) не трогаем."""
        obj = {
            "jsonrpc": "2.0",
            "id": 1,
            "result": {
                "content": [
                    {"type": "text", "text": "человекочитаемый текст"},
                    {"type": "text", "text": json.dumps(json.loads(json.dumps(BULK)))},
                ],
                "structuredContent": {"success": True, "marker": "original"},
            },
        }
        fixed, changed = p.fix(obj)
        self.assertTrue(changed)
        self.assertEqual(fixed["result"]["structuredContent"], {"success": True, "marker": "original"})

    def test_non_json_text_ignored(self):
        obj = {"jsonrpc": "2.0", "id": 1, "result": {"content": [{"type": "text", "text": "просто текст"}]}}
        fixed, changed = p.fix(obj)
        self.assertFalse(changed)
        self.assertEqual(fixed["result"]["content"][0]["text"], "просто текст")

    def test_error_response_untouched(self):
        obj = {"jsonrpc": "2.0", "id": 1, "error": {"code": -32601, "message": "Method not found"}}
        fixed, changed = p.fix(obj)
        self.assertFalse(changed)
        self.assertIn("error", fixed)


class TestToObj(unittest.TestCase):
    def test_plain_json(self):
        raw = json.dumps({"jsonrpc": "2.0", "id": 1, "result": {"ok": True}}).encode()
        self.assertEqual(p.to_obj(raw, "application/json")["result"], {"ok": True})

    def test_sse(self):
        raw = b'event: message\ndata: {"jsonrpc":"2.0","id":1,"result":{"ok":true}}\n\n'
        self.assertEqual(p.to_obj(raw, "text/event-stream")["result"], {"ok": True})

    def test_sse_multiple_frames_takes_result(self):
        raw = (
            b'event: message\ndata: {"jsonrpc":"2.0","method":"notifications/progress"}\n\n'
            b'event: message\ndata: {"jsonrpc":"2.0","id":2,"result":{"ok":true}}\n\n'
        )
        self.assertEqual(p.to_obj(raw, "text/event-stream")["id"], 2)

    def test_empty_body(self):
        self.assertIsNone(p.to_obj(b"", "application/json"))


if __name__ == "__main__":
    unittest.main()
