"""T9 validates the public suite's structure. Behavior scoring belongs to the evaluator."""
import hashlib
import json
from pathlib import PurePosixPath

from support import ContractCase, SKILL, TESTS

OPERATIONS = set("""mode focus_is focus_contains directed_path directed_cycle linked projection_bounded
spec_valid spec_reused no_spec no_render has_mermaid no_mermaid widget_sent fences_only question_count
max_words next_prompts skip_line verdict_first not_because_lines no_offer no_menu no_vendor skills_loaded_only
writes_only""".split())


class T9PublicEvals(ContractCase):
    def test_cases_checks_and_verbatim_contract(self):
        suite = json.loads(self.delivered(SKILL / "evals/evals.json").read_bytes())
        prompts = json.loads((TESTS / "contract_text.json").read_bytes())["prompts"]
        self.assertEqual(set(suite), {"skill_name", "evals", "x_format", "host_profiles", "common_assertions",
                                      "common_checks", "rubric"})
        self.assertEqual(suite["skill_name"], SKILL.name)
        self.assertEqual(suite["x_format"], "vibe-evals/1")
        self.assertEqual(set(suite["host_profiles"]), {"offline", "no_python", "widget_ok", "widget_error"})
        cases = suite["evals"]
        self.assertEqual([c["id"] for c in cases], list(range(1, 15)))
        self.assertEqual([c["slug"] for c in cases], list(prompts))
        verdict = {"op": "verdict_first"}
        self.assertEqual(suite["common_checks"]["direct"][0], verdict)
        self.assertEqual(cases[12]["checks"], [])
        self.assertEqual(cases[13]["checks"], [{"op": "mode", "value": "integrated"},
                         {"op": "directed_path", "roles": ["collect", "approve", "deliver"]},
                         {"op": "writes_only", "globs": ["blueprints/**"]}])
        text_rows = []
        for case in cases:
            with self.subTest(slug=case["slug"]):
                self.assertEqual(set(case), {"id", "prompt", "expected_output", "files", "assertions", "slug",
                                             "mode", "host_profiles", "roles", "checks", "review"})
                self.assertEqual(case["prompt"], prompts[case["slug"]])
                mode = "narrowing" if case["id"] in (8, 9, 13) else "piece" if case["id"] in (5, 12) else "direct"
                self.assertEqual(case["mode"], mode)
                common = suite["common_assertions"][mode]
                self.assertEqual(case["assertions"][:len(common)], common)
                text_rows.append([case["expected_output"], case["assertions"][len(common):]])
                self.assertTrue(set(case["host_profiles"]) <= suite["host_profiles"].keys())
                for path in case["files"]:
                    rel = PurePosixPath(path)
                    self.assertFalse(rel.is_absolute() or ".." in rel.parts)
                    self.delivered(SKILL / path)
                self.assertEqual(case["files"], ["evals/files/idle-mining.blueprint.json"] if case["id"] == 11 else [])
                effective_checks = [*suite["common_checks"][mode], *case["checks"]]
                self.assertEqual(effective_checks.count(verdict), int(mode != "narrowing"))
                for check in effective_checks:
                    self.assertIn(check["op"], OPERATIONS)
                    for role in check.get("roles", []) + check.get("outside", []):
                        self.assertIn(role, case["roles"])
                        self.assertTrue(case["roles"][role])
                    for key in ("only_profile", "unless_profile"):
                        if key in check:
                            self.assertIn(check[key], suite["host_profiles"])
                if mode == "direct":
                    globs = ["evals/files/**"] if case["id"] == 11 else ["blueprints/**"]
                    self.assertIn({"op": "writes_only", "globs": globs}, case["checks"])
        self.assertEqual(list(suite["common_assertions"]), ["direct", "narrowing", "piece"])
        self.assertEqual(list(suite["common_checks"]), ["direct", "narrowing", "piece"])
        transcript = [*suite["common_assertions"].values(), suite["rubric"], text_rows]
        digest = hashlib.sha256(json.dumps(transcript, ensure_ascii=True, separators=(",", ":")).encode()).hexdigest()
        self.assertEqual(digest, "08c17882a658173b29ee2cb25496949534f7cab0ff9c0e1a95f6364ed11869cd",
                         "Public assertions, rubric, or expected outputs differ from the locked text.")
