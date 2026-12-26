"""Attacks on the render pipeline. POST /render takes input from anyone."""
import os
import shutil
import subprocess
import time

import pytest
import sympy as sp

from app import _clean_note_html
from renderer.worker import _render_env
from scenes.safe_math import parse_math

x, y = sp.symbols("x y")


@pytest.mark.parametrize("text, expected", [
    ("x**2 - 2*x - 3", x**2 - 2 * x - 3),
    ("x^2 + 1", x**2 + 1),
    ("exp(-(x**2 + y**2))", sp.exp(-(x**2 + y**2))),
    ("sqrt(1 - x**2)/2", sp.sqrt(1 - x**2) / 2),
    ("sin(x)*cos(pi*y) + E", sp.sin(x) * sp.cos(sp.pi * y) + sp.E),
    ("abs(x) + log(x, 2)", sp.Abs(x) + sp.log(x, 2)),
    ("-0.5*x", -0.5 * x),
    (4, sp.Integer(4)),
])
def test_parse_math_accepts_real_expressions(text, expected):
    assert parse_math(text) == expected


@pytest.mark.parametrize("attack", [
    "__import__('os').system('id')",
    "().__class__.__bases__[0].__subclasses__()",
    "open('/etc/passwd').read()",
    "x.__class__",
    "[i for i in (1,2)]",
    "lambda: 1",
    "eval('1')",
    "'text'",
    "__builtins__",
    "9**9**9",
    "factorial(10**9)",
    "x+" * 500 + "x",
    "(" * 250,
    "",
])
def test_parse_math_rejects_everything_else(attack):
    with pytest.raises(ValueError):
        parse_math(attack)


def test_render_process_gets_no_secrets(monkeypatch):
    for name in ("OPENROUTER_API_KEY", "GEMINI_API_KEY", "SUPABASE_JWT_SECRET", "AWS_SECRET_ACCESS_KEY"):
        monkeypatch.setenv(name, "secret")
    assert "secret" not in _render_env().values()


@pytest.mark.skipif(not shutil.which("latex"), reason="latex is not installed")
def test_latex_cannot_read_server_files(tmp_path):
    secret = tmp_path / "secret.tex"
    secret.write_text("CANARY")
    job_dir = tmp_path / "job"
    job_dir.mkdir()

    def compiles(body: str) -> bool:
        (job_dir / "t.tex").write_text(rf"\documentclass{{article}}\begin{{document}}{body}\end{{document}}")
        run = subprocess.run(
            ["latex", "-interaction=batchmode", "-halt-on-error", f"-output-directory={job_dir}", str(job_dir / "t.tex")],
            env={**_render_env(), "TEXMFOUTPUT": str(job_dir)}, capture_output=True, check=False,
        )
        return run.returncode == 0

    assert compiles("$x^2$")
    assert not compiles(rf"\input{{{secret}}}")
    assert not compiles(r"\input{/proc/self/environ}")


def test_other_websites_cannot_call_the_api(client):
    allowed = client.get("/health", headers={"Origin": "http://localhost:5173"})
    assert allowed.headers["Access-Control-Allow-Origin"] == "http://localhost:5173"
    evil = client.get("/health", headers={"Origin": "https://evil.example"})
    assert "Access-Control-Allow-Origin" not in evil.headers


def test_generated_note_html_is_reduced_to_formatting():
    dirty = '<h2 onclick="x()">Hi</h2><script>x()</script><img src=x onerror=x()><p><a href="javascript:x()">ok</a></p>'
    assert _clean_note_html(dirty) == "<h2>Hi</h2><p>ok</p>"


@pytest.mark.integration
def test_render_endpoint_does_not_execute_input(client, tmp_path):
    marker = tmp_path / "pwned"
    payload = f"__import__('pathlib').Path('{marker}').write_text('x')"
    job_id = client.post("/render", json={"scene": "tangent_line", "params": {"expression": payload}}).get_json()["job_id"]
    deadline = time.time() + 120
    while client.get(f"/status/{job_id}").get_json()["status"] == "pending" and time.time() < deadline:
        time.sleep(0.5)
    assert client.get(f"/status/{job_id}").get_json()["status"] == "error"
    assert not os.path.exists(marker)
