#!/usr/bin/env python
"""在已打开的目标编辑器中使用 Unity Test Runner，输出本轮测试结果。"""
import argparse
from datetime import datetime, timezone
import json
import math
import sys
import time

from unity_connect import CliError, connect_to_local_project


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", type=str.lower, choices=["editor", "editmode", "playmode"], default="editmode")
    parser.add_argument("--target")
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--filter", dest="test_filter")
    scope.add_argument("--all", action="store_true")
    parser.add_argument("--timeout", type=float, default=300)
    parser.add_argument("--interval", type=float, default=2)
    parser.add_argument("--discover", action="store_true", help="只列出匹配的用例")
    args = parser.parse_args()
    if not (math.isfinite(args.timeout) and math.isfinite(args.interval)) or args.timeout <= 0 or args.interval <= 0:
        parser.error("timeout 和 interval 必须为正数")
    if not args.all and not (args.test_filter or "").strip():
        parser.error("请指定有效过滤条件，或使用 --all")
    mode = "playmode" if args.mode == "playmode" else "editor"
    pattern = args.test_filter or ""
    try:
        editor = connect_to_local_project(args.target)
        tests = editor.command("test.list", "--mode", mode, timeout=args.timeout)
        records = tests if isinstance(tests, list) else ([tests] if tests else [])
        names = [t["FullName"] for t in records if pattern.casefold() in t["FullName"].casefold()]
        if not names:
            raise ValueError("没有匹配的测试：" + pattern)
        if args.discover:
            print(json.dumps(names, ensure_ascii=False, indent=2))
            return 0
        deadline = time.monotonic() + args.timeout
        editor.command("test.run", "--mode", mode, "--filter", pattern, "--async-tests", "true",
                       "--timeout", math.ceil(args.timeout), timeout=args.timeout + 10)
        while time.monotonic() < deadline:
            try:
                result = editor.command("test.status")
            except CliError as exc:
                if exc.code not in (7, 12, 14, 17):
                    raise
            else:
                if result.get("status") in ("completed", "error", "cancelled", "failed", "timeout", "timed_out"):
                    folder = editor.project / "Output" / "Tests" / "UnityTestRunner"
                    folder.mkdir(parents=True, exist_ok=True)
                    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
                    report = folder / f"{stamp}-{mode}.json"
                    contents = json.dumps(result, ensure_ascii=False, indent=2)
                    report.write_text(contents, encoding="utf-8")
                    print(contents)
                    print(f"报告：{report}")
                    summary = result.get("summary", {})
                    return 0 if result["status"] == "completed" and summary.get("total", 0) > 0 and summary.get("failed") == 0 else 1
            time.sleep(min(args.interval, max(0, deadline - time.monotonic())))
        raise CliError(14, "等待测试结果超时。用同一项目的 test.status 查询，test.cancel 可取消正在运行的任务。")
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        print(str(exc), file=sys.stderr)
        return getattr(exc, "code", 1)


if __name__ == "__main__":
    sys.exit(main())
