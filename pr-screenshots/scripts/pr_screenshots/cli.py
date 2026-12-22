"""Command-line entry for the pr-screenshots skill."""

import argparse
import subprocess
import sys
from pathlib import Path

from pr_screenshots.attach import Attach
from pr_screenshots.capture import Capture
from pr_screenshots.crop import Crop
from pr_screenshots.crop_spec import CropSpec
from pr_screenshots.demo_stack import DemoStack
from pr_screenshots.profile import Profile
from pr_screenshots.proof import ProofRun

CLI = Path(__file__).resolve().parent.parent / "pr_screenshots_main.py"


class Cli:
    def run(self, argv: list) -> None:
        parser = self._parser()
        args = parser.parse_args(argv)
        if args.command == "attach":
            attach = Attach()
            attach.run(args.pr, attach.specs_from(args.manifest, args.images))
            return
        if args.command == "crop":
            self._crop(args)
            return
        root = self._root(Path(args.root))
        profile = Profile.load(root, args.profile)
        if args.command == "list-shots":
            print("\n".join(profile.catalog_lines({})))
            return
        if args.command == "capture":
            args.steps = self._steps(argv, {"--click": "click", "--fill": "fill"})
            Capture(profile, args).run()
            return
        if args.command == "demo":
            self._demo(profile, args)
            return
        args.steps = self._steps(argv, {"--click": "click", "--fill": "fill"})
        args.before_steps = self._steps(
            argv, {"--before-click": "click", "--before-fill": "fill"}
        )
        ProofRun(profile, args, CLI).run()

    def _root(self, start: Path) -> Path:
        start = start.resolve()
        if (start / "pr-screenshots.yaml").is_file() or (
            start / "scripts" / "pr-screenshots.yaml"
        ).is_file():
            return start
        try:
            top = subprocess.check_output(
                ["git", "-C", str(start), "rev-parse", "--show-toplevel"],
                text=True,
            ).strip()
            return Path(top)
        except (subprocess.CalledProcessError, FileNotFoundError):
            return start

    def _demo(self, profile: Profile, args) -> None:
        name = args.name or profile.root.name
        stack = DemoStack(profile, profile.root, name)
        if args.action == "up":
            stack.up({"api": args.api_port, "web": args.web_port}, args.flag)
            return
        if args.action == "down":
            stack.down()
            return
        stack.env()

    def _parser(self) -> argparse.ArgumentParser:
        parser = argparse.ArgumentParser(prog="pr-screenshots")
        parser.add_argument("--root", default=".")
        parser.add_argument("--profile", default="")
        sub = parser.add_subparsers(dest="command", required=True)
        sub.add_parser("list-shots")
        self._capture_parser(sub)
        self._demo_parser(sub)
        self._proof_parser(sub)
        self._attach_parser(sub)
        self._crop_parser(sub)
        return parser

    def _capture_parser(self, sub) -> None:
        capture = sub.add_parser("capture")
        capture.add_argument("out")
        capture.add_argument("--shots", default="")
        capture.add_argument("--themes", nargs="+", default=[])
        capture.add_argument("--locale", default="en")
        capture.add_argument("--layout", default="desktop")
        capture.add_argument("--viewport", default="")
        capture.add_argument("--label", default="")
        capture.add_argument("--extra", action="append", default=[])
        capture.add_argument("--click", action="append", default=[])
        capture.add_argument("--fill", action="append", default=[])
        capture.add_argument("--web-url", default="")
        capture.add_argument("--api-url", default="")
        capture.add_argument("--state", default="")
        capture.add_argument("--crop", default="")

    def _demo_parser(self, sub) -> None:
        demo = sub.add_parser("demo")
        demo.add_argument("action", choices=("up", "down", "env"))
        demo.add_argument("--name", default="")
        demo.add_argument("--api-port", type=int, default=0)
        demo.add_argument("--web-port", type=int, default=0)
        demo.add_argument("--flag", action="append", default=[])

    def _proof_parser(self, sub) -> None:
        proof = sub.add_parser("proof")
        proof.add_argument("out")
        proof.add_argument("--shots", required=True)
        proof.add_argument("--before-shots", default="")
        proof.add_argument("--before", default="")
        proof.add_argument("--themes", default="light,dark")
        proof.add_argument("--locale", default="en")
        proof.add_argument("--layouts", default="")
        proof.add_argument("--extra", action="append", default=[])
        proof.add_argument("--click", action="append", default=[])
        proof.add_argument("--fill", action="append", default=[])
        proof.add_argument("--before-click", action="append", default=[])
        proof.add_argument("--before-fill", action="append", default=[])
        proof.add_argument("--keep", action="store_true")
        proof.add_argument("--attach", default="")
        proof.add_argument("--crop", default="")

    def _attach_parser(self, sub) -> None:
        attach = sub.add_parser("attach")
        attach.add_argument("pr")
        attach.add_argument("images", nargs="*")
        attach.add_argument("--manifest", default="")

    def _crop_parser(self, sub) -> None:
        crop = sub.add_parser("crop")
        crop.add_argument("images", nargs="*")
        crop.add_argument("--region", default="")
        crop.add_argument("--box", default="")
        crop.add_argument("--pad", type=int, default=0)
        crop.add_argument("--out", default="")
        crop.add_argument("--list-regions", action="store_true")

    def _crop(self, args) -> None:
        if args.list_regions:
            print("\n".join(CropSpec.region_names()))
            return
        if bool(args.region) == bool(args.box):
            raise SystemExit("crop needs exactly one of --region or --box")
        if not args.images:
            raise SystemExit("crop needs at least one PNG")
        Crop().run(args.images, args.region or args.box, args.pad, args.out)

    def _steps(self, argv: list, flags: dict) -> list:
        steps = []
        index = 0
        while index < len(argv):
            kind = flags.get(argv[index])
            if kind and index + 1 < len(argv):
                steps.append((kind, argv[index + 1]))
                index += 2
                continue
            index += 1
        return steps


def main() -> None:
    script_dir = str(Path(__file__).resolve().parent.parent)
    if script_dir not in sys.path:
        sys.path.insert(0, script_dir)
    Cli().run(sys.argv[1:])
