"""T7-T8 verify published bytes, projections, offline markup and its security boundary."""
import ast
import base64
import hashlib
from html.parser import HTMLParser
import json
from itertools import islice
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

from support import ContractCase, FIXTURE, SCRIPT, TESTS, encoded, renderer as r, run_cli, sample


class T7Output(ContractCase):
    def test_golden_views_envelope_and_mtime(self):
        golden = {"macro": ("macro.mmd", "21ecf9141a7155235be65550e106f0e9915c952f0be2f5cbe6925bb55aef6a27", 14, 21, 0),
                  "micro:trust": ("micro-trust.mmd", "fa1b96742ac04fa5e15fcfb09f428fc6303c41c5bae1a7256fb64a2605c6cb4a", 11, 11, 4)}
        with tempfile.TemporaryDirectory() as directory:
            args = ["--input", "-", "--format", "all", "--output-dir", "./space \u00e9/", "--json"]
            folder = Path(directory) / "space \u00e9"
            source = FIXTURE.read_bytes()
            for name, (file, digest, nodes, edges, boundary) in golden.items():
                expected = (TESTS / "golden" / file).read_bytes()
                self.assertEqual(hashlib.sha256(expected).hexdigest(), digest)
                kwargs = dict(data=source, cwd=directory)
                cli_args = [*args, "--view", name]
                env = self.envelope(run_cli(*cli_args, env={"PYTHONHASHSEED": "1"}, **kwargs))
                self.assertEqual(list(env), ["ok", "status", "schema", "view", "output_dir", "artifacts",
                                             "mermaid", "warnings", "errors", "stats"])
                self.assertIs(env["ok"], True)
                self.assertEqual((env["status"], env["schema"], env["view"], env["output_dir"]),
                                 ("rendered", "vibe-blueprint-result/1", name, "./space \u00e9"))
                self.assertEqual(env["warnings"], [])
                self.assertEqual(env["errors"], [])
                self.assertEqual(env["mermaid"].encode(), expected)
                self.assertEqual((folder / "blueprint.mmd").read_bytes(), expected)
                stats = env["stats"]
                self.assertEqual(list(stats), ["categories", "nodes", "macro_nodes", "micro_nodes", "edges",
                                               "critical", "view_nodes", "view_edges", "boundary_nodes"])
                self.assertEqual(list(stats.values()), [3, 21, 14, 7, 29, 5, nodes, edges, boundary])
                self.assertTrue(all(type(n) is int for n in stats.values()))
                self.assertEqual([a["format"] for a in env["artifacts"]], ["html", "mermaid", "widget"])
                for a in env["artifacts"]:
                    self.assertEqual(list(a), ["format", "path", "sha256", "bytes"])
                    self.assertTrue(a["path"].startswith("./space \u00e9/"))
                    content = (Path(directory) / a["path"]).read_bytes()
                    self.assertEqual((hashlib.sha256(content).hexdigest(), len(content)), (a["sha256"], a["bytes"]))
                for f in folder.iterdir():
                    os.utime(f, ns=(1_600_000_000_000_000_000, 1_600_000_000_000_000_000))
                mtimes = {f.name: f.stat().st_mtime_ns for f in folder.iterdir()}
                for seed in ("2", "3"):
                    data = json.dumps(sample(), sort_keys=True).encode() if seed == "3" else source
                    again = run_cli(*cli_args, data=data, cwd=directory, env={"PYTHONHASHSEED": seed, "PYTHONIOENCODING": "ascii"})
                    self.assertEqual(self.envelope(again), env)
                    self.assertEqual({f.name: f.stat().st_mtime_ns for f in folder.iterdir()}, mtimes)

    def test_formats_defaults_and_human_output(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory) / "new" / "folder"
            spec = dict(sample(), view_mode="category", focus_category="trust")
            result = run_cli("--input", "-", "--validate-only", data=encoded(spec), cwd=directory)
            self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b"valid\n", b""))
            self.assertFalse(list(Path(directory).iterdir()))
            input_path = Path(directory) / "input \u03bb" / "saved map \u00e9.json"
            input_path.parent.mkdir()
            input_path.write_bytes(encoded(spec))
            from_path = self.envelope(run_cli("--input", input_path, "--validate-only", "--json", cwd=directory))
            self.assertEqual((from_path["view"], from_path["artifacts"], from_path["output_dir"]),
                             ("micro:trust", [], None))
            result = run_cli("--input", "-", "--output-dir", "new/folder", data=encoded(spec), cwd=directory)
            self.assertEqual(result.stdout.splitlines(), [b"new/folder/blueprint.html", b"new/folder/blueprint.mmd"])
            self.assertEqual(result.returncode, 0)
            self.assertEqual((folder / "blueprint.mmd").read_bytes(), (TESTS / "golden/micro-trust.mmd").read_bytes())
            untouched = folder / "blueprint.mmd"
            untouched.write_bytes(b"keep\n")
            for key in ("widget", "html", "mermaid"):
                env = self.envelope(run_cli("--input", FIXTURE, "--output-dir", folder, "--format", key, "--json"))
                self.assertEqual([a["format"] for a in env["artifacts"]], [key])
                if key != "mermaid":
                    self.assertEqual(untouched.read_bytes(), b"keep\n")
            self.assertFalse(list(folder.glob(".vibe-tmp-*")))
        self.assertEqual(run_cli("--help").returncode, 0)
        self.assertIn(b"--validate-only", run_cli("--help").stdout)
        bad = run_cli("--input", "-", "--validate-only", data=encoded(dict(sample(), titel="wrong")))
        self.assertEqual(bad.returncode, 2)
        self.assertEqual(bad.stdout, b"")
        self.assertIn(b'error E_FIELD_UNKNOWN /titel:', bad.stderr)
        self.assertIn(b' Hint: Did you mean "title"?', bad.stderr)
        usage = run_cli()
        self.assertEqual(usage.returncode, 2)
        self.assertTrue(usage.stderr.startswith(b"error E_USAGE: "), usage.stderr)
        noisy = sample()
        noisy["next_prompts"]["integrated"] = "Redraw."
        result = run_cli("--input", "-", "--validate-only", data=encoded(noisy))
        self.assertIn(b"warning W_PROMPT_NAMES /next_prompts/integrated:", result.stderr)
        self.assertEqual(result.returncode, 0)

    def test_version_gate_and_python38_parse(self):
        ast.parse(SCRIPT.read_text(encoding="utf-8"), feature_version=(3, 8))
        code = ("import runpy,sys;sys.version_info=(3,8,0);sys.argv=[sys.argv[1],'--json'];"
                "runpy.run_path(sys.argv[0],run_name='__main__')")
        proc = subprocess.run([sys.executable, "-B", "-c", code, str(SCRIPT)], capture_output=True)
        env = self.envelope(proc, 3)
        self.assertEqual((env["status"], env["errors"][0]["code"], env["errors"][0]["path"]),
                         ("io_error", "E_PYTHON_VERSION", ""))

    def test_escapes_and_dropped_merged_edges(self):
        special = '"#&:;<>[]' + chr(96) + '{|}'
        escaped = "#34;#35;#38;#58;#59;#60;#62;#91;#93;#96;#123;#124;#125;"
        spec = sample()
        for entry in [spec["nodes"][0], spec["categories"][0], spec["edges"][0]]:
            entry["label"] = special
        spec["nodes"][1]["label"] = "Lifestyle Ratio:<1"
        spec["nodes"][2]["label"] = "end"
        graph = r.Graph(r.validate(encoded(spec)))
        source = r.mermaid(graph, graph.project("macro"))
        self.assertEqual(source.count(escaped), 3)
        self.assertIn("Lifestyle Ratio#58;#60;1", source)
        self.assertIn('[("end")]', source)
        self.assertNotRegex(source, r"^\s*(?:click|style|linkStyle|%%)")
        self.assertIn("verified gems, once (+1)", source)
        self.assertEqual(source.count(" (+1)"), 2)

    def test_publish_order_and_failure_cleanup(self):
        with tempfile.TemporaryDirectory() as directory:
            order = []
            real_replace = os.replace
            def record(src, dst):
                self.assertTrue(Path(src).parent.name.startswith(".vibe-tmp-"))
                order.append(Path(dst).name)
                real_replace(src, dst)
            with patch.object(r.os, "replace", side_effect=record):
                r.publish({"widget": b"w", "html": b"h", "mermaid": b"m"}, directory)
            self.assertEqual(order, ["blueprint.mmd", "blueprint.widget.json", "blueprint.html"])
            self.assertFalse(list(Path(directory).glob(".vibe-tmp-*")))


class PageMarkup(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.tags = []
        self.scripts = []
        self.script = None
        self.feed(source)
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags.append((tag, attrs))
        if tag == "script":
            self.script = []
            self.scripts.append((attrs, self.script))

    def handle_endtag(self, tag):
        if tag == "script":
            self.script = None

    def handle_data(self, value):
        if self.script is not None:
            self.script.append(value)


def maximum_sample():
    spec = sample()
    spec.update(title="T" * 80, domain="hybrid", thesis="t" * 200, assumptions=["a" * 160] * 3,
                sharp_question="Q" * 199 + "?", handoff_prompt="H" * 1200)
    spec["categories"] = [{"id": "c" + str(i).zfill(63), "label": "C" * 40, "summary": "c" * 160} for i in range(12)]
    nodes = []
    for i in range(120):
        ci = i % 12
        record = {"id": "n" + str(i).zfill(63), "label": "N" * 40,
                  "category": spec["categories"][ci]["id"], "summary": "n" * 160, "details": ["D" * 160] * 8}
        if i >= 30:
            record.update(level="micro", parent=nodes[ci]["id"])
        nodes.append(record)
    spec["nodes"] = nodes
    spec["edges"] = [{"from": nodes[i % 120]["id"], "to": nodes[(i % 120 + 1 + i // 120) % 120]["id"],
                      "label": "E" * 40} for i in range(300)]
    spec["next_prompts"] = {"integrated": "P" * 600, "category": {c["id"]: "P" * 600 for c in spec["categories"]}}
    return spec


class T8HTML(ContractCase):
    def test_csp_dom_resources_and_widget(self):
        with tempfile.TemporaryDirectory() as out:
            env = self.envelope(run_cli("--input", FIXTURE, "--format", "all", "--output-dir", out, "--json"))
            page = (Path(out) / "blueprint.html").read_bytes().decode("utf-8")
            widget_raw = (Path(out) / "blueprint.widget.json").read_bytes()
            widget = json.loads(widget_raw)
            self.assertEqual(list(widget), ["schema", "tag", "title", "view", "html", "mermaid"])
            self.assertEqual(widget, dict(schema="vibe-blueprint-widget/1",
                             tag=dict(name="GenerateWidget", type="inline_visualization", height="600px"),
                             title=sample()["title"], view="macro", html=page, mermaid=env["mermaid"]))
            self.assertEqual(widget_raw, (json.dumps(widget, ensure_ascii=False, indent=2) + "\n").encode())
        markup = PageMarkup(page)
        self.assertEqual(len(markup.scripts), 2)
        scripts = ["".join(d) for attrs, d in markup.scripts if attrs.get("type") != "application/json"]
        self.assertEqual(len(scripts), 1)
        digest = base64.b64encode(hashlib.sha256(scripts[0].encode()).digest()).decode()
        meta = [attrs for tag, attrs in markup.tags if tag == "meta"]
        self.assertEqual(meta[:2], [{"charset": "utf-8"}, {"http-equiv": "Content-Security-Policy",
            "content": "default-src 'none'; style-src 'unsafe-inline'; script-src 'sha256-" + digest
                       + "'; img-src data:; base-uri 'none'; form-action 'none'"}])
        self.assertRegex(page, r'<meta charset="utf-8">\s*<meta http-equiv="Content-Security-Policy"')
        for tag, attrs in markup.tags:
            self.assertFalse({"src", "action", "formaction", "srcset", "poster", "xlink:href"} & attrs.keys(), (tag, attrs))
            self.assertFalse(any(k.startswith("on") for k in attrs), (tag, attrs))
            self.assertTrue(attrs.get("href", "#").startswith("#"))
            self.assertFalse(any(re.search(r"https?:", v or "", re.I) for v in attrs.values()))
        self.assertNotRegex(scripts[0], r"\b(?:innerHTML|outerHTML|insertAdjacentHTML|eval|fetch|XMLHttpRequest|WebSocket)\b"
                                          r"|document\.write|new\s+Function|set(?:Timeout|Interval)\s*\(\s*['\"]")
        self.assertNotIn("{{", page)
        self.assertEqual(sum(tag == "svg" for tag, _ in markup.tags), 4)
        self.assertEqual(sum("data-view" in a for _, a in markup.tags), 4)
        self.assertEqual(sum("data-view" in a and a["aria-pressed"] == "true" for _, a in markup.tags), 1)
        data = json.loads(next("".join(parts) for attrs, parts in markup.scripts if attrs.get("id") == "vb-data"))
        graph = r.Graph(sample())
        for view in data["views"]:
            def source_line(i):
                line = data["sourceLines"][i]
                if isinstance(line, str):
                    return line
                return line[0] + '"' + data["sourceLabels"][line[1]] + '"' + line[2]
            restored = "\n".join(map(source_line, view["lines"])) + "\n"
            self.assertEqual(restored, r.mermaid(graph, graph.project(view["name"])))
        self.assertIn('<html lang="en">', page)
        self.assertIn("prefers-color-scheme: dark", page)
        for tag, attrs in markup.tags:
            if "data-node" in attrs:
                self.assertEqual((tag, attrs["role"], attrs["tabindex"]), ("g", "button", "0"))
                self.assertIn(": ", attrs["aria-label"])

    def test_director_controls_and_lane_order(self):
        spec = sample()
        graph = r.Graph(spec)
        view = graph.project("micro:trust")
        page = r.render_html(graph, view)
        self.assertIn('id="map-scale"', page)
        self.assertIn("Actual size / Fit to view", page)
        self.assertIn("Whole system (Macro)", page)
        self.assertIn("Zoom in (Micro):", page)
        self.assertIn("Prompt for this view", page)
        self.assertIn("Pick a part above to switch to its zoom-in prompt.", page)
        self.assertLess(page.index('class="canvas"'), page.index('class="inspector"'))
        self.assertLess(page.index('class="inspector"'), page.index("<h2>Open question</h2>"))
        self.assertLess(page.index("<h2>Open question</h2>"), page.index('<div class="resources">'))
        self.assertIn("Where results leave the system or value is spent", page)
        for label in ("Who acts", "Input", "Step", "Check", "Record", "Output", "Outside service"):
            self.assertIn("<dt>" + label + "</dt>", page)
            self.assertIn('class="kind" x="13" y="19">' + label + "</text>", page)
        for hook in ("has-selection", "edge-active", "neighbor-active", "connection-number"):
            self.assertIn(hook, page)
        for domain, label in r.DOMAIN_LABELS.items():
            spec["domain"] = domain
            self.assertIn('<p class="domain">' + r.html_text(label) + "</p>", r.render_html(graph, view))
        svg = r.svg_view(graph, view, 3)
        self.assertEqual(svg.count("Zoomed in"), 1)
        self.assertEqual(svg.count('class="focus-lane"'), 1)
        labels = [r.html_text(c["label"]) for c in graph.categories]
        self.assertEqual(re.findall(r'<text class="lane"><title>(.*?)</title>', svg), labels)
        self.assertNotIn('class="focus-lane"', r.svg_view(graph, graph.project("macro"), 0))
        self.assertEqual(r.wrapped_label("Cloud Save & Anti-Cheat"), ["Cloud Save &", "Anti-Cheat"])

    def test_routes_distribute_tracks_and_keep_badges_off_cards(self):
        positions = {0: (24, 61), 1: (24 + r.COLUMN, 61), 2: (24 + r.COLUMN, 61 + r.ROW)}
        edges = [r.Link(0, 1, "flow", "across", 0), r.Link(1, 0, "signal", "back", 1)]
        edges.extend(r.Link(0, 2, "flow", "across", i) for i in range(2, 10))
        svg = r.svg_edges(r.View("macro", list(positions), set(), edges), positions, 2 * r.COLUMN + 20)
        paths = [a for tag, a in PageMarkup(svg).tags if tag == "path"]
        self.assertEqual(len(paths), 10)
        for path in paths[:2]:
            self.assertRegex(path["d"], r"^M\d+ \d+H\d+$")
        self.assertNotEqual(paths[0]["d"].split(" ")[1].split("H")[0], paths[1]["d"].split(" ")[1].split("H")[0])
        rails = [int(re.search(r"H(\d+)V", path["d"])[1]) for path in paths[2:]]
        self.assertEqual(rails, sorted(set(rails)))
        spacings = [b - a for a, b in zip(rails, rails[1:])]
        self.assertLessEqual(max(spacings) - min(spacings), 1)
        for path in paths:
            x, y = map(int, path["data-badge"].split())
            for left, top in positions.values():
                self.assertTrue(x + 13 < left or x - 13 > left + r.CARD_W or y + 8 < top or y - 8 > top + r.CARD_H)

    def test_text_boundaries_and_multiline_handoff(self):
        spec = sample()
        a = "</script><img src=x onerror=alert(1)>"
        b = '"\'><svg onload=alert(1)>'
        spec["title"] = a
        spec["nodes"][0].update(label=b, summary=a)
        spec["categories"][0]["label"] = b
        spec["edges"][0]["label"] = a
        spec["handoff_prompt"] = a + "\n" + b
        graph = r.Graph(r.validate(encoded(spec)))
        page = r.render_html(graph, graph.project("micro:trust"))
        parsed = PageMarkup(page)
        self.assertNotIn(a, page)
        self.assertNotIn(b, page)
        self.assertFalse(any(tag == "img" or "onload" in attr or "onerror" in attr for tag, attr in parsed.tags))
        data_script = ["".join(data) for attrs, data in parsed.scripts if attrs.get("id") == "vb-data"][0]
        self.assertNotRegex(data_script, "[<>&\u2028\u2029]")
        self.assertIn(r"\u003c/script\u003e", data_script)
        self.assertEqual(json.loads(data_script)["nodes"][0]["label"], b)
        self.assertIn('data-copy="handoff"', page)
        self.assertIn('id="handoff">' + r.html_text(spec["handoff_prompt"]) + "</pre>", page)
        self.assertIn('<title>' + r.html_text(a) + '</title>', page)
        self.assertIn('data-view="3" aria-pressed="true"', page)
        unsafe = "<>&\u2028\u2029"
        escaped = r.json_data(unsafe)
        self.assertEqual(escaped, r'"\u003c\u003e\u0026\u2028\u2029"')
        self.assertEqual(json.loads(escaped), unsafe)
        spec["title"] = "{{literal}}"
        braces_graph = r.Graph(r.validate(encoded(spec)))
        braces = r.render_html(braces_graph, braces_graph.project("macro"))
        self.assertNotIn("{{", braces)
        self.assertIn("&#123;&#123;literal}}", braces)
        self.assertEqual(json.loads(r.json_data(spec["title"])), spec["title"])
        details = ["A<&>" * 40]
        packed = r.compact_text_list(details)
        self.assertEqual(json.loads(base64.b64decode(packed["utf8"])), details)
        # Line separators are rejected before any untrusted spec enters a template.
        for sep in ("\u2028", "\u2029"):
            spec["nodes"][0]["summary"] = "a" + sep + "b"
            with self.assertRaises(r.BlueprintError) as caught:
                r.validate(encoded(spec))
            self.assertEqual(caught.exception.errors[0]["code"], "E_TEXT_MULTILINE")

    def test_size_and_time(self):
        for value, seconds, limit in [(sample(), 1, 150_000), (maximum_sample(), 2, 2_000_000)]:
            with self.subTest(count=len(value["nodes"])), tempfile.TemporaryDirectory() as out:
                start = time.perf_counter()
                env = self.envelope(run_cli("--input", "-", "--output-dir", out, "--json", data=encoded(value)))
                elapsed = time.perf_counter() - start
                self.assertLess(elapsed, seconds)
                self.assertLessEqual(env["artifacts"][0]["bytes"], limit)

    def test_maximum_mixed_unicode_and_escaping(self):
        spec = maximum_sample()
        nodes = spec["nodes"]
        for i, node in enumerate(nodes):
            node.update(label='"' * 40, summary='"' * 160, critical=True,
                        details=["\U0001f680" * 153 + f"{i:04d}{j:03d}" for j in range(8)])
            if i >= 30:
                parent = nodes[(i - 30) % 30]
                node.update(parent=parent["id"], category=parent["category"])
        # Connect each macro block's child to all eleven outside categories.
        # Endpoints fold differently in Macro and the two incident Micro views.
        pairs = [(a, (a + delta) % 30) for delta in range(1, 30) for a in range(30)
                 if a % 12 != (a + delta) % 30 % 12]
        touched, chosen = set(), []
        for a, b in pairs:
            crossings = {(a, b % 12), (b, a % 12)}
            if crossings - touched:
                chosen.append((a, b))
                touched |= crossings
        already_chosen = set(chosen)
        more = (pair for pair in pairs if pair not in already_chosen)
        chosen.extend(islice(more, 300 - len(chosen)))
        self.assertEqual(len(touched), 330)
        for i, (edge, (a, b)) in enumerate(zip(spec["edges"], chosen)):
            edge.update({"from": nodes[30 + a]["id"], "to": nodes[60 + b]["id"], "label": "&" * 37 + f"{i:03d}"})
        spec["next_prompts"]["category"] = {c["id"]: "&" * 600 for c in spec["categories"]}
        raw = json.dumps(spec, ensure_ascii=False).encode()
        with tempfile.TemporaryDirectory() as out:
            start = time.perf_counter()
            env = self.envelope(run_cli("--input", "-", "--output-dir", out, "--json", data=raw))
            self.assertLess(time.perf_counter() - start, 2)
            self.assertLessEqual(env["artifacts"][0]["bytes"], 2_000_000)
