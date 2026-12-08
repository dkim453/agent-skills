"""T6 checks each phase, diagnostic family and public exit status."""
import copy
import tempfile
from pathlib import Path
from unittest.mock import patch

from support import ContractCase, FIXTURE, encoded, renderer as r, run_cli, sample


class T6Validation(ContractCase):
    def problems(self, data):
        with self.assertRaises(r.BlueprintError) as failure:
            r.validate(data if isinstance(data, bytes) else encoded(data))
        self.assertEqual(failure.exception.status, "invalid")
        return failure.exception.errors

    def pairs(self, data):
        return [(e["code"], e["path"]) for e in self.problems(data)]

    def test_bytes_json_schema_phases(self):
        for data, code, path in [
            (b" " * (r.MAX_BYTES + 1), "E_INPUT_TOO_LARGE", ""),
            (b"\xef\xbb\xbf\xff", "E_ENCODING", ""), (b"{", "E_JSON_SYNTAX", ""),
            (b'{"a/b":[{"~c":0,"~c":1}]}', "E_JSON_DUPLICATE_KEY", "/a~1b/0/~0c"),
            (b'{"a":[NaN]}', "E_JSON_NONFINITE", "/a/0"), (b'{"a":Infinity}', "E_JSON_NONFINITE", "/a"),
            (b'{"a":-Infinity}', "E_JSON_NONFINITE", "/a"), (b'{"a":1e999}', "E_JSON_NONFINITE", "/a"),
            (b"[]", "E_FIELD_TYPE", ""), (b'{"bad":1}', "E_FIELD_MISSING", "/schema"),
            (b'{"schema":2,"bad":1}', "E_SCHEMA_VERSION", "/schema"),
        ]:
            with self.subTest(data=data[:25]):
                self.assertEqual(self.pairs(data), [(code, path)])
        self.assertRegex(self.problems(b'{\n "x":}')[0]["message"], r"line 2, column \d+")
        self.assertEqual(r.validate(b"\xef\xbb\xbf" + FIXTURE.read_bytes()), sample())
        self.assertEqual(r.validate(FIXTURE.read_bytes().ljust(r.MAX_BYTES)), sample())

    def test_shape_and_unknown_keys(self):
        value = sample()
        del value["title"]
        value["titel"] = "Example"
        value["A/B~C"] = 1
        value["nodes"][0].update(id="snake_case", kind="missing", critical=1, parent="player", category="undeclared")
        value["assumptions"] = ["a"] * 4
        del value["nodes"][6]["parent"]
        value["edges"][0]["kind"] = []
        problems = self.problems(value)
        by_path = {p["path"]: p for p in problems}
        expected = {"/title": "E_FIELD_MISSING", "/titel": "E_FIELD_UNKNOWN", "/A~1B~0C": "E_FIELD_UNKNOWN",
                    "/nodes/0/id": "E_ID_FORMAT", "/nodes/0/kind": "E_ENUM", "/nodes/0/critical": "E_FIELD_TYPE",
                    "/nodes/0/parent": "E_PARENT_FORBIDDEN", "/nodes/6/parent": "E_FIELD_MISSING",
                    "/assumptions": "E_COUNT", "/edges/0/kind": "E_FIELD_TYPE"}
        self.assertEqual({k: v["code"] for k, v in by_path.items()}, expected)
        self.assertEqual(by_path["/titel"]["hint"], 'Did you mean "title"?')
        self.assertIsNone(by_path["/A~1B~0C"]["hint"])
        self.assertTrue(all(list(e) == ["code", "path", "message", "hint"] for e in problems))

    def test_repair_hints_match_the_rule_and_valid_reference_targets(self):
        value = sample()
        value.update(domain="unknown", focus_category=[], assumptions={}, next_prompts=[])
        value["nodes"][0].update(summary=None, critical="true", kind="input")
        errors = {entry["path"]: (entry["code"], entry["hint"]) for entry in self.problems(value)}
        self.assertEqual(errors, {
            "/domain": ("E_ENUM", "Allowed: automation, game, product-app, story-world, business-ops, design-ux, hybrid"),
            "/nodes/0/kind": ("E_ENUM", "Allowed: actor, source, step, gate, store, sink, external"),
            "/focus_category": ("E_FIELD_TYPE", "Expected a string or null."),
            "/assumptions": ("E_FIELD_TYPE", "Expected an array."),
            "/next_prompts": ("E_FIELD_TYPE", "Expected an object."),
            "/nodes/0/summary": ("E_FIELD_TYPE", "Expected a string."),
            "/nodes/0/critical": ("E_FIELD_TYPE", "Expected true or false."),
        })
        self.assertEqual(self.problems(b"[]")[0]["hint"], "Expected an object.")

        value = sample()
        value.update(view_mode="category", focus_category="trus")
        value["edges"][0].update({"from": "playr", "to": "zzzzzz"})
        value["nodes"][7]["category"] = "monetizatio"
        value["nodes"][6]["parent"] = "prestige-rset"
        errors = {entry["path"]: (entry["code"], entry["hint"]) for entry in self.problems(value)}
        self.assertEqual(errors, {
            "/focus_category": ("E_FOCUS", 'Did you mean "trust"?'),
            "/edges/0/from": ("E_EDGE_REF", 'Did you mean "player"?'),
            "/edges/0/to": ("E_EDGE_REF", None),
            "/nodes/7/category": ("E_REF_CATEGORY", 'Did you mean "monetization"?'),
            "/nodes/6/parent": ("E_REF_PARENT", 'Did you mean "prestige-reset"?'),
        })
        value = sample()
        value["nodes"][6]["parent"] = "payment-gate"
        parent_hint = self.problems(value)[0]["hint"]
        self.assertNotEqual(parent_hint, 'Did you mean "payment-gate"?')
        for mode, focus in [("integrated", "trust"), ("category", None), ("category", "zzzzzz")]:
            self.assertIsNone(self.problems(dict(sample(), view_mode=mode, focus_category=focus))[0]["hint"])

    def test_text_order_question_and_unicode(self):
        for text, code in [(False, "E_FIELD_TYPE"), (" \t\n", "E_TEXT_BLANK"), ("x" * 162 + "\r", "E_TEXT_MULTILINE"),
                           ("x" * 162 + "\0", "E_TEXT_CONTROL"), ("x\ud800", "E_TEXT_CONTROL"), ("x" * 161, "E_TEXT_LENGTH")]:
            spec = sample()
            spec["nodes"][0]["summary"] = text
            with self.subTest(code=code):
                self.assertEqual(self.pairs(spec), [(code, "/nodes/0/summary")])
        for linebreak in "\n\r\v\f\x85\u2028\u2029":
            self.assertEqual(self.pairs({**sample(), "title": "A" + linebreak + "B"}), [("E_TEXT_MULTILINE", "/title")])
        for question in ["No mark", "Which? Why?", "  ?", "Why\uff1f?", "One? "]:
            self.assertEqual(self.pairs({**sample(), "sharp_question": question}), [("E_QUESTION_SHAPE", "/sharp_question")])
        good = {**sample(), "sharp_question": "What changes\uff1f", "handoff_prompt": "Scope\nDo not touch",
                "title": "  e\u0301  "}
        self.assertEqual(r.validate(encoded(good))["title"], good["title"])
        for bad in ["Scope\r\nNext", "A\u2029B", "A\tB"]:
            self.assertEqual(len(self.problems({**good, "handoff_prompt": bad})), 1)

    def test_references_and_edges(self):
        value = sample()
        value["nodes"][1]["id"] = value["nodes"][0]["id"]
        value["categories"].append(copy.deepcopy(value["categories"][0]))
        value["categories"].append({"id": "empty", "label": "Empty"})
        value["nodes"][0]["category"] = "missing"
        value["nodes"][6]["parent"] = value["nodes"][6]["id"]
        value["focus_category"] = "trust"
        value["edges"][0].update({"from": "absent", "to": "absent"})
        value["edges"].append(copy.deepcopy(value["edges"][0]))
        del value["next_prompts"]["category"]["trust"]
        value["next_prompts"]["category"]["extra"] = "Extra"
        pairs = self.pairs(value)
        for item in [("E_REF_CATEGORY", "/nodes/0/category"), ("E_REF_PARENT", "/nodes/6/parent"),
                     ("E_ID_DUPLICATE", "/nodes/1/id"), ("E_ID_DUPLICATE", "/categories/3/id"),
                     ("E_CATEGORY_EMPTY", "/categories/4"), ("E_FOCUS", "/focus_category"),
                     ("E_EDGE_REF", "/edges/0/from"), ("E_EDGE_REF", "/edges/0/to"),
                     ("E_EDGE_SELF_LOOP", "/edges/0"), ("E_EDGE_DUPLICATE", "/edges/29"),
                     ("E_PROMPT_KEYS", "/next_prompts/category"), ("E_PROMPT_KEYS", "/next_prompts/category/extra")]:
            self.assertIn(item, pairs)
        missing = next(e for e in self.problems(value) if e["path"] == "/next_prompts/category")
        self.assertIn("empty", missing["message"])
        self.assertIn("trust", missing["message"])
        value = sample()
        for parent in ["not-found", "payment-gate"]:
            value["nodes"][6]["parent"] = parent
            self.assertIn(("E_REF_PARENT", "/nodes/6/parent"), self.pairs(value))
        for focus in [None, "not-found"]:
            self.assertEqual(self.pairs({**sample(), "view_mode": "category", "focus_category": focus}),
                             [("E_FOCUS", "/focus_category")])
        value = sample()
        value["nodes"].extend(dict(value["nodes"][0], id=f"extra-{i}") for i in range(17))
        self.assertIn(("E_MACRO_LIMIT", "/nodes"), self.pairs(value))

    def test_numeric_sort_and_phases(self):
        value = sample()
        for i in (11, 1, 2):
            value["nodes"][i]["extra"] = i
        value["edges"][0]["to"] = "missing"
        paths = [e["path"] for e in self.problems(value)]
        self.assertEqual(paths, ["/nodes/1/extra", "/nodes/2/extra", "/nodes/11/extra"])
        entries = [r.issue(code, path, "Issue.") for code, path in
                   [("B", "/t/id"), ("Z", "/t"), ("A", "/t/10"), ("B", "/t/2"), ("A", "/t/2")]]
        self.assertEqual([(e["path"], e["code"]) for e in sorted(entries, key=r.issue_order)],
                         [("/t", "Z"), ("/t/2", "A"), ("/t/2", "B"), ("/t/10", "A"), ("/t/id", "B")])

    def diagnostic_pairs(self, spec):
        graph = r.Graph(r.validate(encoded(spec)))
        return [(e["code"], e["path"]) for e in r.warnings_for(graph, graph.project("macro"))]

    def test_warning_coverage(self):
        self.assertEqual(self.diagnostic_pairs(sample()), [])
        value = sample()
        value["nodes"].extend(dict(value["nodes"][0], id=f"extra-{i}", critical=True) for i in range(15))
        value["nodes"][0]["label"] = "Mine\u2605"
        value["categories"][0]["label"] += "\u2605"
        value["edges"][0]["label"] += "\u2605"
        value["next_prompts"]["integrated"] = "Redraw."
        warnings = self.diagnostic_pairs(value)
        for item in [("W_ORPHAN_NODE", "/nodes/21"), ("W_DISCONNECTED", "/edges"),
                     ("W_MACRO_CROWDED", "/nodes"), ("W_CATEGORY_CROWDED", "/categories/0"),
                     ("W_CRITICAL_MANY", "/nodes"), ("W_LABEL_NON_ENGLISH", "/nodes/0/label"),
                     ("W_LABEL_NON_ENGLISH", "/categories/0/label"), ("W_LABEL_NON_ENGLISH", "/edges/0/label"),
                     ("W_PROMPT_NAMES", "/next_prompts/integrated"), ("W_PROMPT_NAMES", "/next_prompts/category/loop")]:
            self.assertIn(item, warnings)

    def test_code_density_signals_and_scope(self):
        value = sample()
        value["nodes"][0].update(summary="Check a.json", details=["See user_id", "Read GET /queue"])
        value["nodes"][1]["summary"] = "Run check() when x == y"
        value["nodes"][1]["details"] = ["Saves as one_file"]
        value["thesis"] = "def settle(x) {data}"
        value["handoff_prompt"] = "Read x.json and some_id"
        value["next_prompts"]["integrated"] += " Check x.json and some_id."
        self.assertEqual(self.diagnostic_pairs(value), [("W_CODE_DENSE", "/nodes/0"), ("W_CODE_DENSE", "/nodes/1/summary"),
                                                       ("W_CODE_DENSE", "/thesis")])
        terms = [chr(96), "call(x)", "x += y", "SELECT A FROM B", "{abc}", "file.ts", "GET /x", "user_id"]
        for i, term in enumerate(terms):
            self.assertIsNotNone(r.SIGNALS[i].search(term))

    def test_cli_usage_views_and_io(self):
        with tempfile.TemporaryDirectory() as work:
            out = Path(work)
            def failure(args, code, expected, status):
                result = self.envelope(run_cli(*args, "--json"), code)
                self.assertEqual(result["status"], status)
                self.assertEqual([(e["code"], e["path"]) for e in result["errors"]], [(expected, "")])
                self.assertFalse(result["ok"])
                self.assertIsNone(result["stats"])
                self.assertEqual(result["warnings"], [])
            for args in [[], ["--input"], ["--unknown"], ["outside"], ["--input", FIXTURE],
                         ["--input", FIXTURE, "--validate-only", "--validate-only"],
                         ["--input", FIXTURE, "--validate-only", "--output-dir", out],
                         ["--input", FIXTURE, "--validate-only", "--format", "html"],
                         ["--input", FIXTURE, "--format", "other", "--output-dir", out]]:
                with self.subTest(args=args):
                    failure(args, 2, "E_USAGE", "usage_error")
            failure(["--input", out / "absent", "--validate-only", "--view", "micro:BAD"], 2, "E_VIEW_FLAG", "usage_error")
            failure(["--input", FIXTURE, "--validate-only", "--view", "micro:absent"], 2, "E_VIEW_FLAG", "usage_error")
            failure(["--input", out / "absent", "--validate-only"], 3, "E_INPUT_MISSING", "io_error")
            failure(["--input", out, "--validate-only"], 3, "E_INPUT_READ", "io_error")
            blocked = out / "blocked"
            blocked.write_bytes(b"kept")
            failure(["--input", FIXTURE, "--output-dir", blocked], 3, "E_OUTPUT_WRITE", "io_error")
            graph = r.Graph(sample())
            with patch.object(r, "TEMPLATE", out / "absent"), self.assertRaises(r.BlueprintError) as error:
                r.render_html(graph, graph.project("macro"))
            self.assertEqual(error.exception.errors[0]["code"], "E_INPUT_READ")
            with patch.object(r.os, "replace", side_effect=OSError("write failed")), self.assertRaises(r.BlueprintError):
                r.publish({"html": b"document"}, str(out))
            self.assertEqual(list(out.iterdir()), [blocked])
