#!/usr/bin/env python
"""通过官方 Unity CLI 发现并固定当前项目的编辑器。"""
import argparse
import json
import subprocess
import sys
from pathlib import Path


def repo_root():
    for parent in Path(__file__).resolve().parents:
        if (parent / "ProjectSettings/ProjectVersion.txt").is_file():
            return parent
    raise FileNotFoundError("找不到 Unity 项目根目录")


class CliError(RuntimeError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def unity(*args, timeout=40):
    """读取 CLI 的 JSON 文档或逐行 JSON 记录，保留命令失败的退出码。"""
    try:
        proc = subprocess.run(
            ["unity", "--format", "json", "--no-banner", "--non-interactive", *map(str, args)],
            capture_output=True, encoding="utf-8", errors="replace", timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        raise CliError(14, "Unity CLI 等待超时，已发出的操作可能仍在执行。") from exc
    if proc.returncode:
        raise CliError(proc.returncode, (proc.stderr.strip() + "\n" + proc.stdout.strip()).strip())
    output = proc.stdout.strip()
    if not output:
        return None
    try:
        return json.loads(output)
    except json.JSONDecodeError:
        return [json.loads(line) for line in output.splitlines() if line.strip()]


class Editor:
    """用项目绝对路径和 PID 固定目标，并让脚本直接调用已注册的命令。"""
    def __init__(self, instance):
        self.instance = instance
        self.project = Path(instance["projectPath"]).resolve()
        self.pid = int(instance["pid"])

    def command(self, name, *args, timeout=40):
        return unity("command", name, *args, "--project-path", self.project, "--pid", self.pid,
                     timeout=timeout)


def connect_to_local_project(target=None):
    root = repo_root()
    response = unity("pipeline", "editors")
    instances = response["data"]["instances"]
    matches = []
    for item in instances:
        path = Path(item["projectPath"]).resolve()
        if path != root or not item.get("isRunning"):
            continue
        pid = str(item["pid"])
        if target and target not in (item["projectName"], root.name, pid, "editor:" + pid) and Path(target).resolve() != root:
            continue
        if item.get("pipelineServer", {}).get("isReachable"):
            matches.append(item)
    if len(matches) != 1:
        raise RuntimeError(f"项目 {root} 匹配到 {len(matches)} 个可连接编辑器，请用 --target 指定 PID。")
    return Editor(matches[0])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", help="当前项目的名称、绝对路径或编辑器 PID")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--json", action="store_true")
    output.add_argument("--export-env", action="store_true")
    args = parser.parse_args()
    try:
        editor = connect_to_local_project(args.target)
        if args.export_env:
            escaped = str(editor.project).replace("'", "''")
            print(f"$env:UNITY_PROJECT_PATH = '{escaped}'")
        elif args.json:
            print(json.dumps({"success": True, "projectPath": str(editor.project), "pid": editor.pid,
                              "instance": editor.instance}, ensure_ascii=False, indent=2))
        else:
            print(f"{editor.project} · PID {editor.pid}")
        return 0
    except (OSError, ValueError, RuntimeError) as exc:
        print(json.dumps({"success": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return getattr(exc, "code", 1)


if __name__ == "__main__":
    sys.exit(main())
