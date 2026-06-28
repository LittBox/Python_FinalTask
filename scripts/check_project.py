from pathlib import Path
import py_compile
import sys


ROOT = Path(__file__).resolve().parents[1]

CHECK_DIRS = [
    ROOT / "desktop_gui",
]

EXTRA_FILES = [
    ROOT / "run_gui.py",
]


def main():
    files = []

    for directory in CHECK_DIRS:
        if directory.exists():
            files.extend(directory.rglob("*.py"))

    for file in EXTRA_FILES:
        if file.exists():
            files.append(file)

    failed = []

    print("EduLoop Desktop GUI 项目自检")
    print("=" * 60)

    for file in sorted(files):
        rel = file.relative_to(ROOT)
        try:
            py_compile.compile(str(file), doraise=True)
            print(f"[OK]   {rel}")
        except Exception as exc:
            failed.append((rel, exc))
            print(f"[FAIL] {rel}")
            print(f"       {exc}")

    print("=" * 60)

    if failed:
        print(f"自检失败：{len(failed)} 个文件有问题")
        sys.exit(1)

    print(f"自检通过：共检查 {len(files)} 个 Python 文件")


if __name__ == "__main__":
    main()
