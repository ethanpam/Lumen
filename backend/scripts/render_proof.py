"""Render a few animations through a running backend and save the videos.

CI attaches them to every pull request, so a reviewer watches the result
instead of trusting the diff.

    python backend/scripts/render_proof.py http://localhost:5001 proof/
"""
import sys
import time
import urllib.request
from pathlib import Path

from warmup import http_get_json, http_post_json

SCENES = {
    "bubble-sort": ("bubble_sort", {"array": [5, 3, 8, 1, 9, 2]}),
    "tangent-line": ("tangent_line", {"expression": "x**2"}),  # needs LaTeX
}


def main(base: str, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, (scene, params) in SCENES.items():
        job_id = http_post_json(f"{base}/render", {"scene": scene, "params": params})["job_id"]
        deadline = time.time() + 240
        while (job := http_get_json(f"{base}/status/{job_id}"))["status"] == "pending":
            if time.time() > deadline:
                sys.exit(f"{name}: timed out")
            time.sleep(1)
        if job["status"] != "done":
            sys.exit(f"{name}: {job['error']}")
        urllib.request.urlretrieve(base + job["url"], out_dir / f"{name}.mp4")
        print(f"{name}: ok")


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]))
