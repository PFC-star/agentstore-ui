"""INSERT 模式前缀符号处理（§3.3 / §10.4）。

  /  DevKit slash 命令（由 command router 处理，不在此模块）
  @  引用文件路径（插入文件引用，供 Agent 运行时读）
  !  一次性 bash
  #  写入 session memo
  普通文本：Run 进行中 → 追加 prompt；否则提示用 /run
"""

import os
import subprocess
from pathlib import Path
from typing import List, Tuple, Optional

from ..models import Completion


def detect_prefix(text: str) -> str:
    """识别输入的前缀类型。返回 'slash'/'at'/'bang'/'hash'/'text'/'empty'。"""
    if not text:
        return "empty"
    c = text[0]
    return {
        "/": "slash",
        "@": "at",
        "!": "bang",
        "#": "hash",
    }.get(c, "text")


# ============================================================================
# @ 文件引用
# ============================================================================

def resolve_at_query(query: str, project_root: str) -> str:
    """解析 @ 后的路径前缀，返回用于补全的基准目录。

    路径解析规则（§5.1）：
      相对路径：从 cwd 开始
      绝对路径：从项目根开始
      ~ 开头：从用户 home 开始
    """
    if query.startswith("~"):
        return str(Path(query).expanduser())
    if query.startswith("/"):
        # 设计语义：绝对路径从项目根开始
        return os.path.join(project_root or os.getcwd(), query.lstrip("/"))
    return os.path.join(project_root or os.getcwd(), query)


def complete_at_file(query: str, project_root: str,
                     recent_files: Optional[List[Tuple[str, str]]] = None) -> List[Completion]:
    """@ 文件补全（§5.1）。

    query 是 @ 后面的部分（不含 @）。
    返回候选文件列表，带大小和来源标注。
    """
    results: List[Completion] = []
    base = project_root or os.getcwd()

    # 解析已输入的目录部分
    if "/" in query:
        subdir = os.path.dirname(query)
        partial = os.path.basename(query)
    else:
        subdir = ""
        partial = query

    search_dir = os.path.join(base, subdir) if subdir else base

    try:
        entries = sorted(os.listdir(search_dir))
    except (FileNotFoundError, NotADirectoryError, PermissionError):
        entries = []

    for name in entries:
        if name.startswith(".") and not partial.startswith("."):
            continue
        if partial and not name.lower().startswith(partial.lower()):
            continue
        full = os.path.join(search_dir, name)
        rel = os.path.relpath(full, base)
        if os.path.isdir(full):
            results.append(Completion(
                text=f"@{rel}/", description="", extra="(dir)",
                kind="file", score=90))
        else:
            size = _human_size(os.path.getsize(full))
            results.append(Completion(
                text=f"@{rel}", description="", extra=f"{size}  (cwd)",
                kind="file", score=80))

    # 最近编辑（§5.1：按时间倒序，最多 5 个）
    if recent_files and not query:
        for path, when in recent_files[:5]:
            results.append(Completion(
                text=f"@{path}", description="", extra=f"({when})",
                kind="file", score=70))

    return results[:10]


def _human_size(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def complete_fs_path(text: str, only_dirs: bool = True) -> List[str]:
    """cd 式文件系统路径补全：返回匹配 text 前缀的候选完整路径串。

    交互面板的路径输入用（不同于 @file 的项目内补全）。规则贴近 shell 的 cd：
      - 空串 → 补全当前工作目录下的条目
      - ~ / ~/... → 展开到 home
      - 绝对/相对路径都支持
      - 目录候选带结尾 '/'，方便继续深入
    返回的字符串保留用户输入的书写形态（~ 前缀、相对/绝对），只替换尾段。
    """
    raw = text or ""
    # 拆出"已确定的目录部分"与"正在输入的尾段"
    if raw.endswith("/"):
        head, frag = raw, ""
    else:
        head, _, frag = raw.rpartition("/")
        if raw and "/" not in raw:
            head, frag = "", raw
        elif head == "" and raw.startswith("/"):
            head = "/"
    # 展开 head 为真实目录
    if head.startswith("~"):
        base_dir = Path(head).expanduser()
    elif head.startswith("/"):
        base_dir = Path(head)
    elif head == "":
        base_dir = Path.cwd()
    else:
        base_dir = Path.cwd() / head
    try:
        entries = sorted(base_dir.iterdir(), key=lambda p: p.name.lower())
    except (OSError, ValueError):
        return []
    out = []
    for p in entries:
        if not p.name.startswith(frag):
            continue
        is_dir = p.is_dir()
        if only_dirs and not is_dir:
            continue
        # 重建为用户书写形态：head 原样 + 名称（目录补 /）
        prefix = head if head in ("", "/") or head.endswith("/") else head + "/"
        cand = f"{prefix}{p.name}" + ("/" if is_dir else "")
        out.append(cand)
    return out


def longest_common_prefix(items: List[str]) -> str:
    """候选串的最长公共前缀（Tab 一次补到公共段，shell 行为）。"""
    if not items:
        return ""
    s1, s2 = min(items), max(items)
    n = 0
    while n < len(s1) and n < len(s2) and s1[n] == s2[n]:
        n += 1
    return s1[:n]


def extract_at_references(text: str) -> List[str]:
    """从 prompt 文本中提取所有 @file 引用。"""
    refs = []
    for token in text.split():
        if token.startswith("@") and len(token) > 1:
            refs.append(token[1:])
    return refs


# ============================================================================
# ! bash 执行
# ============================================================================

def run_bash(command: str, cwd: Optional[str] = None, timeout: int = 30) -> Tuple[int, str, str]:
    """执行一次性 bash 命令。返回 (returncode, stdout, stderr)。"""
    try:
        result = subprocess.run(
            command, shell=True, cwd=cwd or os.getcwd(),
            capture_output=True, text=True, timeout=timeout)
        return result.returncode, result.stdout, result.stderr
    except subprocess.TimeoutExpired:
        return 124, "", f"command timed out after {timeout}s"
    except Exception as e:
        return 1, "", str(e)


def complete_bash_history(query: str) -> List[Completion]:
    """! bash 历史补全（§5.1）。

    来源：~/.bash_history 或 ~/.zsh_history
    过滤：以输入开头；去重：相同命令只显示最近一次。
    """
    query = query.strip()
    history_files = [
        Path.home() / ".zsh_history",
        Path.home() / ".bash_history",
    ]
    commands: List[str] = []
    for hf in history_files:
        if hf.exists():
            try:
                lines = hf.read_text(errors="ignore").splitlines()
                for ln in lines:
                    # zsh 扩展历史格式： ": 1234567890:0;command"
                    if ln.startswith(":") and ";" in ln:
                        ln = ln.split(";", 1)[1]
                    ln = ln.strip()
                    if ln:
                        commands.append(ln)
                break
            except Exception:
                continue

    # 去重（保留最近 = 后出现的），再反转使最近在前
    seen = set()
    uniq = []
    for cmd in reversed(commands):
        if cmd in seen:
            continue
        seen.add(cmd)
        uniq.append(cmd)

    results = []
    for cmd in uniq:
        if query and not cmd.startswith(query):
            continue
        results.append(Completion(text=f"! {cmd}", kind="bash", score=80))
        if len(results) >= 8:
            break
    return results
