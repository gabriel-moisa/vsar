import sys

from . import compat


def run():
    if sys.argv[1:] in (["--help"], ["-h"]):
        print("VSAR — Video Screen and Audio Recorder for Linux")
        print("vsar [--check | --version | --check-update | --update]\n  --check    Check available resources without recording.")
        print("  --check-update    Look for a newer stable VSAR release on GitHub.")
        print("  --update          Confirm, verify and install a matching package.")
        return 0
    if sys.argv[1:] in (["--check-update"], ["--update"]):
        from .updates import cli
        return cli(sys.argv[1] == "--update")
    if sys.argv[1:] == ["--version"]:
        from . import __version__
        print(f"VSAR {__version__}")
        return 0
    if sys.argv[1:] == ["--check"]:
        rows = compat.report()
        print(compat.format_report(rows))
        return int(any(status == "stop" for status, *_ in rows))

    missing = compat.dependencies()
    if missing:
        print("VSAR requires " + ", ".join(missing), file=sys.stderr)
        return 1
    from .window import main
    return main()


if __name__ == "__main__":
    raise SystemExit(run())
