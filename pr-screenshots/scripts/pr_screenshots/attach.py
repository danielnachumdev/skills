"""Attach selected PNGs into a PR description Proof section."""

import re
import shutil
import subprocess
import tempfile
from pathlib import Path


class Attach:
    def run(self, pr: str, specs: list) -> None:
        if not specs:
            raise SystemExit("pass explicit screenshot files; do not attach every PNG")
        if shutil.which("gh") is None:
            raise SystemExit("gh CLI required")
        staging = Path(tempfile.mkdtemp(prefix="pr-screenshots-"))
        try:
            images = self._stage(staging, specs)
            self._edit(pr, staging, images)
            self._drop_relative(pr, staging)
        finally:
            shutil.rmtree(staging, ignore_errors=True)

    def specs_from(self, manifest: str, specs: list) -> list:
        if not manifest:
            return specs
        path = Path(manifest)
        if not path.is_file():
            raise SystemExit(f"missing manifest: {manifest}")
        return [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

    def _stage(self, staging: Path, specs: list) -> list:
        images = []
        seen = set()
        for spec in specs:
            path_text, _, alt = spec.partition("#")
            path = Path(path_text)
            if not path.is_file():
                raise SystemExit(f"missing file: {path}")
            if path.name in seen:
                raise SystemExit(f"duplicate screenshot basename: {path.name}")
            seen.add(path.name)
            shutil.copy2(path, staging / path.name)
            caption = alt or path.stem
            images.append((caption, path.name))
        return images

    def _edit(self, pr: str, staging: Path, images: list) -> None:
        existing = subprocess.check_output(
            ["gh", "pr", "view", pr, "--json", "body", "--jq", ".body // \"\""],
            text=True,
        )
        body = self._body(existing, images)
        body_file = staging / "pr-body.md"
        body_file.write_text(body, encoding="utf-8")
        command = ["gh", "pr", "edit", pr, "--body-file", str(body_file)]
        for alt, base in images:
            command.extend(["--attach", f"{staging / base}#{alt}"])
        print(f"updating PR #{pr} Proof with {len(images)} screenshot(s)")
        subprocess.check_call(command)

    def body(self, existing: str, images: list) -> str:
        return self._body(existing, images)

    def _body(self, existing: str, images: list) -> str:
        proof = "\n".join(f"![{alt}](./{base})" for alt, base in images) + "\n"
        if not existing.strip():
            return "## Problem\n(see commits)\n\n## Proof\n" + proof + "\n## Fix\n(see commits)\n\n## Verified\n(see commits)\n"
        if "## Proof" in existing:
            return self._replace_proof(existing, proof)
        if "\n## Fix" in existing:
            return existing.replace("\n## Fix", "\n## Proof\n" + proof + "\n## Fix", 1)
        return existing.rstrip() + "\n\n## Proof\n" + proof

    def _replace_proof(self, existing: str, proof: str) -> str:
        lines = existing.splitlines(keepends=True)
        start, end = self._proof_span(lines)
        lead = [line for line in lines[start + 1 : end] if not self._image_line(line.strip())]
        while lead and lead[-1].strip() == "":
            lead.pop()
        section = ["## Proof\n"]
        if lead:
            section.extend(lead)
            if not section[-1].endswith("\n"):
                section[-1] += "\n"
            section.append("\n")
        section.append(proof)
        return "".join(lines[:start] + section + lines[end:])

    def _proof_span(self, lines: list) -> tuple:
        start = None
        end = len(lines)
        for index, line in enumerate(lines):
            if line.startswith("## Proof"):
                start = index
                continue
            if start is not None and index > start and line.startswith("## "):
                end = index
                break
        if start is None:
            raise SystemExit("Proof heading disappeared")
        return start, end

    def _image_line(self, stripped: str) -> bool:
        if stripped.startswith("!["):
            return True
        return "user-attachments" in stripped and (
            stripped.startswith("http") or stripped.startswith("![")
        )

    def _drop_relative(self, pr: str, staging: Path) -> None:
        after = subprocess.check_output(
            ["gh", "pr", "view", pr, "--json", "body", "--jq", ".body // \"\""],
            text=True,
        )
        kept = [
            line
            for line in after.splitlines()
            if not re.match(r"!\[[^\]]*\]\(\./[^)]+\)$", line.strip())
        ]
        cleaned = "\n".join(kept).rstrip() + "\n"
        if cleaned != after:
            cleaned_file = staging / "cleaned.md"
            cleaned_file.write_text(cleaned, encoding="utf-8")
            subprocess.check_call(["gh", "pr", "edit", pr, "--body-file", str(cleaned_file)])
        print("screenshots are in the PR body Proof section")
