#!/usr/bin/env python3
"""Tests for softui.py. Standard library only; the browser check is skipped (--fast)."""

import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import softui  # noqa: E402


def compile_yaml(text, base=None):
    return softui.compile_spec(softui.load_yaml(text), Path(base or tempfile.mkdtemp()))


def run(*argv):
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = softui.main(list(argv))
    return rc, buf.getvalue()


class DataForms(unittest.TestCase):
    def test_csv_text(self):
        ctx, plan = compile_yaml("title: T\ndata:\n  d: |\n    a,b\n    1,x\n    2,y\nlayout: [{table: d}]")
        self.assertEqual(plan["data"]["d"]["rows"], [{"a": 1, "b": "x"}, {"a": 2, "b": "y"}])
        self.assertEqual(plan["data"]["d"]["types"]["a"], "num")

    def test_toon_text(self):
        ctx, plan = compile_yaml("title: T\ndata:\n  d: |\n    [2]{a,b}:\n    1,x\n    2,y\nlayout: [{table: d}]")
        self.assertEqual(plan["data"]["d"]["rows"][1], {"a": 2, "b": "y"})

    def test_json_file_and_dates_stay_strings(self):
        d = Path(tempfile.mkdtemp())
        (d / "r.json").write_text('[{"day": "2026-01-02", "n": 3}]')
        ctx, plan = compile_yaml("title: T\ndata: {r: r.json}\nlayout: [{table: r}]", d)
        self.assertEqual(plan["data"]["r"]["types"]["day"], "date")
        ctx, plan = compile_yaml("title: T\ndata:\n  r: [{day: 2026-01-02}]\nlayout: [{table: r}]")
        self.assertEqual(plan["data"]["r"]["rows"][0]["day"], "2026-01-02")

    def test_missing_file_is_an_error(self):
        ctx, _ = compile_yaml("title: T\ndata: {r: nope.json}\nlayout: [{text: hi}]")
        self.assertTrue(any("not found" in e for e in ctx.errors))


class Computed(unittest.TestCase):
    def test_add_columns(self):
        ctx, plan = compile_yaml("title: T\ndata:\n  d:\n    rows: [{a: 2, b: 3}]\n"
                                 "    add: {s: a + b, r: 'round(b / a, 2)', big: \"'yes' if b > 2 else 'no'\"}\nlayout: [{table: d}]")
        self.assertEqual(ctx.errors, [])
        self.assertEqual(plan["data"]["d"]["rows"][0], {"a": 2, "b": 3, "s": 5, "r": 1.5, "big": "yes"})

    def test_add_unknown_column_and_unsafe_call(self):
        ctx, _ = compile_yaml("title: T\ndata:\n  d: {rows: [{after: 1}], add: {x: aftr + 1, y: __import__('os')}}\nlayout: [{table: d}]")
        self.assertTrue(any('did you mean "after"' in e for e in ctx.errors))
        self.assertTrue(any("add.y" in e for e in ctx.errors))


class Transforms(unittest.TestCase):
    def test_group_sum_sort_top_pct(self):
        ctx, plan = compile_yaml("title: T\ndata:\n  r: [{s: a, ms: 1}, {s: a, ms: 3}, {s: b, ms: 10}, {s: c, ms: 2}]\n"
                                 "  g: {from: r, group: s, sum: [ms], pct: [ms], sort: -ms, top: 2}\nlayout: [{table: g}]")
        self.assertEqual(ctx.errors, [])
        self.assertEqual(plan["data"]["g"]["rows"], [{"s": "b", "count": 1, "ms": 10, "ms_pct": 62.5},
                                                     {"s": "a", "count": 2, "ms": 4, "ms_pct": 25.0}])

    def test_where_join_explode(self):
        ctx, plan = compile_yaml("title: T\ndata:\n  names: [{id: S1, step: Freeze}, {id: S2, step: Build}]\n"
                                 "  plan:\n    rows: [{id: S2, after: [S1]}, {id: S3, after: [S1, S2]}]\n"
                                 "    explode: after\n    join: {data: names, on: [after, id], cols: [step]}\n"
                                 "    where: {id: '!=S9'}\nlayout: [{table: plan}]")
        self.assertEqual(ctx.errors, [])
        rows = plan["data"]["plan"]["rows"]
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["step"], "Freeze")

    def test_describe_and_corr(self):
        ctx, plan = compile_yaml("title: T\ndata:\n  o: {rows: [{arm: a, m: 1, k: 2}, {arm: a, m: 3, k: 6}, {arm: b, m: 5, k: 1}, {arm: b, m: 7, k: 0}],"
                                 " describe: [m], by: arm}\n  c: {rows: [{x: 1, y: 2}, {x: 2, y: 4}, {x: 3, y: 6}], corr: [x, y]}\nlayout: [{table: o}]")
        self.assertEqual(ctx.errors, [])
        d = plan["data"]["o"]["rows"]
        self.assertEqual((d[0]["arm"], d[0]["n"], d[0]["mean"]), ("a", 2, 2.0))
        self.assertEqual(plan["data"]["c"]["rows"][1]["r"], 1.0)

    def test_bad_column_names_the_columns(self):
        ctx, _ = compile_yaml("title: T\ndata:\n  g: {rows: [{suite: a}], group: zzz}\nlayout: [{table: g}]")
        self.assertTrue(any("Columns: suite" in e for e in ctx.errors))

    def test_nested_parts(self):
        d = Path(tempfile.mkdtemp())
        (d / "x.json").write_text('{"cash": {"bank": 5}, "uc": {"name": "n", "steps": ["a", "b"]}}')
        ctx, plan = compile_yaml("title: T\ndata: {x: x.json}\nlayout: [{table: x.uc.steps}, {kv: {data: x.cash}}]", d)
        self.assertEqual(ctx.errors, [])
        self.assertEqual(plan["data"]["x.uc.steps"]["rows"][1], {"n": 2, "value": "b"})


class NewComponents(unittest.TestCase):
    def test_truth_table_rows(self):
        ctx, plan = compile_yaml("title: T\nlayout:\n- truth: {inputs: [a, b], outputs: {y: a and not b, x: a xor b}}")
        self.assertEqual(ctx.errors, [])
        rows = plan["layout"][0]["p"]["rows"]
        self.assertEqual([(r["y"], r["x"]) for r in rows], [(0, 0), (0, 1), (1, 1), (0, 0)])

    def test_truth_unknown_input(self):
        ctx, _ = compile_yaml("title: T\nlayout:\n- truth: {inputs: [a], outputs: {y: a and c}}")
        self.assertTrue(any("unknown input(s) c" in e for e in ctx.errors))

    def test_er_and_classes(self):
        ctx, plan = compile_yaml("title: T\ndata:\n  s: [{t: users, c: id, ty: uuid, k: pk}, {t: orders, c: user_id, ty: uuid, k: fk, r: users.id}]\n"
                                 "  k: [{n: Order, f: 'id: Id, buyer: User'}, {n: User, f: [id: Id]}]\n"
                                 "layout:\n- er: {data: s, table: t, column: c, type: ty, key: k, ref: r}\n- classes: {data: k, name: n, fields: f}")
        self.assertEqual(ctx.errors, [])
        self.assertIn('users ||--o{ orders : "user_id"', plan["layout"][0]["p"]["src"])
        self.assertIn("Order --> User : buyer", plan["layout"][1]["p"]["src"])

    def test_sankey_cycle_is_an_error(self):
        ctx, _ = compile_yaml("title: T\ndata: {f: [{a: x, b: y, v: 1}, {a: y, b: x, v: 1}]}\nlayout:\n- sankey: {data: f, from: a, to: b, value: v}")
        self.assertTrue(any("cycle: x → y → x" in e for e in ctx.errors))

    def test_decision_weights_from_dataset(self):
        ctx, plan = compile_yaml("title: T\ndata:\n  o: [{name: A, scores: {cost: 3}}]\n  w: [{criterion: cost, weight: 0.5}]\n"
                                 "layout:\n- decision: {data: o, option: name, scores: scores, weights: w}")
        self.assertEqual(plan["layout"][0]["p"]["weights"], {"cost": 0.5})

    def test_signed_graph_edges(self):
        ctx, plan = compile_yaml("title: T\ndata: {e: [{a: x, b: y, s: '-'}]}\nlayout:\n- graph: {data: e, from: a, to: b, sign: s}")
        src = plan["layout"][0]["p"]["src"]
        self.assertIn("-.->", src)
        self.assertIn("linkStyle 0 stroke:#dc3c3d", src)


class RoundTwoFixes(unittest.TestCase):
    def test_where_skips_nulls(self):
        ctx, plan = compile_yaml("title: T\ndata:\n  d: {rows: [{a: 1, b: 2}, {a: 2}], where: {b: '>0'}}\nlayout: [{table: d}]")
        self.assertEqual(len(plan["data"]["d"]["rows"]), 1)

    def test_keyword_column_in_expression(self):
        ctx, plan = compile_yaml("title: T\ndata:\n  d: {rows: [{from: a, to: b, my col: 3}], add: {pair: \"from + '>' + to\", x: '`my col` * 2'}}\n"
                                 "layout: [{table: d}]")
        self.assertEqual(ctx.errors, [])
        self.assertEqual((plan["data"]["d"]["rows"][0]["pair"], plan["data"]["d"]["rows"][0]["x"]), ("a>b", 6))

    def test_pivot_union_group_all_multisort(self):
        ctx, plan = compile_yaml("title: T\ndata:\n  a: [{acc: x, m: jan, v: 1}, {acc: x, m: feb, v: 2}]\n  b: [{acc: y, m: jan, v: 5}]\n"
                                 "  p: {from: a, union: [b], pivot: {index: acc, columns: m, values: v}, sort: [-jan, acc]}\n"
                                 "  t: {from: a, group: all, sum: [v]}\nlayout: [{table: p}]")
        self.assertEqual(ctx.errors, [])
        self.assertEqual(plan["data"]["p"]["rows"][0], {"acc": "y", "jan": 5})
        self.assertEqual(plan["data"]["t"]["rows"], [{"count": 2, "v": 3}])

    def test_bytes_function(self):
        ctx, plan = compile_yaml("title: T\ndata:\n  d: {rows: [{s: 1.5 GB}, {s: 64 kB}], add: {b: bytes(s)}}\nlayout: [{table: d}]")
        self.assertEqual([r["b"] for r in plan["data"]["d"]["rows"]], [1.5 * 1024 ** 3, 64 * 1024])

    def test_pct_on_fractions_becomes_ratio(self):
        ctx, plan = compile_yaml("title: T\ndata: {d: [{m: 0.146}, {m: 0.5}]}\nlayout: [{table: {data: d, fmt: {m: pct}}}]")
        self.assertEqual(plan["layout"][0]["p"]["fmt"], {"m": "ratio"})
        self.assertTrue(any("ratio" in f for f in ctx.fixes))

    def test_truth_from_object(self):
        d = Path(tempfile.mkdtemp())
        (d / "l.json").write_text('{"inputs": ["a", "b"], "outputs": {"y": "a and b"}}')
        ctx, plan = compile_yaml("title: T\ndata: {l: l.json}\nlayout: [{truth: {data: l, highlight: y}}]", d)
        self.assertEqual(ctx.errors, [])
        self.assertEqual(len(plan["layout"][0]["p"]["rows"]), 4)

    def test_graph_cycles(self):
        ctx, plan = compile_yaml("title: T\ndata: {e: [{a: x, b: y}, {a: y, b: x}, {a: y, b: z}]}\nlayout:\n- graph: {data: e, from: a, to: b, cycles: true}")
        p = plan["layout"][0]["p"]
        self.assertEqual(p["cyclelist"], [["x", "y", "x"]])
        self.assertIn("linkStyle 0 stroke:#dc3c3d", p["src"])
        self.assertNotIn("linkStyle 2", p["src"])

    def test_object_file_is_one_row(self):
        d = Path(tempfile.mkdtemp())
        (d / "c.json").write_text('{"bank": 5, "savings": 7}')
        ctx, plan = compile_yaml("title: T\ndata:\n  c: {file: c.json, add: {total: bank + savings}}\nlayout: [{kv: {data: c}}]", d)
        self.assertEqual(plan["data"]["c"]["rows"], [{"bank": 5, "savings": 7, "total": 12}])


class Templates(unittest.TestCase):
    def test_template_fills_numbers(self):
        ctx, plan = compile_yaml("title: T\ncurrency: NZD\ndata:\n  h: [{a: 100, b: 80}, {a: 50, b: 90}]\n"
                                 "layout:\n- callout: 'Net {{ sum h.a - sum h.b | money }} over {{ count h }} months, {{ sum h.a / sum h.b - 1 | ratio }}'")
        self.assertEqual(ctx.errors, [])
        self.assertEqual(plan["layout"][0]["p"]["text"], "Net −$20 over 2 months, −11.8%")

    def test_template_error_lists_columns(self):
        ctx, _ = compile_yaml("title: T\ndata: {h: [{a: 1}]}\nlayout:\n- text: '{{ sum h.zz }}'")
        self.assertTrue(any("Columns: a" in e for e in ctx.errors))

    def test_fold_wraps_in_card(self):
        ctx, plan = compile_yaml("title: T\ndata: {h: [{a: 1}]}\nlayout:\n- table: h\n  title: Raw\n  collapse: true")
        n = plan["layout"][0]
        self.assertEqual((n["c"], n["p"]["title"], n["p"]["collapse"], n["kids"][0]["c"]), ("card", "Raw", True, "table"))


class Repairs(unittest.TestCase):
    def test_typo_component_alias_and_prop(self):
        ctx, plan = compile_yaml("title: T\ndata: {d: [{Name: a, n: 1}]}\nlayout:\n"
                                 "- tabel: {data: d}\n- barchart: {data: d, x_axis: name, y: N}")
        self.assertEqual(ctx.errors, [])
        self.assertEqual([n["c"] for n in plan["layout"]], ["table", "chart"])
        ch = plan["layout"][1]["p"]
        self.assertEqual((ch["kind"], ch["x"], ch["y"]), ("bar", "Name", ["n"]))
        self.assertTrue(all("Next time:" in f for f in ctx.fixes))

    def test_type_field_wins_over_alias_key(self):
        ctx, plan = compile_yaml("title: T\ndata: {d: [{a: 1}]}\nlayout:\n- {type: table, data: d, columns: [a]}")
        self.assertEqual(plan["layout"][0]["c"], "table")
        self.assertEqual(plan["layout"][0]["p"]["cols"], ["a"])

    def test_page_keys_and_stray_components(self):
        ctx, plan = compile_yaml("name: X\ncomponents: [{text: hi}]\ncallout: careful")
        self.assertEqual(plan["title"], "X")
        self.assertEqual([n["c"] for n in plan["layout"]], ["text", "callout"])

    def test_mermaid_header_added(self):
        ctx, plan = compile_yaml("title: T\nlayout:\n- sequence: 'A->>B: hi'")
        self.assertTrue(plan["layout"][0]["p"]["src"].startswith("sequenceDiagram"))

    def test_tone_map_without_column(self):
        ctx, plan = compile_yaml("title: T\ndata: {d: [{sev: high}, {sev: low}]}\nlayout:\n- table: {data: d, tone: {high: bad}}")
        self.assertEqual(plan["layout"][0]["p"]["tone"], {"sev": {"high": "bad"}})

    def test_chart_without_y_counts(self):
        ctx, plan = compile_yaml("title: T\ndata: {d: [{s: a}]}\nlayout:\n- chart: {data: d, x: s}")
        self.assertEqual(plan["layout"][0]["p"]["agg"], "count")

    def test_unknown_column_is_an_error_with_the_list(self):
        ctx, _ = compile_yaml("title: T\ndata: {d: [{alpha: 1}]}\nlayout:\n- table: {data: d, cols: [zzz]}")
        self.assertTrue(any("Columns: alpha" in e for e in ctx.errors))

    def test_unknown_component_is_an_error(self):
        ctx, _ = compile_yaml("title: T\nlayout:\n- wibble: {a: 1}")
        self.assertTrue(any("no component" in e for e in ctx.errors))


class CodeAndDiff(unittest.TestCase):
    def test_parse_patch(self):
        files = softui.parse_patch("diff --git a/x.py b/x.py\n--- a/x.py\n+++ b/x.py\n@@ -1,2 +1,2 @@\n a\n-b\n+c\n")
        self.assertEqual(files[0]["new"], "x.py")
        self.assertEqual((files[0]["add"], files[0]["del"]), (1, 1))
        self.assertEqual(files[0]["hunks"][0]["lines"][1], ["d", 2, None, "b"])

    def test_before_after_diff(self):
        ctx, plan = compile_yaml("title: T\nlayout:\n- diff: {before: \"a\\nb\", after: \"a\\nc\"}")
        self.assertEqual(plan["layout"][0]["p"]["files"][0]["add"], 1)

    def test_code_line_range(self):
        d = Path(tempfile.mkdtemp())
        (d / "m.py").write_text("\n".join(f"l{i}" for i in range(1, 21)))
        ctx, plan = compile_yaml("title: T\nlayout:\n- code: {src: m.py, lines: 5-7}", d)
        p = plan["layout"][0]["p"]
        self.assertEqual((p["src"], p["start"], p["lang"]), ("l5\nl6\nl7", 5, "python"))

    def test_graph_to_mermaid(self):
        ctx, plan = compile_yaml("title: T\ndata: {e: [{a: web, b: api}]}\nlayout:\n- graph: {data: e, from: a, to: b}")
        src = plan["layout"][0]["p"]["src"]
        self.assertIn("flowchart LR", src)
        self.assertIn('"web"', src)


class ReviewFixes(unittest.TestCase):
    """The faults that the review of the soft-ui pull request found."""

    def test_a_removed_line_that_starts_with_two_dashes_is_a_deletion(self):
        files = softui.parse_patch("diff --git a/q.sql b/q.sql\n--- a/q.sql\n+++ b/q.sql\n"
                                   "@@ -1,3 +1,2 @@\n select 1;\n--- old comment\n select 2;\n")
        self.assertEqual(len(files), 1)
        self.assertEqual((files[0]["add"], files[0]["del"]), (0, 1))

    def test_sort_puts_empty_and_mixed_cells_in_order(self):
        ctx, plan = compile_yaml("title: T\ndata:\n  d: {rows: [{name: a, ms: 3}, {ms: 5}, {name: c, ms: 1}, {name: 2, ms: 0}],"
                                 " sort: name}\nlayout: [{table: d}]")
        self.assertEqual(ctx.errors, [])
        self.assertEqual([r["ms"] for r in plan["data"]["d"]["rows"]], [0, 3, 1, 5])

    def test_count_as_a_list_is_an_error_line(self):
        ctx, _ = compile_yaml("title: T\ndata:\n  d: {rows: [{name: a, ms: 3}], group: name, sum: ms, count: [ms]}\n"
                              "layout: [{table: d}]")
        self.assertTrue(any("count" in e for e in ctx.errors), ctx.errors)

    def test_pct_skips_text_cells(self):
        ctx, plan = compile_yaml("title: T\ndata:\n  d: {rows: [{name: a, ms: 3}, {name: b, ms: n/a}], pct: ms}\n"
                                 "layout: [{table: d}]")
        self.assertEqual(ctx.errors, [])
        self.assertEqual([r["ms_pct"] for r in plan["data"]["d"]["rows"]], [100.0, None])

    def test_a_bad_json_file_and_a_bad_index_are_error_lines(self):
        d = Path(tempfile.mkdtemp())
        (d / "bad.json").write_text("{bad")
        (d / "one.json").write_text('{"items": [{"a": 1}]}')
        ctx, _ = compile_yaml("title: T\ndata: {d: bad.json}\nlayout: [{table: d}]", d)
        self.assertTrue(any("bad.json" in e for e in ctx.errors), ctx.errors)
        ctx, _ = compile_yaml('title: T\ndata: {d: "one.json#items.5"}\nlayout: [{table: d}]', d)
        self.assertTrue(any("items.5" in e for e in ctx.errors), ctx.errors)

    def test_a_comparison_with_an_empty_cell_gives_none(self):
        ctx, plan = compile_yaml("title: T\ndata:\n  d: {rows: [{ms: 3}, {ms: null}, {ms: 700}], add: {slow: ms > 500}}\n"
                                 "layout: [{table: d}]")
        self.assertEqual(ctx.errors, [])
        self.assertEqual([r["slow"] for r in plan["data"]["d"]["rows"]], [False, None, True])

    def test_a_group_with_no_numbers_keeps_the_aggregate_names(self):
        ctx, plan = compile_yaml("title: T\ndata:\n  d: {rows: [{team: a, ms: 2}, {team: b, ms: null}],"
                                 " group: team, sum: ms, mean: ms}\nlayout: [{table: d}]")
        self.assertEqual(ctx.errors, [])
        self.assertEqual(set(plan["data"]["d"]["rows"][1]), {"team", "count", "ms_sum", "ms_mean"})

    def test_a_sankey_ignores_a_zero_edge_when_it_looks_for_a_cycle(self):
        ctx, _ = compile_yaml("title: T\ndata:\n  f: [{a: A, b: B, v: 10}, {a: B, b: A, v: 0}]\n"
                              "layout: [{sankey: {data: f, from: a, to: b, value: v}}]")
        self.assertFalse(any("cycle" in e for e in ctx.errors), ctx.errors)


class Cli(unittest.TestCase):
    def test_catalog_lists_every_component(self):
        rc, out = run("catalog")
        self.assertEqual(rc, 0)
        for name in softui.R.C:
            self.assertIn(f"  {name}:", out)
        self.assertLess(len(out), 5800)

    def test_explain_alias(self):
        rc, out = run("explain", "kanban")
        self.assertIn("board (you wrote 'kanban')", out)

    def test_render_writes_page_and_artifact_form(self):
        d = Path(tempfile.mkdtemp())
        (d / "s.yaml").write_text("title: Hello\nlayout:\n- text: hi\n- diagram: 'flowchart LR\\n A-->B'")
        rc, out = run("render", str(d / "s.yaml"), "--fast")
        self.assertEqual(rc, 0, out)
        page = (d / "s.html").read_text()
        self.assertIn("<!doctype html>", page)
        self.assertIn("mermaid", page)
        rc, out = run("render", str(d / "s.yaml"), "-o", str(d / "a.html"), "--artifact", "--fast")
        art = (d / "a.html").read_text()
        self.assertNotIn("<html", art)
        self.assertTrue(art.startswith("<title>Hello</title>"))

    def test_render_error_writes_nothing(self):
        d = Path(tempfile.mkdtemp())
        (d / "s.yaml").write_text("title: T\nlayout:\n- table: {data: nope}")
        rc, out = run("render", str(d / "s.yaml"), "--fast")
        self.assertEqual(rc, 1)
        self.assertIn("FAILED", out)
        self.assertFalse((d / "s.html").exists())

    def test_yaml_error_is_short(self):
        d = Path(tempfile.mkdtemp())
        (d / "s.yaml").write_text("title: T\nlayout:\n- text: a: b")
        rc, out = run("render", str(d / "s.yaml"), "--fast")
        self.assertEqual(rc, 1)
        self.assertIn("line 3", out)



ASK_SPEC = """title: Quiz
theme: android
data:
  q:
  - {n: 1, head: Audience, answer: engineers, basis: evidence, options: [{id: A, label: Engineers, text: Dense., recommended: true}, {id: B, label: Managers, text: Trends.}]}
  - {n: 2, head: Scope, answer: one page, basis: guess, options: [{id: A, label: One page, text: Quick.}, {id: B, label: Two pages, text: More room.}, {id: C, label: Site, text: Too much.}]}
  - {n: 3, head: Tone, answer: warm, basis: guess, why: A guess., options: [{id: A, label: Warm, text: Friendly.}, {id: B, label: Plain, text: Brief.}, {id: C, label: Dry, text: Funny.}]}
layout:
- pick: {data: q, head: head, answer: answer, options: options, why: why, basis: basis}
- send: {}
"""


class Ask(unittest.TestCase):
    """The `pick` and `send` parts, and the `android` theme."""

    def test_a_pick_and_send_page_compiles_and_keeps_the_option_lists(self):
        ctx, plan = compile_yaml(ASK_SPEC.replace("why: why, ", ""))
        self.assertEqual(ctx.errors, [])
        self.assertEqual([n["c"] for n in plan["layout"]], ["pick", "send"])
        self.assertEqual(plan["data"]["q"]["rows"][1]["options"][2]["id"], "C")

    def test_pick_names_the_columns_when_options_is_missing(self):
        ctx, _ = compile_yaml("title: T\ndata: {q: [{head: a, answer: b}]}\nlayout: [{pick: {data: q, head: head, answer: answer}}]")
        self.assertTrue(any("needs `options`" in e and "Columns: head, answer" in e for e in ctx.errors), ctx.errors)

    def test_the_android_theme_loads_no_web_font_and_sets_material_colours(self):
        d = Path(tempfile.mkdtemp())
        (d / "s.yaml").write_text(ASK_SPEC.replace("why: why, ", ""))
        rc, out = run("render", str(d / "s.yaml"), "--fast")
        self.assertEqual(rc, 0, out)
        page = (d / "s.html").read_text()
        self.assertNotIn("fonts.googleapis.com", page)
        self.assertIn("--md-primary", page)
        self.assertIn('data-su-theme="android"', page)
        (d / "s.yaml").write_text(ASK_SPEC.replace("theme: android", "theme: quarterly").replace("why: why, ", ""))
        rc, out = run("render", str(d / "s.yaml"), "--fast")
        self.assertIn("fonts.googleapis.com", (d / "s.html").read_text())

    def test_a_misspelt_theme_is_fixed(self):
        ctx, plan = compile_yaml(ASK_SPEC.replace("theme: android", "theme: androd").replace("why: why, ", ""))
        self.assertEqual(plan["theme"], "android")
        self.assertTrue(any("androd" in f for f in ctx.fixes), ctx.fixes)

    def test_taps_pick_copy_send_and_reload_on_a_phone(self):
        import json
        import shutil
        import subprocess
        if not shutil.which("node") or subprocess.run(["node", "-e", "require('playwright')"], capture_output=True).returncode:
            self.skipTest("node or playwright is missing")
        d = Path(tempfile.mkdtemp())
        (d / "s.yaml").write_text(ASK_SPEC)
        rc, out = run("render", str(d / "s.yaml"), "--fast")
        self.assertEqual(rc, 0, out)
        r = subprocess.run(["node", str(HERE / "test_ask_browser.js"), str(d / "s.html")], capture_output=True, text=True, timeout=120)
        res = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertEqual(res["errs"], [], res)
        self.assertEqual((res["cards"], res["closed"], res["opened"]), (3, 0, 1))
        self.assertEqual(res["start"], "All 3 as proposed")
        self.assertTrue(res["sendShown"])
        self.assertEqual(res["afterPick"], "1 changed of 3: 2B")
        self.assertEqual(res["checked"], ["false", "true", "false"])
        self.assertEqual(res["afterTwo"], "2 changed of 3: 2B 3C")
        self.assertEqual(res["afterBack"], "1 changed of 3: 3C")
        self.assertGreaterEqual(res["minTarget"], 48)
        self.assertEqual(res["clip"], "2B 3C go")
        self.assertEqual(res["sent"]["path"], "quiz/answers")
        self.assertEqual(res["sent"]["reply"], "2B 3C go")
        self.assertEqual(res["sent"]["summary"], {"total": 3, "changed": 2})
        self.assertEqual(res["afterReload"], "2 changed of 3: 2B 3C")
        self.assertFalse(res["hscroll"])


class Robustness(unittest.TestCase):
    """Odd specs that a fuzz of each component found. Each one is an error line, not a crash."""

    def compiles(self, text):
        ctx, plan = compile_yaml(text)
        return ctx

    def test_a_non_finite_number_prop_is_an_error_line(self):
        for v in (".nan", ".inf", "-.inf"):
            ctx = self.compiles(f"title: T\ndata: {{d: [{{a: 1}}]}}\nlayout: [{{table: d, h: {v}}}]")
            self.assertTrue(any("h must be" in e for e in ctx.errors), ctx.errors)

    def test_an_empty_sort_is_an_error_line(self):
        for v in ("[]", '""'):
            ctx = self.compiles(f"title: T\ndata: {{d: [{{a: 1}}]}}\nlayout: [{{table: {{data: d, sort: {v}}}}}]")
            self.assertTrue(any("sort" in e for e in ctx.errors), ctx.errors)

    def test_a_list_cell_in_a_graph_or_er_diagram_is_drawn_as_text(self):
        ctx = self.compiles("title: T\ndata: {d: [{a: [1, 2], b: x}]}\nlayout: [{graph: {data: d, from: a, to: b}}]")
        self.assertEqual(ctx.errors, [])
        ctx = self.compiles("title: T\ndata: {d: [{t: [1, 2], c: x}]}\nlayout: [{er: {data: d, table: t, column: c}}]")
        self.assertEqual(ctx.errors, [])

    def test_graph_nodes_with_no_columns_are_ignored(self):
        ctx = self.compiles("title: T\ndata: {d: [{a: x, b: y}]}\nlayout: [{graph: {data: d, from: a, to: b, nodes: [{}]}}]")
        self.assertFalse(any("Traceback" in e for e in ctx.errors), ctx.errors)
    def test_odd_data_steps_are_error_lines(self):
        base = "title: T\ndata:\n  b: [{a: 1, c: x}, {a: .nan, c: y}, {a: 3, c: x}]\n"
        ctx = self.compiles(base + "  d: {from: b, union: {}}\nlayout: [{table: d}]")
        self.assertTrue(any("union" in e for e in ctx.errors), ctx.errors)
        ctx = self.compiles(base + "  d: {from: b, describe: a}\nlayout: [{table: d}]")
        self.assertEqual(ctx.errors, [])
        for v in ("1", "[1, 2]", "{x: 1}"):
            ctx = self.compiles(base + f"  d: {{from: b, rename: {{a: {v}}}}}\nlayout: [{{table: d, sort: c}}]")
            self.assertFalse(any("Traceback" in e for e in ctx.errors), ctx.errors)

    def test_a_number_as_a_column_name_is_read_as_text(self):
        ctx = self.compiles("title: T\ndata: {d: [{1: x, b: 2}]}\nlayout: [{table: {data: d, sort: B}}]")
        self.assertFalse(any("Traceback" in e for e in ctx.errors), ctx.errors)

    def test_a_truth_table_reads_list_keys_as_text(self):
        ctx = self.compiles("title: T\ndata: {d: [{key: [1], value: 2}, {key: {a: 1}, value: 3}]}\nlayout: [{truth: {data: d}}]")
        self.assertFalse(any("Traceback" in e for e in ctx.errors), ctx.errors)

    def test_the_cycle_check_takes_list_cells_and_long_chains(self):
        self.assertIsNone(softui.find_cycle([([1], "b"), ("b", {"a": 1})]))
        chain = [(i, i + 1) for i in range(5000)]
        self.assertIsNone(softui.find_cycle(chain))
        self.assertEqual(softui.find_cycle(chain + [(5000, 4998)]), [4998, 4999, 5000, 4998])

    def test_no_component_crashes_on_odd_props_or_odd_cells(self):
        import yaml
        import registry
        odd_props = [None, float("nan"), [], {"a": [1]}, ""]
        odd_cells = [None, [1, 2], {"a": 1}, float("inf"), "é<b>"]
        crashes = []
        for name, c in registry.C.items():
            try:
                item = (yaml.safe_load(c["example"]) or [None])[0]
            except yaml.YAMLError:
                continue
            if not isinstance(item, dict) or not isinstance(item.get(name), dict):
                continue
            props = dict(item[name])
            cols = [v for v in props.values() if isinstance(v, str) and v.isidentifier()] or ["a"]
            if c["props"].get("data"):
                props["data"] = "d"
            cases = [(k, v, [{x: i for x in cols} for i in range(3)]) for k in c["props"] for v in odd_props]
            cases += [("cells", v, [{x: v for x in cols}] * 3) for v in odd_cells]
            for key, v, rows in cases:
                p = dict(props, **({key: v} if key != "cells" else {}))
                try:
                    softui.compile_spec({"title": "t", "data": {"d": rows}, "layout": [{name: p}]}, HERE)
                except softui.SpecError:
                    pass
                except Exception as e:  # noqa: BLE001 - any other exception is the fault this test looks for
                    crashes.append(f"{name}.{key}={v!r}: {type(e).__name__}: {e}")
        self.assertEqual(crashes, [])


if __name__ == "__main__":
    unittest.main()
