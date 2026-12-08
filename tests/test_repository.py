"""T1-T5 and T10 verify the files shipped by all owners."""
import hashlib
import json
import re
import sys

from support import ContractCase, FIXTURE, ROOT, SKILL, TESTS, renderer, repository_files

EVIDENCE = json.loads((TESTS / "contract_text.json").read_bytes())
SKILL_NAME = "precode-architect"
SKILL_FILE = SKILL / "SKILL.md"
REFERENCES = {
    "domain-lenses.md": ("Domain lenses", (160, 240, 260), [
        "Contents", "Narrowing funnel", "Universal block grammar",
        *["Lens: " + d for d in renderer.DOMAINS], "One sharp question"]),
    "blueprint-format.md": ("Blueprint format", (130, 200, 220), [
        "Contents", "Spec at a glance", "Fields", "IDs and text", "Views and folding",
        "Limits and warnings", "Errors and fixes", "Running the renderer"]),
    "rendering-and-handoff.md": ("Rendering and handoff", (120, 190, 210), [
        "Contents", "Pick the channel", "Inline widget", "Hand-written Mermaid",
        "Answer skeletons", "Coder handoff", "Anti-drift check"]),
}
FENCE = chr(96) * 3
FORBIDDEN_PATH = re.compile(r"/Users/|/home/|[A-Za-z]:\\|~/|\$\{?CLAUDE_SKILL_DIR|\$\{?SKILL_DIR|\{baseDir\}")


def headings(text):
    return re.findall(r"^(#{1,2}) (.+)$", re.sub(r"^" + FENCE + r"[^\n]*\n.*?^" + FENCE + r"\s*$",
                                                 "", text, flags=re.M | re.S), re.M)


def check_lines(case, name, text, budget):
    n = len(text.splitlines())
    low, high, hard = budget
    case.assertLessEqual(n, hard, name)
    if not low <= n <= high:
        print(f"Note: {name} has {n} lines (target {low}-{high}).", file=sys.stderr)


class T1Layout(ContractCase):
    def test_skill_tree(self):
        required = {"SKILL.md", "scripts/render_blueprint.py", "assets/blueprint-template.html",
                    "assets/blueprint-schema.json", "assets/example.blueprint.json", "evals/evals.json",
                    "evals/files/idle-mining.blueprint.json", *("references/" + name for name in REFERENCES)}
        files = list(repository_files())
        inside = {p.relative_to(SKILL).as_posix() for p in files if p.is_relative_to(SKILL)}
        self.assertFalse(required - inside, f"Required skill files have not been delivered: {sorted(required - inside)}")
        self.assertFalse(inside - required - {"LICENSE.txt"}, f"Unexpected skill files: {inside - required}")
        self.assertEqual([p for p in files if p.name == "SKILL.md"], [SKILL_FILE])
        self.assertFalse(any(p.name == "metadata.json" or p.suffix == ".pyc" for p in files))
        self.assertFalse((ROOT / ".claude-plugin").exists())
        self.assertFalse(any(p.is_dir() for p in SKILL.rglob(".claude-plugin")))
        allowed_dirs = {p.rpartition("/")[0] for p in required if "/" in p} | {"evals"}
        dirs = {p.relative_to(SKILL).as_posix() for p in SKILL.rglob("*")
                if p.is_dir() and "__pycache__" not in p.parts}
        self.assertEqual(dirs, allowed_dirs)

    def test_root_layout(self):
        self.assertEqual(self.delivered(ROOT / ".gitattributes").read_bytes(), b"* text=auto eol=lf\n")
        release = {ROOT / name for name in ("README.md", "LICENSE", ".gitignore", ".github/workflows/ci.yml")}
        for path in repository_files():
            self.assertTrue(path.is_relative_to(SKILL) or path.is_relative_to(TESTS)
                            or path in release or path == ROOT / ".gitattributes", path)
        if (ROOT / ".github/workflows/ci.yml").exists():
            for path in release | {SKILL / "LICENSE.txt"}:
                self.delivered(path)


class T2Frontmatter(ContractCase):
    def test_exact_frontmatter_and_metadata(self):
        text = self.delivered(SKILL_FILE).read_bytes()
        front = b"".join(text.splitlines(keepends=True)[:8])
        self.assertEqual(front, EVIDENCE["frontmatter"].encode("ascii"))
        self.assertEqual(hashlib.sha256(front).hexdigest(), "de56001fe0d819c1970678c4404ae87f45886f54dd018cfc1f686070a9b6543b")
        lines = front.decode("ascii").splitlines()
        self.assertEqual(lines[1], "name: " + SKILL.name)
        self.assertEqual([s.split(":")[0] for s in lines[1:-1]],
                         ["name", "description", "license", "compatibility", "metadata", "  version"])
        description, compatibility = [json.loads(lines[i].split(": ", 1)[1]) for i in (2, 4)]
        self.assertEqual((len(description), description.index("when")), (298, 50))
        self.assertTrue(description.endswith("Not for coding, debugging, code review, or data charts."))
        self.assertNotRegex(description, r'["\\]')
        self.assertEqual(len(compatibility), 175)
        self.assertIn("Python 3.11", compatibility)


class T3Skill(ContractCase):
    def test_outline_and_contract(self):
        text = self.delivered(SKILL_FILE).read_text(encoding="utf-8")
        check_lines(self, "SKILL.md", text, (180, 320, 500))
        wanted = ["Six rules", "Step 0: Triage", "Mode A: Narrow it down", "Mode B: Draw the blueprint",
                  "Render", "Answer layout", "Next-time prompts", "Local coding rules", "Gotchas"]
        self.assertEqual(headings(text), [("#", "Precode Architect"), *(("##", s) for s in wanted)])
        for literal in [EVIDENCE["command"], EVIDENCE["local_rules"], *EVIDENCE["templates"],
                        *EVIDENCE["triggers"], "Decide for me and draw the blueprint."]:
            self.assertIn(literal, text)
        for path in re.findall(r"(?<![\w-])(?:references|scripts|assets)/[A-Za-z0-9_./-]+", text):
            self.delivered(SKILL / path.rstrip("."))
        self.assertNotRegex(text, FORBIDDEN_PATH)


class T4References(ContractCase):
    def test_names_contents_headings_and_fences(self):
        for name, (title, budget, sections) in REFERENCES.items():
            with self.subTest(name=name):
                text = self.delivered(SKILL / "references" / name).read_text(encoding="utf-8")
                check_lines(self, name, text, budget)
                self.assertEqual(headings(text), [("#", title), *(("##", s) for s in sections)])
                toc = text.split("## Contents\n", 1)[1].split("\n## ", 1)[0]
                labels = re.findall(r"^\s*(?:[-*+]|\d+[.)])\s+(.+?)\s*$", toc, re.M)
                labels = [re.sub(r"^\[([^]]+)\]\([^)]*\)$", r"\1", value).strip(chr(96)) for value in labels]
                self.assertEqual(labels, sections[1:])
                self.assertNotRegex(text, FORBIDDEN_PATH)
                for other in REFERENCES.keys() - {name}:
                    self.assertNotIn(other, text)
                fence_lines = re.findall("^" + FENCE + r"([^\n]*)$", text, re.M)
                self.assertEqual(len(fence_lines) % 2, 0)
                self.assertTrue(all(lang in {"json", "mermaid", "text"} for lang in fence_lines[::2]))
                self.assertTrue(all(not s for s in fence_lines[1::2]))

    def test_first_json_example_validates_cleanly(self):
        text = self.delivered(SKILL / "references/blueprint-format.md").read_text(encoding="utf-8")
        match = re.search("^" + FENCE + "json\n(.*?)\n" + FENCE + "$", text, re.M | re.S)
        self.assertIsNotNone(match, "A complete JSON example is required.")
        self.assertLessEqual(len(match[1].splitlines()), 45)
        spec = renderer.validate(match[1].encode())
        graph = renderer.Graph(spec)
        self.assertEqual(renderer.warnings_for(graph, graph.project("macro")), [])


class T5Assets(ContractCase):
    def test_copies_and_schema_hash(self):
        example = self.delivered(SKILL / "assets/example.blueprint.json").read_bytes()
        self.assertEqual(self.delivered(FIXTURE).read_bytes(), example)
        self.assertEqual(hashlib.sha256(example).hexdigest(), "b9dc258f5967fe22963b5f6796b3bd603a941e0a48c9547b6e391cb40629124c")
        blob = self.delivered(SKILL / "assets/blueprint-schema.json").read_bytes()
        self.assertEqual(hashlib.sha256(blob).hexdigest(), "4b77473cb435dbec4e073f7fd504c62aa605ad7f90865b8fe482424b376d7073")

    def test_schema_parity(self):
        schema = json.loads(self.delivered(SKILL / "assets/blueprint-schema.json").read_bytes())
        defs = schema["$defs"]

        def resolve(node):
            return defs[node["$ref"].split("/")[-1]] if "$ref" in node else node

        def compare(rule, node):
            node = resolve(node)
            kind = rule[0]
            if kind == "enum":
                self.assertEqual(set(node["enum"]), set(rule[1]))
            elif kind in ("text", "question", "multiline"):
                self.assertEqual((node["minLength"], node["maxLength"]), (2 if kind == "question" else 1, rule[1]))
            elif kind == "list":
                self.assertEqual((node["minItems"], node["maxItems"]), rule[1:3])
                compare(rule[3], node["items"])
            elif kind == "id":
                self.assertEqual((node["pattern"], node["maxLength"]), ("^" + renderer.ID.pattern + "$", 64))
            elif kind == "nullable_id":
                self.assertIn({"type": "null"}, node["anyOf"])
                compare(("id",), next(n for n in node["anyOf"] if "$ref" in n))
            elif kind == "object":
                self.assertIs(node, defs[{"prompts": "nextPrompts"}.get(rule[1], rule[1])])
            elif kind == "prompt_map":
                self.assertEqual((node["minProperties"], node["maxProperties"]), (1, 12))
                compare(("id",), node["propertyNames"])
                compare(renderer.PROMPT, node["additionalProperties"])
            elif kind == "bool":
                self.assertEqual(node["type"], "boolean")
            elif kind == "version":
                self.assertEqual(node["const"], renderer.SCHEMA)
            else:
                self.fail(kind)

        for name, fields in renderer.RULES.items():
            obj = schema if name == "root" else defs[{"prompts": "nextPrompts"}.get(name, name)]
            self.assertFalse(obj["additionalProperties"])
            self.assertEqual(set(obj["required"]), set(renderer.REQUIRED[name]))
            self.assertEqual(set(obj["properties"]), set(fields))
            for key, rule in fields.items():
                with self.subTest(name=name, key=key):
                    compare(rule, obj["properties"][key])


class T10Language(ContractCase):
    def test_repository_language(self):
        forbidden = re.compile(r"[\u1100-\u11ff\u3130-\u318f\uac00-\ud7af\u3040-\u30ff"
                               r"\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff00-\uffef]")
        for path in repository_files():
            with self.subTest(path=path.relative_to(ROOT)):
                self.assertNotRegex(path.read_text(encoding="utf-8"), forbidden)
