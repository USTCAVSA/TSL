"""Extract the paper's examples from examples/exampleN.md into real files.

Each markdown file contains two Prolog code blocks headed `% car.lp` and
`% map.lp`. They are written to examples/exN/scenario.lp and
examples/exN/map.lp.

Usage: python rq1/extract_examples.py
"""

import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
NAMES = {"car.lp": "scenario.lp", "map.lp": "map.lp"}


def main():
    for md in sorted((ROOT / "examples").glob("example*.md")):
        n = re.search(r"example(\d+)\.md", md.name).group(1)
        out = ROOT / "examples" / f"ex{n}"
        out.mkdir(exist_ok=True)
        blocks = re.findall(r"```prolog\n(.*?)```", md.read_text(), re.S)
        for block in blocks:
            header = block.splitlines()[0].lstrip("% ").strip()
            target = NAMES.get(header)
            if target is None:
                continue
            (out / target).write_text(block)
            print(f"wrote {out.relative_to(ROOT)}/{target}")


if __name__ == "__main__":
    main()
