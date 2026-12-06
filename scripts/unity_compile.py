#!/usr/bin/env python
"""通过 Unity CLI 编译当前项目并读取 Editor Console 的诊断。"""
import argparse
import json
import sys
import time

from unity_connect import CliError, connect_to_local_project


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target")
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--interval", type=float, default=2, help="重载后重连 Console 的轮询间隔")
    parser.add_argument("--limit", type=int, default=200, help="最多读取的 Console 错误数")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if args.timeout < 1 or args.interval <= 0 or args.limit < 1:
        parser.error("timeout、interval 和 limit 必须为正数")
    result = {"success": False}
    code = 1
    try:
        editor = connect_to_local_project(args.target)
        before = editor.command("console.status")
        deadline = time.monotonic() + args.timeout
        try:
            result["request"] = editor.command("script.recompile", timeout=args.timeout)
            code = 0
        except CliError as exc:
            # 官方命令在仍有编译错误时也会返回非零；保留该退出码，继续读取错误和控制台。
            result["error"] = str(exc)
            code = exc.code
        while True:
            try:
                current = editor.command("script.recompile_status")
                status = editor.command("console.status")
                if current["status"] in ("completed", "up_to_date") and not status["groundTruth"]["compiling"]:
                    # 域重载后，通过场景查询确认编辑器主线程已恢复响应。
                    editor.command("scene.list_open")
                    break
            except CliError as exc:
                if exc.code not in (7, 12, 14, 17):
                    raise
            if time.monotonic() >= deadline:
                raise CliError(14, "等待编辑器编译及重载结束超时")
            time.sleep(min(args.interval, max(0, deadline - time.monotonic())))
        result["consoleStatus"] = status["groundTruth"]
        result["recompile"] = current
        cursor = []
        if before.get("session") and before["session"] == status.get("session"):
            cursor = ["--since", before["cursor"], "--since-session", before["session"]]
        result["consoleErrors"] = editor.command("console.get", "--level", "error", "--tail", args.limit, *cursor)["entries"]
        result["success"] = code == 0 and not (current["failed"] or current["compilationFailed"] or
                                               status["groundTruth"]["compilationFailed"])
        if not result["success"]:
            code = code or 1
            if cursor and not result["consoleErrors"]:
                result["consoleErrors"] = editor.command("console.get", "--level", "error", "--tail", args.limit)["entries"]
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        result["error"] = str(exc)
        code = getattr(exc, "code", 1)
    if args.json or not result["success"]:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print("Unity 编译通过。")
    return code


if __name__ == "__main__":
    sys.exit(main())
