"""``physics-studio [structure file or scene.yaml]``: open the studio."""

import sys


def main() -> None:
    args = sys.argv[1:]
    sys.argv = sys.argv[:1]  # manimgl reads the command line when it is imported
    from physics_manim.studio.app import run

    run(args[0] if args else None)


if __name__ == "__main__":
    main()
