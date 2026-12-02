"""Enable running MotionForge via ``python -m motionforge``."""

from motionforge.cli.main import main

if __name__ == "__main__":
    raise SystemExit(main())
