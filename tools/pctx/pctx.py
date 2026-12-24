#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pctx - AgentHub 的确定性项目上下文 CLI (v0.6).

不调用 LLM、不访问网络。读命令只读；写命令：render（适配入口）、new（项目包）、
remember/edit/promote/reject/stale/merge/supersede/link/review（knowledge）、
sharing（Hub 级项目共享关系）、migrate-knowledge（旧条目字段回填）。
"""

from __future__ import annotations

import argparse
import datetime
import difflib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.stderr.write("pctx: 缺少依赖 PyYAML，请先安装：py -3 -m pip install pyyaml\n")
    raise SystemExit(3)

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
BEGIN = "<!-- pctx:managed:begin project={id} -->"
END = "<!-- pctx:managed:end project={id} -->"
STATUSES = ("active", "paused", "archived")
KNOWLEDGE_KINDS = ("procedure", "pitfall", "decision", "requirement", "suspected-risk")
KNOWLEDGE_CONFIDENCES = ("low", "medium", "high", "absolute")
KNOWLEDGE_STATUSES = ("candidate", "verified", "stale", "superseded")
KNOWLEDGE_VISIBILITIES = ("shared", "private")
REQUIRED = ("schemaVersion", "id", "name", "status", "root", "docs")
SEARCH_EXT = {".md", ".markdown", ".txt", ".yaml", ".yml", ".json"}
PCTX_VERSION = "0.6.1"
SEED_CONTRACT_VERSION = 2
KNOWLEDGE_FEATURES = [
    "knowledge.meta.origin",
    "knowledge.meta.topics",
    "knowledge.meta.visibility",
    "knowledge.revision",
    "knowledge.revise",
    "knowledge.supersede",
    "knowledge.link",
    "knowledge.conflict",
    "knowledge.review-pending",
    "knowledge.review-pending-create",
    "knowledge.recall.shared",
    "knowledge.sharing",
    "knowledge.migrate",
]
PCTX_FEATURES = [
    "project.list", 
    "project.show", 
    "project.resolve", 
    "project.card", 
    "project.search",
    "project.validate", 
    "project.doctor",
    "project.render", 
    "project.new",
    "knowledge.remember", 
    "knowledge.recall", 
    "knowledge.recall.status",
    "knowledge.recall.min-score", 
    "knowledge.lifecycle", 
    "knowledge.dedupe",
    "knowledge.validate", 
    "knowledge.review", 
    "knowledge.edit", 
    "knowledge.assist",
    "knowledge.custom-kind",
    *KNOWLEDGE_FEATURES,
]


class CtxError(Exception):
    """可预期错误：输出到 stderr，退出码 2。"""


def dumps(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2)


def load_yaml(path: Path) -> dict:
    if not path.is_file():
        raise CtxError(f"文件不存在: {path}")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        raise CtxError(f"YAML 解析失败: {path}: {exc}")
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise CtxError(f"YAML 顶层必须是映射: {path}")
    return data


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def find_hub(cli_value: str | None) -> Path:
    if cli_value:
        p = Path(cli_value).expanduser()
    elif os.environ.get("PCTX_HOME"):
        p = Path(os.environ["PCTX_HOME"]).expanduser()
    else:
        here = Path(__file__).resolve()
        for c in [here.parent.parent.parent, *Path.cwd().resolve().parents]:
            if (c / "hub.yaml").is_file():
                return c
        raise CtxError("找不到 hub：请用 --hub / PCTX_HOME，或把 pctx 放在 <hub>/tools/pctx/ 下")
    p = p.resolve()
    if not (p / "hub.yaml").is_file():
        raise CtxError(f"不是有效的 Hub（缺少 hub.yaml）: {p}")
    return p


class Hub:
    def __init__(self, root: Path):
        self.root = root
        self.config = load_yaml(root / "hub.yaml")
        paths = self.config.get("paths") or {}
        self.projects_dir = root / str(paths.get("projects", "projects"))
        self.adapters_dir = root / str(paths.get("adapters", "adapters"))
        self.templates_dir = root / str(paths.get("templates", "templates"))
        self.tools_dir = root / str(paths.get("tools", "tools"))
        defaults = self.config.get("defaults") or {}
        self.card_max = int(defaults.get("cardMaxChars", 2400))

    def load_project(self, project: str):
        pdir = self.projects_dir / project
        mpath = pdir / "project.yaml"
        if not mpath.is_file():
            raise CtxError(f"未知项目: {project}（找不到 {mpath}）")
        return pdir, load_yaml(mpath)

    def projects(self):
        if not self.projects_dir.is_dir():
            return []
        out = []
        for pdir in sorted(self.projects_dir.iterdir(), key=lambda p: p.name.lower()):
            if not pdir.is_dir():
                continue
            mpath = pdir / "project.yaml"
            if not mpath.is_file():
                continue
            try:
                man = load_yaml(mpath)
            except CtxError:
                continue
            out.append((pdir, man))
        return out


def manifest_root(man: dict) -> Path:
    raw = man.get("root")
    if not raw:
        raise CtxError("project.yaml 缺少 root")
    p = Path(os.path.expandvars(str(raw))).expanduser()
    if not p.is_absolute():
        raise CtxError(f"root 必须是绝对路径: {raw}")
    return p


def git_common_dir(path: Path):
    p = path if path.is_dir() else path.parent
    try:
        out = subprocess.run(
            ["git", "-C", str(p), "rev-parse", "--git-common-dir"],
            capture_output=True, text=True, timeout=10,
        )
    except Exception:
        return None
    if out.returncode != 0:
        return None
    raw = out.stdout.strip()
    if not raw:
        return None
    gp = Path(raw)
    if not gp.is_absolute():
        gp = p / gp
    try:
        return os.path.normcase(str(gp.resolve()))
    except OSError:
        return os.path.normcase(str(gp))


def resolve_project(hub: Hub, path: Path):
    """返回 (project_id, root, manifest) 或 None。"""
    try:
        cand = path.expanduser().resolve()
    except OSError:
        cand = path.absolute()
    cand_key = os.path.normcase(str(cand))
    matches = []
    for pdir, man in hub.projects():
        try:
            root = manifest_root(man).resolve()
        except (CtxError, OSError):
            continue
        root_key = os.path.normcase(str(root))
        if cand_key == root_key or cand_key.startswith(root_key + os.sep):
            matches.append((len(root_key), pdir.name, man, root))
    if matches:
        matches.sort(key=lambda x: -x[0])
        return matches[0][1], matches[0][3], matches[0][2]
    common = git_common_dir(cand)
    if common:
        for pdir, man in hub.projects():
            try:
                root = manifest_root(man)
            except CtxError:
                continue
            if root.exists() and git_common_dir(root) == common:
                return pdir.name, root, man
    return None


# --------------------------------------------------------------------------- commands


def read_seed_manifest(hub: Hub) -> dict | None:
    """Read the optional Seed manifest. A missing manifest means a legacy Seed."""
    path = hub.root / "seed.json"
    if not path.is_file():
        return None
    try:
        data = json.loads(read_text(path))
    except Exception as exc:
        raise CtxError(f"seed.json 解析失败: {exc}")
    if not isinstance(data, dict):
        raise CtxError("seed.json 顶层必须是 JSON 对象")
    return data


def cmd_capabilities(hub: Hub, args) -> int:
    manifest = read_seed_manifest(hub) or {}
    version = manifest.get("contractVersion")
    # A Seed with this command but without a manifest is treated as the current
    # contract; the plugin separately flags it as legacy/unversioned.
    contract = version if isinstance(version, int) else SEED_CONTRACT_VERSION
    info = {
        "ok": True,
        "pctxVersion": PCTX_VERSION,
        "seedVersion": manifest.get("seedVersion"),
        "contractVersion": contract,
        "features": PCTX_FEATURES,
    }
    if getattr(args, "json", False):
        print(dumps(info))
    else:
        print(f"pctx {PCTX_VERSION} · seed {info['seedVersion'] or 'legacy'} · contract {contract}")
        print("features: " + ", ".join(PCTX_FEATURES))
    return 0


def cmd_list(hub: Hub, args) -> int:
    rows = []
    for pdir, man in hub.projects():
        rows.append({
            "id": pdir.name,
            "name": man.get("name", ""),
            "status": man.get("status", ""),
            "root": man.get("root", ""),
            "description": man.get("description", ""),
        })
    if args.json:
        print(dumps(rows))
        return 0
    if not rows:
        print("(没有项目)")
        return 0
    for r in rows:
        print(f"{r['id']}\t{r['name']}\t[{r['status']}]\t{r['root']}")
    return 0


def cmd_show(hub: Hub, args) -> int:
    pdir, man = hub.load_project(args.project)
    if args.json:
        print(dumps({"id": pdir.name, "package": str(pdir), "manifest": man}))
    else:
        print(f"package: {pdir}")
        print(yaml.safe_dump(man, allow_unicode=True, sort_keys=False).rstrip())
    return 0


def cmd_resolve(hub: Hub, args) -> int:
    p = Path(args.path or os.getcwd())
    hit = resolve_project(hub, p)
    if not hit:
        if args.json:
            print(dumps({"ok": False, "path": str(p)}))
        else:
            print(f"未找到所属项目: {p}")
        return 2
    pid, root, man = hit
    if args.json:
        print(dumps({"ok": True, "project": pid, "name": man.get("name", ""), "root": str(root), "path": str(p)}))
    else:
        print(f"{pid}\t{man.get('name', '')}\t{root}")
    return 0


def cmd_card(hub: Hub, args) -> int:
    pdir, _ = hub.load_project(args.project)
    card = pdir / "card.md"
    if not card.is_file():
        raise CtxError(f"缺少 card.md: {card}")
    print(read_text(card).rstrip())
    return 0


def cmd_adapters(hub: Hub, args) -> int:
    rows = []
    if hub.adapters_dir.is_dir():
        for f in sorted(hub.adapters_dir.glob("*.yaml")):
            ad = load_yaml(f)
            rows.append({
                "id": ad.get("id", f.stem),
                "name": ad.get("name", ""),
                "status": ad.get("status", ""),
                "notes": ad.get("notes", ""),
                "entry": ad.get("entry"),
                "skills": ad.get("skills"),
            })
    if args.json:
        print(dumps(rows))
        return 0
    for r in rows:
        entry = r.get("entry") or {}
        sk = r.get("skills") or {}
        print(f"{r['id']}\t[{r['status']}]\t{r['name']}\tentry={entry.get('file', '-')}\tskills={sk.get('dir', '-')}")
    return 0


def _search_files(pdir: Path):
    targets = [pdir / "card.md", pdir / "skills", pdir / "docs", pdir / "knowledge",
               pdir / "scenarios", pdir / "prompts"]
    for t in targets:
        if t.is_file():
            yield t
        elif t.is_dir():
            for f in t.rglob("*"):
                if f.is_file() and f.suffix.lower() in SEARCH_EXT:
                    yield f


def cmd_search(hub: Hub, args) -> int:
    pdir, _ = hub.load_project(args.project)
    query = " ".join(args.query).strip()
    if not query:
        raise CtxError("query 不能为空")
    terms = [t.lower() for t in query.split()]
    hits = []
    truncated = False
    for f in _search_files(pdir):
        if len(hits) >= args.max:
            truncated = True
            break
        try:
            lines = read_text(f).splitlines()
        except Exception:
            continue
        for i, line in enumerate(lines, 1):
            low = line.lower()
            if all(t in low for t in terms):
                hits.append({"file": str(f.relative_to(pdir)).replace("\\", "/"), "line": i, "text": line.strip()[:300]})
                if len(hits) >= args.max:
                    truncated = True
                    break
    if args.json:
        print(dumps({"project": args.project, "query": query, "hits": hits, "truncated": truncated}))
    else:
        for h in hits:
            print(f"{h['file']}:{h['line']}: {h['text']}")
        if not hits:
            print("(无匹配)")
    return 0


def _frontmatter(text: str):
    if not text.startswith("---"):
        return None
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            try:
                data = yaml.safe_load("\n".join(lines[1:i]))
            except Exception:
                return None
            return data if isinstance(data, dict) else None
    return None


def validate_project(hub: Hub, pid: str) -> list:
    issues = []

    def add(level, code, message):
        issues.append({"level": level, "code": code, "message": message})

    pdir = hub.projects_dir / pid
    if not pdir.is_dir():
        add("error", "project.missing", f"项目目录不存在: {pdir}")
        return issues
    mpath = pdir / "project.yaml"
    if not mpath.is_file():
        add("error", "manifest.missing", "缺少 project.yaml")
        return issues
    try:
        man = load_yaml(mpath)
    except CtxError as exc:
        add("error", "manifest.yaml", str(exc))
        return issues

    for name in REQUIRED:
        if name not in man:
            add("error", "manifest.required", f"缺少必填字段: {name}")
    if man.get("schemaVersion") != 1:
        add("error", "manifest.version", f"schemaVersion 应为 1，实际为 {man.get('schemaVersion')!r}")
    pid_val = str(man.get("id", ""))
    if not ID_RE.match(pid_val):
        add("error", "manifest.id", f"id 不合法: {pid_val!r}")
    if pid_val != pid:
        add("error", "manifest.id", f"id ({pid_val}) 必须与目录名 ({pid}) 一致")
    if man.get("status") not in STATUSES:
        add("error", "manifest.status", f"status 不合法: {man.get('status')!r}")

    root = None
    if man.get("root"):
        root = Path(os.path.expandvars(str(man["root"]))).expanduser()
        if not root.is_absolute():
            add("error", "manifest.root", "root 必须是绝对路径")
        elif not root.exists():
            add("error", "manifest.root", f"root 不存在: {root}")
        elif not root.is_dir():
            add("error", "manifest.root", f"root 不是目录: {root}")

    docs = man.get("docs")
    if not isinstance(docs, dict):
        add("error", "docs.type", "docs 必须是映射（project / process / inbox）")
    else:
        for key in ("project", "process", "inbox"):
            rel = docs.get(key)
            if not rel:
                add("error", "docs.path", f"docs.{key} 未配置")
                continue
            d = Path(str(rel))
            if not d.is_absolute():
                d = pdir / d
            if not d.is_dir():
                add("error", "docs.dir", f"目录不存在: {rel}")

    card = pdir / "card.md"
    if not card.is_file():
        add("error", "card.missing", "缺少 card.md")
    else:
        text = read_text(card)
        if not text.strip():
            add("error", "card.empty", "card.md 为空")
        elif len(text) > hub.card_max:
            add("warning", "card.size", f"card.md 长度 {len(text)} 超过上限 {hub.card_max}")

    es = man.get("entrySkill")
    if es and not (pdir / "skills" / str(es) / "SKILL.md").is_file():
        add("error", "skill.entry", f"entrySkill 不存在: {es}")

    sdir = pdir / "skills"
    if not sdir.is_dir():
        add("warning", "skills.missing", "没有 skills/ 目录")
    else:
        dirs = sorted(x for x in sdir.iterdir() if x.is_dir())
        if not dirs:
            add("warning", "skills.empty", "skills/ 为空")
        for sd in dirs:
            sf = sd / "SKILL.md"
            if not sf.is_file():
                add("error", "skill.file", f"skill 缺少 SKILL.md: {sd.name}")
                continue
            fm = _frontmatter(read_text(sf))
            if fm is None:
                add("error", "skill.frontmatter", f"SKILL.md 缺少 YAML frontmatter: {sd.name}")
                continue
            if fm.get("name") != sd.name:
                add("error", "skill.name", f"frontmatter.name ({fm.get('name')!r}) 与目录名 ({sd.name}) 不一致")
            if not str(fm.get("description", "")).strip():
                add("error", "skill.description", f"缺少 description: {sd.name}")

    kdir = pdir / "knowledge"
    if not kdir.is_dir():
        add("warning", "knowledge.missing", "没有 knowledge/ 目录")
    else:
        seen_ids = {}
        active_records = []
        today = datetime.date.today()
        for sub in ("entries", "inbox"):
            d = kdir / sub
            if not d.is_dir():
                add("warning", "knowledge.dir", f"knowledge/{sub} 不存在")
                continue
            for f in sorted(d.glob("*.md")):
                if f.name.lower() == "readme.md":
                    continue
                fm = _frontmatter(read_text(f))
                if fm is None:
                    add("error", "knowledge.frontmatter", f"缺少 YAML frontmatter: {f.relative_to(pdir)}")
                    continue
                for req in ("id", "title", "kind", "status"):
                    if not fm.get(req):
                        add("error", "knowledge.required", f"缺少字段 {req}: {f.relative_to(pdir)}")
                if fm.get("status") not in KNOWLEDGE_STATUSES:
                    add("error", "knowledge.status", f"未知 status {fm.get('status')!r}: {f.relative_to(pdir)}")
                vis = fm.get("visibility")
                if vis is not None and vis not in KNOWLEDGE_VISIBILITIES:
                    add("error", "knowledge.visibility", f"未知 visibility {vis!r}: {f.relative_to(pdir)}")
                if not str(fm.get("origin") or "").strip():
                    add("warning", "knowledge.origin", f"缺少 origin（共享/迁移需要）: {f.relative_to(pdir)}")
                elif str(fm.get("origin")).strip() != pid:
                    add("warning", "knowledge.origin", f"origin={fm.get('origin')!r} 与所在项目 {pid} 不一致: {f.relative_to(pdir)}")
                if "topics" not in fm:
                    add("warning", "knowledge.topics", f"缺少 topics 领域标签: {f.relative_to(pdir)}")
                if fm.get("needs_review"):
                    add("warning", "knowledge.needs_review", f"AI 修订后待复核: {f.relative_to(pdir)}")
                if fm.get("conflict_with"):
                    add("warning", "knowledge.conflict", f"存在未裁决冲突: {f.relative_to(pdir)}")
                kid = str(fm.get("id") or f.stem)
                if kid in seen_ids:
                    add("error", "knowledge.duplicate", f"id 重复 {kid}: {f.relative_to(pdir)} 与 {seen_ids[kid]}")
                else:
                    seen_ids[kid] = str(f.relative_to(pdir))
                if sub == "inbox" and fm.get("status") == "verified":
                    add("warning", "knowledge.placement", f"verified 条目放在 inbox: {f.relative_to(pdir)}")
                if sub == "entries" and fm.get("status") == "candidate":
                    add("warning", "knowledge.placement", f"candidate 条目放在 entries: {f.relative_to(pdir)}")
                srcs = fm.get("source")
                if not srcs or (isinstance(srcs, list) and not any(str(x).strip() for x in srcs)):
                    add("error", "knowledge.source", f"缺少 source: {f.relative_to(pdir)}")
                created = _date_of(fm.get("created"))
                if fm.get("status") == "candidate" and created and (today - created).days > 30:
                    add("warning", "knowledge.candidate_age", f"candidate 已超过 30 天未处理: {f.relative_to(pdir)}")
                if fm.get("status") == "verified":
                    verified = _date_of(fm.get("verified"))
                    if not verified:
                        add("warning", "knowledge.verified_at", f"verified 缺 verified 日期: {f.relative_to(pdir)}")
                    elif (today - verified).days > 90:
                        add("warning", "knowledge.review_due", f"verified 已超 90 天未复核: {f.relative_to(pdir)}")
                if fm.get("status") in ("verified", "candidate"):
                    rec = _knowledge_record(sub, f)
                    if rec:
                        active_records.append(rec)
        for i in range(len(active_records)):
            for j in range(i + 1, len(active_records)):
                a, b = active_records[i], active_records[j]
                rt = _knowledge_similarity(a["title"], b["title"])
                rb = _knowledge_similarity(a["body"], b["body"])
                if rb >= 0.88 or (rt >= 0.80 and rb >= 0.55) or (rt >= 0.95 and rb >= 0.45):
                    add("warning", "knowledge.near_duplicate",
                        f"近似重复: {a['id']} 与 {b['id']}（title={rt:.2f}, body={rb:.2f}）")

    for aid in man.get("adapters") or []:
        if not (hub.adapters_dir / f"{aid}.yaml").is_file():
            add("error", "adapter.unknown", f"adapters 引用了未知适配器: {aid}")

    if root is not None and root.is_dir():
        rt = man.get("runtime") or {}
        if isinstance(rt, dict):
            for proc in rt.get("processes") or []:
                exe = proc.get("exe") if isinstance(proc, dict) else None
                if exe and not (root / exe).exists():
                    add("warning", "runtime.process", f"进程文件不存在: {exe}")
            for log in rt.get("logs") or []:
                pattern = log.get("glob") if isinstance(log, dict) else None
                if pattern:
                    try:
                        found = list(root.glob(pattern))
                    except Exception:
                        found = []
                    if not found:
                        add("info", "runtime.logs", f"当前无匹配日志（可能尚未运行）: {pattern}")

    cmds = man.get("commands") or {}
    if isinstance(cmds, dict):
        for cname, c in cmds.items():
            if isinstance(c, dict) and c.get("run") and c.get("verified") is not True:
                add("warning", "command.unverified", f"命令 {cname} 未验证 (verified=false)")
    return issues


def _summarize(issues):
    errors = sum(1 for i in issues if i["level"] == "error")
    warnings = sum(1 for i in issues if i["level"] == "warning")
    infos = sum(1 for i in issues if i["level"] == "info")
    return errors, warnings, infos


def _print_issues(pid: str, issues) -> None:
    errors, warnings, infos = _summarize(issues)
    print(f"{'FAIL' if errors else 'OK'}: {pid} (errors={errors}, warnings={warnings}, info={infos})")
    for i in issues:
        print(f"  [{i['level'].upper()}] {i['code']}: {i['message']}")


def _pick_pids(hub: Hub, project: str | None) -> list:
    if project:
        return [project]
    return [p.name for p, _ in hub.projects()]


def cmd_validate(hub: Hub, args) -> int:
    pids = _pick_pids(hub, args.project)
    if not pids:
        if args.json:
            print(dumps({"ok": True, "projects": []}))
        else:
            print("(没有项目)")
        return 0
    results = []
    all_ok = True
    for pid in pids:
        issues = validate_project(hub, pid)
        errors, warnings, infos = _summarize(issues)
        ok = errors == 0
        all_ok = all_ok and ok
        results.append({"project": pid, "ok": ok, "issues": issues})
        if not args.json:
            _print_issues(pid, issues)
    sharing_issues = validate_sharing(hub)
    if any(i.get("level") == "error" for i in sharing_issues):
        all_ok = False
    if args.json:
        print(dumps({"ok": all_ok, "projects": results, "sharing": sharing_issues}))
    elif sharing_issues:
        print("sharing:")
        for issue in sharing_issues:
            print(f"  [{issue['level']}] {issue['code']}: {issue['message']}")
    return 0 if all_ok else 1


def _adapter_issues(hub: Hub, pid: str, pdir: Path, man: dict) -> list:
    issues = []

    def add(level, code, message):
        issues.append({"level": level, "code": code, "message": message})

    raw_root = man.get("root")
    if not raw_root:
        return issues
    root = Path(str(raw_root))
    for aid in man.get("adapters") or []:
        apath = hub.adapters_dir / f"{aid}.yaml"
        if not apath.is_file():
            continue  # validate covers this
        try:
            ad = load_yaml(apath)
        except CtxError as exc:
            add("error", "adapter.yaml", f"{aid}: {exc}")
            continue
        if ad.get("status") != "active":
            add("warning", "adapter.status", f"适配器 {aid} 状态为 {ad.get('status')!r}，不参与渲染")
            continue
        entry = ad.get("entry") or {}
        if entry.get("mode") == "managed-block" and entry.get("file"):
            f = root / str(entry["file"])
            if not f.is_file():
                add("warning", "adapter.entry", f"入口文件未渲染: {f}")
            else:
                txt = read_text(f)
                b = BEGIN.format(id=pid)
                e = END.format(id=pid)
                if b not in txt or e not in txt:
                    add("warning", "adapter.entry", f"入口文件缺少托管块: {f}")
                else:
                    body = txt[txt.index(b): txt.index(e) + len(e)]
                    if "AgentHub" not in body:
                        add("warning", "adapter.entry", f"入口文件托管块可能损坏: {f}")
        sk = ad.get("skills")
        if isinstance(sk, dict) and sk.get("dir"):
            link = root / str(sk["dir"])
            expected = (pdir / "skills").resolve()
            if not link.exists():
                add("warning", "adapter.skills", f"skills 链接未渲染: {link}")
            else:
                try:
                    actual = link.resolve()
                except OSError:
                    actual = link
                if actual != expected:
                    add("warning", "adapter.skills", f"skills 目录未指向 Hub: {link} -> {actual}")
    return issues


def cmd_doctor(hub: Hub, args) -> int:
    pids = _pick_pids(hub, args.project)
    if not pids:
        if args.json:
            print(dumps({"ok": True, "projects": []}))
        else:
            print("(没有项目)")
        return 0
    results = []
    all_ok = True
    for pid in pids:
        issues = validate_project(hub, pid)
        if (hub.projects_dir / pid / "project.yaml").is_file():
            try:
                pdir, man = hub.load_project(pid)
                issues += _adapter_issues(hub, pid, pdir, man)
            except CtxError as exc:
                issues.append({"level": "error", "code": "project.load", "message": str(exc)})
        errors, warnings, infos = _summarize(issues)
        ok = errors == 0
        all_ok = all_ok and ok
        results.append({"project": pid, "ok": ok, "issues": issues})
        if not args.json:
            _print_issues(pid, issues)
    if args.json:
        print(dumps({"ok": all_ok, "projects": results}))
    return 0 if all_ok else 1


def _render_block(hub: Hub, pid: str, pdir: Path, man: dict) -> str:
    hub_s = str(hub.root).replace("\\", "/")
    pack = str(pdir).replace("\\", "/")
    docs = man.get("docs") or {}

    def doc_path(key: str) -> str:
        rel = str(docs.get(key, "")).strip()
        return f"{pack}/{rel.replace(chr(92), '/')}" if rel else ""

    lines = [
        "## AgentHub project context (managed by pctx; do not edit this block)",
        "",
        f"- Hub: `{hub_s}`",
        f"- Project: `{pid}` — {man.get('name', '')}",
        f"- Read first: `{pack}/card.md`",
    ]
    es = man.get("entrySkill")
    if es:
        lines.append(f"- Entry skill: `{es}` (read `{pack}/skills/{es}/SKILL.md` if the IDE has not loaded it)")
    lines += [
        f"- CLI: `py -3 \"{hub_s}/tools/pctx/pctx.py\" card {pid}`",
        f"- Docs: project `{doc_path('project')}` ; process `{doc_path('process')}`",
        f"- Seed dev handbook: `{hub_s}/DEVELOPMENT.md` — read before modifying Seed/pctx/templates/plugin; update its version record before finishing.",
        "- Safety: obey `project.yaml` → `safety`; never assume an action is allowed.",
    ]
    return "\n".join(lines)


def ensure_managed_block(path: Path, pid: str, block: str) -> str:
    b = BEGIN.format(id=pid)
    e = END.format(id=pid)
    existed = path.exists()
    if existed:
        txt = read_text(path)
        if b in txt:
            if e not in txt:
                raise CtxError(f"入口文件托管块缺少结束标记: {path}")
            start = txt.index(b)
            end = txt.index(e) + len(e)
            new = txt[:start] + b + "\n" + block + "\n" + e + txt[end:]
        else:
            new = (txt.rstrip() + "\n\n" if txt.strip() else "") + b + "\n" + block + "\n" + e + "\n"
    else:
        new = b + "\n" + block + "\n" + e + "\n"
    if existed and new == txt:
        return "unchanged"
    write_text(path, new)
    return "updated" if existed else "created"


def ensure_junction(link: Path, target: Path) -> str:
    target = target.resolve()
    if not target.is_dir():
        raise CtxError(f"技能目录不存在: {target}")
    if link.exists() or link.is_symlink():
        try:
            if link.resolve() == target:
                return "unchanged"
        except OSError:
            pass
        raise CtxError(f"链接冲突: {link} 已存在且不指向 {target}；请人工处理")
    link.parent.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        res = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(target)],
            capture_output=True, text=True,
        )
        if res.returncode != 0 or not link.exists():
            raise CtxError(f"创建目录 junction 失败: {link} -> {target}: {(res.stderr or res.stdout).strip()}")
    else:
        os.symlink(str(target), str(link), target_is_directory=True)
    return "linked"


def git_exclude_file(root: Path):
    if not root.is_dir():
        return None
    try:
        r = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--git-path", "info/exclude"],
            capture_output=True, text=True, timeout=10,
        )
    except Exception:
        return None
    if r.returncode != 0:
        return None
    raw = r.stdout.strip()
    if not raw:
        return None
    p = Path(raw)
    if not p.is_absolute():
        p = root / p
    return p


def add_git_excludes(root: Path, patterns: list) -> str | None:
    p = git_exclude_file(root)
    if p is None:
        return None
    p.parent.mkdir(parents=True, exist_ok=True)
    existing = p.read_text(encoding="utf-8") if p.exists() else ""
    lines = existing.splitlines()
    add = []
    for pat in patterns:
        if not pat:
            continue
        norm = "/" + pat.lstrip("/").replace("\\", "/").rstrip("/")
        if norm not in lines and norm not in add:
            add.append(norm)
    if not add:
        return "unchanged"
    out = existing
    if out and not out.endswith("\n"):
        out += "\n"
    out += "\n# AgentHub local adapters (added by pctx render)\n" + "\n".join(add) + "\n"
    write_text(p, out)
    return "updated"


def render_project(hub: Hub, project: str, adapter_ids=None) -> list:
    pdir, man = hub.load_project(project)
    root = manifest_root(man)
    if not root.is_dir():
        raise CtxError(f"root 不存在: {root}")
    adapter_ids = adapter_ids if adapter_ids else (man.get("adapters") or [])
    if not adapter_ids:
        raise CtxError("项目未声明 adapters，且未传 --adapter")
    actions = []
    exclude_patterns = []
    for aid in adapter_ids:
        apath = hub.adapters_dir / f"{aid}.yaml"
        if not apath.is_file():
            raise CtxError(f"未知适配器: {aid}")
        ad = load_yaml(apath)
        if ad.get("status") != "active":
            raise CtxError(f"适配器 {aid} 状态是 {ad.get('status')!r}，不可渲染")
        entry = ad.get("entry") or {}
        if entry.get("mode") == "managed-block" and entry.get("file"):
            f = root / str(entry["file"])
            status = ensure_managed_block(f, project, _render_block(hub, project, pdir, man))
            actions.append({"adapter": aid, "kind": "entry", "path": str(f), "status": status})
            exclude_patterns.append(str(entry["file"]))
        sk = ad.get("skills")
        if isinstance(sk, dict) and sk.get("dir"):
            link = root / str(sk["dir"])
            status = ensure_junction(link, pdir / "skills")
            actions.append({"adapter": aid, "kind": "skills-link", "path": str(link), "target": str((pdir / "skills").resolve()), "status": status})
            exclude_patterns.append(str(sk["dir"]))
    ex = add_git_excludes(root, exclude_patterns) if exclude_patterns else None
    if ex is not None:
        gp = git_exclude_file(root)
        actions.append({"adapter": "*", "kind": "git-exclude", "path": str(gp) if gp else "", "status": ex})
    return actions


def cmd_render(hub: Hub, args) -> int:
    actions = render_project(hub, args.project, args.adapter)
    if args.json:
        print(dumps({"project": args.project, "actions": actions}))
    else:
        for a in actions:
            tail = f" -> {a['target']}" if "target" in a else ""
            print(f"{a['status']}: {a['kind']} {a['path']}{tail}")
    return 0


# --------------------------------------------------------------------------- knowledge layer


def _norm_knowledge_text(text: str) -> str:
    return re.sub(r"[\W_]+", "", str(text or "").lower())


def _knowledge_similarity(a: str, b: str) -> float:
    na, nb = _norm_knowledge_text(a), _norm_knowledge_text(b)
    if not na or not nb:
        return 0.0
    return difflib.SequenceMatcher(None, na, nb).ratio()


def _find_duplicate_knowledge(recs: list, title: str, body: str, ignore_id: str = None):
    """Return an active record that is near-duplicate, or None."""
    for r in recs:
        if r["id"] == ignore_id or r["status"] not in ("verified", "candidate"):
            continue
        rt = _knowledge_similarity(title, r["title"])
        rb = _knowledge_similarity(body, r["body"])
        # Require body evidence as well: two distinct topics can share a
        # boilerplate title like "Procedure A/B". Exact/cloned bodies match.
        if rb >= 0.88 or (rt >= 0.80 and rb >= 0.55) or (rt >= 0.95 and rb >= 0.45):
            return r
    return None


def _find_knowledge(pdir: Path, kid: str):
    for sub, f in _knowledge_files(pdir):
        rec = _knowledge_record(sub, f)
        if rec and (rec["id"] == kid or f.stem == kid):
            return rec
    return None


def _write_knowledge(path: Path, fm: dict, body: str):
    text = "---\n" + yaml.safe_dump(fm, allow_unicode=True, sort_keys=False).rstrip() + "\n---\n\n" + str(body).strip() + "\n"
    write_text(path, text)


def _git_head_of_project(man) -> str:
    root = man.get("root") if isinstance(man, dict) else None
    if not root:
        return ""
    try:
        r = subprocess.run(["git", "-C", str(root), "rev-parse", "--short", "HEAD"],
                           capture_output=True, text=True, timeout=5)
        return r.stdout.strip() if r.returncode == 0 else ""
    except Exception:
        return ""


def _date_of(value):
    try:
        return datetime.date.fromisoformat(str(value)[:10])
    except Exception:
        return None


def _knowledge_files(pdir: Path):
    kdir = pdir / "knowledge"
    for sub in ("entries", "inbox"):
        d = kdir / sub
        if not d.is_dir():
            continue
        for f in sorted(d.glob("*.md")):
            if f.name.lower() == "readme.md":
                continue
            yield sub, f


def _as_str_list(value):
    if value is None:
        return []
    if isinstance(value, str):
        return [value] if value.strip() else []
    if isinstance(value, (list, tuple)):
        return [str(x) for x in value if str(x).strip()]
    return []


def _normalize_topics(value):
    """Normalise domain tags: lower-case latin, dedupe, bounded count."""
    if isinstance(value, str):
        raw = re.split(r"[,，;；]", value)
    elif isinstance(value, (list, tuple)):
        raw = [str(x) for x in value]
    else:
        raw = []
    out = []
    for item in raw:
        t = re.sub(r"\s+", "-", str(item).strip().lower()).strip("-_,;，；")
        if t and t not in out:
            out.append(t)
    return out[:12]


def _knowledge_record(sub: str, path: Path):
    text = read_text(path)
    fm = _frontmatter(text)
    if fm is None:
        return None
    body = ""
    lines = text.splitlines()
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            body = "\n".join(lines[i + 1:]).strip()
            break
    triggers = fm.get("triggers") or []
    if isinstance(triggers, str):
        triggers = [t.strip() for t in triggers.replace("，", ",").split(",") if t.strip()]
    sources = fm.get("source") or []
    if isinstance(sources, str):
        sources = [sources]
    visibility = str(fm.get("visibility") or "shared").strip().lower()
    if visibility not in KNOWLEDGE_VISIBILITIES:
        visibility = "shared"
    try:
        revision = max(1, int(fm.get("revision") or 1))
    except (TypeError, ValueError):
        revision = 1
    return {
        "id": str(fm.get("id") or path.stem),
        "title": str(fm.get("title") or ""),
        "kind": str(fm.get("kind") or ""),
        "status": str(fm.get("status") or "candidate"),
        "confidence": str(fm.get("confidence") or "medium"),
        "triggers": [str(t) for t in triggers],
        "source": [str(s) for s in sources],
        "path": path,
        "sub": sub,
        "body": body,
        "frontmatter": fm,
        "origin": str(fm.get("origin") or ""),
        "topics": _normalize_topics(fm.get("topics")),
        "visibility": visibility,
        "revision": revision,
        "needs_review": bool(fm.get("needs_review")),
        "related": _as_str_list(fm.get("related")),
        "conflict_with": _as_str_list(fm.get("conflict_with")),
    }


def _knowledge_history_dir(pdir: Path) -> Path:
    return pdir / "knowledge" / "history"


def _archive_knowledge_version(pdir: Path, rec: dict) -> str:
    """Copy the current file into knowledge/history/<id>/ before changing it."""
    src = rec["path"]
    if not src.is_file():
        return ""
    hidir = _knowledge_history_dir(pdir) / rec["id"]
    hidir.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    rev = int((rec["frontmatter"] or {}).get("revision") or 1)
    dest = hidir / f"r{rev}-{ts}.md"
    dest.write_bytes(src.read_bytes())
    return dest.relative_to(pdir).as_posix()


def _knowledge_brief(r: dict, score=None, origin=None, shared=None):
    item = {
        "id": r["id"], "title": r["title"], "kind": r["kind"], "status": r["status"],
        "confidence": r["confidence"], "triggers": r["triggers"], "source": r["source"],
        "body": r["body"], "topics": r["topics"], "visibility": r["visibility"],
        "origin": r.get("origin") or origin or "",
        "revision": r["revision"], "needs_review": r["needs_review"],
        "related": r["related"], "conflict_with": r["conflict_with"],
    }
    if score is not None:
        item["score"] = score
    if origin is not None:
        item["shared"] = bool(shared)
    return item


def cmd_recall(hub: Hub, args) -> int:
    pdir, _ = hub.load_project(args.project)
    include_shared = bool(getattr(args, "include_shared", False))
    # Stale/superseded are project history; cross-project recall only covers
    # active entries so explicit historical queries never leak retired notes.
    if include_shared and args.status in (None, "verified", "candidate"):
        sources = [(args.project, pdir, False)]
        for peer in peers_for(hub, args.project):
            if peer == args.project:
                continue
            pp = hub.projects_dir / peer
            if (pp / "project.yaml").is_file():
                sources.append((peer, pp, True))
    else:
        sources = [(args.project, pdir, False)]
    recs = []
    for origin, odir, is_shared in sources:
        for sub, f in _knowledge_files(odir):
            rec = _knowledge_record(sub, f)
            if not rec:
                continue
            if is_shared and rec["visibility"] != "shared":
                continue
            rec = dict(rec)
            rec["origin"] = rec["origin"] or origin
            rec["_source_project"] = origin
            rec["_shared"] = is_shared
            recs.append(rec)
    if args.status:
        recs = [r for r in recs if r["status"] == args.status]
    else:
        # stale / superseded are retired from normal recall; ask explicitly with --status.
        recs = [r for r in recs if r["status"] in ("verified", "candidate")]
    q = " ".join(args.query).strip().lower()
    terms = [t for t in q.split() if t]
    scored = []
    status_rank = {"verified": 0, "candidate": 1, "stale": 2, "superseded": 3}
    conf_rank = {"high": 0, "medium": 1, "low": 2, "absolute": -1}
    for r in recs:
        hay_name = (r["title"] + " " + " ".join(r["triggers"]) + " " + " ".join(r["topics"])).lower()
        hay_body = (r["body"] + " " + r["id"] + " " + r["kind"]).lower()
        if terms:
            score = 0
            matched = 0
            for t in terms:
                if t in hay_name:
                    score += 3
                    matched += 1
                elif t in hay_body:
                    score += 1
                    matched += 1
            if matched == 0:
                continue
        else:
            score = 0
        if args.min_score is not None and score < args.min_score:
            continue
        scored.append((score, r))
    # Project context comes first: every local hit outranks any shared hit.
    # Ties inside a tier use match score and knowledge quality.
    scored.sort(key=lambda x: (bool(x[1].get("_shared")), -x[0], status_rank.get(x[1]["status"], 9),
                               conf_rank.get(x[1]["confidence"], 9), x[1]["title"].lower()))
    if args.limit:
        scored = scored[: args.limit]
    if args.json:
        out = []
        for score, r in scored:
            out.append(_knowledge_brief(r, score, r["_source_project"], r["_shared"]))
        print(dumps(out))
        return 0
    if not scored:
        print("(no knowledge matches)")
        return 0
    for score, r in scored:
        rel = (f"{r['_source_project']}/{r['path'].name}" if r["_shared"]
               else r["path"].relative_to(pdir).as_posix())
        tag = f" · 共享自 {r['_source_project']}" if r["_shared"] else ""
        print(f"{r['id']}  [{r['status']} / {r['confidence']} / {r['kind']}]{tag}  {r['title']}")
        if r["triggers"]:
            print("  triggers: " + ", ".join(r["triggers"]))
        if r["topics"]:
            print("  topics: " + ", ".join(r["topics"]))
        if r["needs_review"]:
            print("  needs-review: true")
        print("  file: " + rel)
        snippet = " ".join(r["body"].split())
        if snippet:
            print("  " + (snippet[:260] + ("…" if len(snippet) > 260 else "")))
    return 0


def cmd_get(hub: Hub, args) -> int:
    pdir, _ = hub.load_project(args.project)
    rec = _find_knowledge(pdir, args.id)
    if not rec:
        raise CtxError(f"未知知识条目: {args.id}")
    data = {
        "ok": True,
        "id": rec["id"], "title": rec["title"], "kind": rec["kind"],
        "status": rec["status"], "confidence": rec["confidence"],
        "triggers": rec["triggers"], "source": rec["source"], "body": rec["body"],
        "origin": rec["origin"] or args.project, "topics": rec["topics"],
        "visibility": rec["visibility"], "revision": rec["revision"],
        "needs_review": rec["needs_review"], "related": rec["related"],
        "conflict_with": rec["conflict_with"],
        "file": rec["path"].relative_to(pdir).as_posix(),
    }
    if args.json:
        print(dumps(data))
    else:
        print(f"{data['id']}  [{data['status']} / {data['confidence']} / {data['kind']}]  {data['title']}")
        print(f"file: {data['file']}")
        print(data["body"])
    return 0


def cmd_edit(hub: Hub, args) -> int:
    pdir, _ = hub.load_project(args.project)
    rec = _find_knowledge(pdir, args.id)
    if not rec:
        raise CtxError(f"未知知识条目: {args.id}")
    fm = dict(rec["frontmatter"] or {})
    today = datetime.date.today().isoformat()
    title = str(args.title).strip() if args.title is not None else rec["title"]
    if not title:
        raise CtxError("title 不能为空")
    kind = str(args.kind).strip() if args.kind is not None else rec["kind"]
    if not kind:
        raise CtxError("kind 不能为空")
    confidence = str(args.confidence).strip() if args.confidence is not None else rec["confidence"]
    if confidence not in KNOWLEDGE_CONFIDENCES:
        raise CtxError(f"未知 confidence: {confidence}（只允许 {', '.join(KNOWLEDGE_CONFIDENCES)}）")
    if args.triggers is not None:
        triggers = [t.strip() for t in str(args.triggers).replace("，", ",").split(",") if t.strip()]
    else:
        triggers = list(rec["triggers"])
    if args.body is not None:
        body = str(args.body)
    elif args.body_file is not None:
        path = Path(args.body_file).expanduser()
        if not path.is_file():
            raise CtxError(f"正文文件不存在: {path}")
        body = read_text(path)
    else:
        body = rec["body"]
    topics = _normalize_topics(args.topics) if args.topics is not None else list(rec["topics"])
    visibility = str(args.visibility).strip().lower() if args.visibility is not None else rec["visibility"]
    if visibility not in KNOWLEDGE_VISIBILITIES:
        raise CtxError(f"未知 visibility: {visibility}（只允许 {', '.join(KNOWLEDGE_VISIBILITIES)}）")
    sources = list(rec["source"])
    for s in (getattr(args, "source_add", None) or []):
        s = str(s).strip()
        if s and s not in sources:
            sources.append(s)
    original_triggers = rec["triggers"]
    content_changed = any([
        title != rec["title"], kind != rec["kind"], confidence != rec["confidence"],
        triggers != original_triggers, topics != rec["topics"],
        visibility != rec["visibility"], body.strip() != rec["body"].strip(),
        sources != rec["source"],
    ])
    history = ""
    if content_changed:
        history = _archive_knowledge_version(pdir, rec)
        fm["revision"] = int(fm.get("revision") or 1) + 1
        fm["updated"] = today
    fm["title"] = title
    fm["kind"] = kind
    fm["confidence"] = confidence
    fm["triggers"] = triggers
    fm["topics"] = topics
    fm["visibility"] = visibility
    fm["source"] = sources
    fm["origin"] = rec["origin"] or args.project
    if int(fm.get("revision") or 1) < 1:
        fm["revision"] = 1
    by = str(getattr(args, "by", "user") or "user")
    reason = str(getattr(args, "reason", "") or "").strip()
    if content_changed and by == "ai":
        fm["revised_by"] = "ai"
        fm["revised_at"] = today
        if rec["status"] == "verified":
            fm["needs_review"] = True
            fm["review_requested_at"] = today
            if reason:
                fm["review_note"] = reason[:800]
    if getattr(args, "reviewed", False):
        fm.pop("needs_review", None)
        fm["reviewed_at"] = today
        fm["reviewed_by"] = "user"
        if reason:
            fm["review_note"] = reason[:800]
    _write_knowledge(rec["path"], fm, body)
    data = {
        "ok": True, "id": rec["id"], "status": rec["status"], "title": title,
        "kind": kind, "confidence": confidence, "triggers": triggers,
        "topics": topics, "visibility": visibility, "sources": sources,
        "revision": int(fm.get("revision") or 1),
        "needs_review": bool(fm.get("needs_review")),
        "changed": bool(content_changed), "history": history,
        "updated": fm.get("updated", rec["frontmatter"].get("updated", "")),
        "file": rec["path"].relative_to(pdir).as_posix(),
    }
    if args.json:
        print(dumps(data))
    else:
        tag = f" (revision {data['revision']})" if content_changed else ""
        print(f"updated: {data['id']}  [{data['status']} / {data['confidence']} / {data['kind']}]{tag}  {title}")
        if data["needs_review"]:
            print("needs-review: true")
    return 0


def cmd_remember(hub: Hub, args) -> int:
    pdir, _ = hub.load_project(args.project)
    kdir = pdir / "knowledge"
    for sub in ("entries", "inbox"):
        (kdir / sub).mkdir(parents=True, exist_ok=True)

    recs = []
    for sub, f in _knowledge_files(pdir):
        rec = _knowledge_record(sub, f)
        if rec:
            recs.append(rec)
    existing_ids = {r["id"] for r in recs}
    existing_stems = {r["path"].stem for r in recs}

    if args.id:
        if not re.match(r"^[A-Za-z0-9][A-Za-z0-9._-]*$", args.id):
            raise CtxError(f"知识条目 id 不合法: {args.id!r}")
        kid = args.id
        if kid in existing_ids or kid in existing_stems:
            raise CtxError(f"知识条目已存在: {kid}")
    else:
        prefix = f"K-{args.project.upper()}-"
        maxn = 0
        for r in recs:
            m = re.match(re.escape(prefix) + r"(\d+)$", r["id"])
            if m:
                maxn = max(maxn, int(m.group(1)))
        # Never reuse an id that was already published/rejected: rejected.jsonl
        # is an audit log, and reusing e.g. K-X-0007 for a different entry makes it ambiguous.
        rejected_log = kdir / "stats" / "rejected.jsonl"
        if rejected_log.is_file():
            try:
                for line in rejected_log.read_text(encoding="utf-8-sig").splitlines():
                    if not line.strip():
                        continue
                    rid = str(json.loads(line).get("id") or "")
                    m = re.match(re.escape(prefix) + r"(\d+)$", rid)
                    if m:
                        maxn = max(maxn, int(m.group(1)))
            except Exception:
                pass
        kid = f"{prefix}{maxn + 1:04d}"

    body = ""
    if args.body_file:
        bf = Path(args.body_file).expanduser()
        if not bf.is_file():
            raise CtxError(f"body 文件不存在: {bf}")
        body = bf.read_text(encoding="utf-8-sig")
    elif args.body:
        body = args.body
    body = body.strip() or "（待补）"

    triggers = [t.strip() for t in (args.triggers or "").replace("，", ",").split(",") if t.strip()]
    sources = args.source or ["unspecified"]
    title_clean = " ".join(args.title.split())
    if not getattr(args, "allow_duplicate", False):
        dup = _find_duplicate_knowledge(recs, title_clean, body)
        if dup is not None:
            raise CtxError(f"duplicate of {dup['id']}: 「{dup['title']}」 — 已存在近似活跃条目；用 --allow-duplicate 可强制新建")
    today = datetime.date.today().isoformat()
    kind_clean = str(args.kind).strip()
    if not kind_clean:
        raise CtxError("kind 不能为空")
    confidence_clean = str(args.confidence).strip()
    if confidence_clean not in KNOWLEDGE_CONFIDENCES:
        raise CtxError(f"未知 confidence: {confidence_clean}（只允许 {', '.join(KNOWLEDGE_CONFIDENCES)}）")
    topics = _normalize_topics(getattr(args, "topics", "") or "")
    visibility = str(getattr(args, "visibility", "shared") or "shared").strip().lower()
    if visibility not in KNOWLEDGE_VISIBILITIES:
        raise CtxError(f"未知 visibility: {visibility}（只允许 {', '.join(KNOWLEDGE_VISIBILITIES)}）")
    origin = str(getattr(args, "origin", "") or args.project).strip() or args.project
    needs_review = bool(getattr(args, "needs_review", False))
    if needs_review and args.status != "verified":
        raise CtxError("--needs-review 只能与 --status verified 连用")
    fm = {
        "id": kid,
        "title": title_clean,
        "kind": kind_clean,
        "status": args.status,
        "confidence": confidence_clean,
        "triggers": triggers,
        "source": sources,
        "created": today,
        "verified": today if args.status == "verified" else "",
        "origin": origin,
        "topics": topics,
        "visibility": visibility,
        "revision": 1,
    }
    if needs_review:
        fm["needs_review"] = True
        fm["review_requested_at"] = today
        note = str(getattr(args, "review_note", "") or "").strip()
        if note:
            fm["review_note"] = note[:800]
    text = "---\n" + yaml.safe_dump(fm, allow_unicode=True, sort_keys=False).rstrip() + "\n---\n\n" + body + "\n"
    dest = (kdir / ("inbox" if args.status == "candidate" else "entries")) / f"{kid}.md"
    if dest.exists():
        raise CtxError(f"目标文件已存在: {dest}")
    write_text(dest, text)

    if args.json:
        print(dumps({"ok": True, "id": kid, "status": args.status, "origin": origin,
                     "visibility": visibility, "topics": topics, "needs_review": needs_review,
                     "path": str(dest)}))
    else:
        print(f"remembered: {kid} [{args.status} / {args.kind}] -> {dest}")  # kind may be custom
        print("next: pctx recall %s <关键词>；候选条目请在确认/复验后移入 entries 并更新 status" % args.project)
    return 0


def _require_knowledge(pdir: Path, kid: str):
    rec = _find_knowledge(pdir, kid)
    if rec is None:
        raise CtxError(f"知识条目不存在: {kid}")
    return rec


def cmd_promote(hub: Hub, args) -> int:
    pdir, man = hub.load_project(args.project)
    rec = _require_knowledge(pdir, args.id)
    if rec["status"] == "verified":
        raise CtxError(f"已是 verified: {args.id}")
    if rec["status"] != "candidate":
        raise CtxError(f"只有 candidate 可以 promote（当前 {rec['status']}）: {args.id}")
    fm = dict(rec["frontmatter"])
    today = datetime.date.today().isoformat()
    fm["status"] = "verified"
    fm["verified"] = today
    fm["verified_by"] = getattr(args, "by", "user")
    fm.pop("needs_review", None)
    fm["reviewed_at"] = today
    commit = _git_head_of_project(man)
    if commit:
        fm["verified_commit"] = commit
    (pdir / "knowledge" / "entries").mkdir(parents=True, exist_ok=True)
    dest = pdir / "knowledge" / "entries" / f"{rec['id']}.md"
    if rec["path"] != dest and dest.exists():
        raise CtxError(f"目标已存在: {dest}")
    _write_knowledge(dest, fm, rec["body"])
    if rec["path"] != dest:
        rec["path"].unlink()
    if args.json:
        print(dumps({"ok": True, "id": rec["id"], "status": "verified", "verified_by": fm["verified_by"],
                     "verified_commit": commit, "path": str(dest)}))
    else:
        print(f"promoted: {rec['id']} candidate -> verified ({fm['verified_by']}) -> {dest}")
    return 0


def cmd_reject(hub: Hub, args) -> int:
    pdir, _ = hub.load_project(args.project)
    rec = _require_knowledge(pdir, args.id)
    if rec["sub"] != "inbox" or rec["status"] != "candidate":
        raise CtxError(f"只能 reject inbox 中的 candidate: {args.id}（当前 {rec['status']}）")
    rec["path"].unlink()
    stats = pdir / "knowledge" / "stats"
    stats.mkdir(parents=True, exist_ok=True)
    line = _dumps_json_line({
        "id": rec["id"], "title": rec["title"], "rejectedAt": datetime.datetime.now().isoformat(timespec="seconds"),
        "source": rec["source"],
    })
    with (stats / "rejected.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")
    if args.json:
        print(dumps({"ok": True, "id": rec["id"], "rejected": True}))
    else:
        print(f"rejected: {rec['id']} ({rec['title']})")
    return 0


def cmd_stale(hub: Hub, args) -> int:
    pdir, _ = hub.load_project(args.project)
    rec = _require_knowledge(pdir, args.id)
    if rec["status"] == "superseded":
        raise CtxError(f"已 superseded，无需标 stale: {args.id}")
    fm = dict(rec["frontmatter"])
    fm["status"] = "stale"
    fm["stale_at"] = datetime.date.today().isoformat()
    (pdir / "knowledge" / "entries").mkdir(parents=True, exist_ok=True)
    dest = pdir / "knowledge" / "entries" / f"{rec['id']}.md"
    _write_knowledge(dest, fm, rec["body"])
    if rec["path"] != dest:
        rec["path"].unlink()
    if args.json:
        print(dumps({"ok": True, "id": rec["id"], "status": "stale", "path": str(dest)}))
    else:
        print(f"stale: {rec['id']} -> {dest}")
    return 0


def cmd_merge(hub: Hub, args) -> int:
    pdir, _ = hub.load_project(args.project)
    target = _require_knowledge(pdir, args.target)
    source_ids = []
    for raw in args.sources:
        sid = str(raw).strip()
        if sid and sid not in source_ids:
            source_ids.append(sid)
    if target["id"] in source_ids:
        raise CtxError("merge target cannot also be a source")
    sources = [_require_knowledge(pdir, sid) for sid in source_ids]
    target_fm = dict(target["frontmatter"])
    body = target["body"]
    triggers = list(target["triggers"])
    sources_fm = list(target["source"])
    for src in sources:
        if src["id"] == target["id"]:
            continue
        body = body.rstrip() + f"\n\n--- 合并自 {src['id']}：{src['title']} ---\n\n" + src["body"].strip()
        for t in src["triggers"]:
            if t not in triggers:
                triggers.append(t)
        for s in src["source"]:
            if s not in sources_fm:
                sources_fm.append(s)
    target_fm["triggers"] = triggers
    target_fm["source"] = sources_fm
    _archive_knowledge_version(pdir, target)
    target_fm["revision"] = int(target_fm.get("revision") or 1) + 1
    target_fm["updated"] = datetime.date.today().isoformat()
    target_dir = pdir / "knowledge" / ("entries" if target["status"] != "candidate" else "inbox")
    target_dir.mkdir(parents=True, exist_ok=True)
    target_dest = target_dir / f"{target['id']}.md"
    _write_knowledge(target_dest, target_fm, body)
    if target["path"] != target_dest:
        target["path"].unlink()
    for src in sources:
        sfm = dict(src["frontmatter"])
        sfm["status"] = "superseded"
        sfm["superseded_by"] = target["id"]
        sfm["superseded_at"] = datetime.date.today().isoformat()
        (pdir / "knowledge" / "entries").mkdir(parents=True, exist_ok=True)
        sdest = pdir / "knowledge" / "entries" / f"{src['id']}.md"
        _write_knowledge(sdest, sfm, src["body"])
        if src["path"] != sdest:
            src["path"].unlink()
    if args.json:
        print(dumps({"ok": True, "target": target["id"], "merged": source_ids,
                     "triggers": triggers, "path": str(target_dest)}))
    else:
        print(f"merged {', '.join(source_ids)} -> {target['id']} ({target['status']})")
    return 0


def cmd_supersede(hub: Hub, args) -> int:
    pdir, _ = hub.load_project(args.project)
    rec = _require_knowledge(pdir, args.id)
    target = _require_knowledge(pdir, args.by)
    if target["id"] == rec["id"]:
        raise CtxError("不能把一个条目 supersede 到它自己")
    if target["status"] == "superseded":
        raise CtxError(f"target 已是 superseded: {target['id']}")
    fm = dict(rec["frontmatter"])
    fm["status"] = "superseded"
    fm["superseded_by"] = target["id"]
    fm["superseded_at"] = datetime.date.today().isoformat()
    if getattr(args, "reason", ""):
        fm["superseded_reason"] = str(args.reason).strip()[:800]
    entries_dir = pdir / "knowledge" / "entries"
    entries_dir.mkdir(parents=True, exist_ok=True)
    dest = entries_dir / f"{rec['id']}.md"
    _write_knowledge(dest, fm, rec["body"])
    if rec["path"] != dest:
        rec["path"].unlink()
    if args.json:
        print(dumps({"ok": True, "id": rec["id"], "status": "superseded", "superseded_by": target["id"], "path": str(dest)}))
    else:
        print(f"superseded: {rec['id']} -> {target['id']}")
    return 0


def cmd_link(hub: Hub, args) -> int:
    pdir, _ = hub.load_project(args.project)
    rec = _require_knowledge(pdir, args.id)
    fm = dict(rec["frontmatter"])
    related = list(rec["related"])
    conflicts = list(rec["conflict_with"])
    remove = bool(getattr(args, "remove", False))
    touched = False
    for other in (getattr(args, "related", None) or []):
        other = str(other).strip()
        if not other:
            continue
        if remove:
            if other in related:
                related.remove(other)
                touched = True
        elif other not in related:
            related.append(other)
            touched = True
    for other in (getattr(args, "conflict", None) or []):
        other = str(other).strip()
        if not other:
            continue
        if remove:
            if other in conflicts:
                conflicts.remove(other)
                touched = True
        elif other not in conflicts:
            conflicts.append(other)
            touched = True
    if related:
        fm["related"] = related
    else:
        fm.pop("related", None)
    if conflicts:
        fm["conflict_with"] = conflicts
        fm["needs_review"] = True
        if getattr(args, "note", ""):
            fm["review_note"] = str(args.note).strip()[:800]
    else:
        fm.pop("conflict_with", None)
    _write_knowledge(rec["path"], fm, rec["body"])
    if args.json:
        print(dumps({"ok": True, "id": rec["id"], "related": related, "conflict_with": conflicts,
                     "needs_review": bool(fm.get("needs_review")), "changed": touched}))
    else:
        print(f"linked: {rec['id']} related={len(related)} conflict_with={len(conflicts)}")
    return 0


def cmd_review(hub: Hub, args) -> int:
    pdir, _ = hub.load_project(args.project)
    rec = _require_knowledge(pdir, args.id)
    fm = dict(rec["frontmatter"])
    fm.pop("needs_review", None)
    fm.pop("conflict_with", None)
    fm["reviewed_at"] = datetime.date.today().isoformat()
    fm["reviewed_by"] = "user"
    if getattr(args, "note", ""):
        fm["review_note"] = str(args.note).strip()[:800]
    _write_knowledge(rec["path"], fm, rec["body"])
    if args.json:
        print(dumps({"ok": True, "id": rec["id"], "needs_review": False,
                     "reviewed_at": fm["reviewed_at"]}))
    else:
        print(f"reviewed: {rec['id']}")
    return 0


# --------------------------------------------------------------------------- sharing


def _sharing_file(hub: Hub) -> Path:
    return hub.root / "sharing.yaml"


def load_sharing(hub: Hub) -> dict:
    path = _sharing_file(hub)
    if not path.is_file():
        return {"schemaVersion": 1, "shares": []}
    raw = load_yaml(path)
    if not isinstance(raw, dict):
        raise CtxError("sharing.yaml 顶层必须是映射")
    seen = set()
    edges = []
    for item in raw.get("shares") or []:
        if isinstance(item, (list, tuple)) and len(item) == 2:
            a, b = str(item[0]).strip().lower(), str(item[1]).strip().lower()
        elif isinstance(item, dict):
            a, b = str(item.get("a") or item.get("from") or "").strip().lower(), str(item.get("b") or item.get("to") or "").strip().lower()
        else:
            raise CtxError("sharing.yaml: 每条关系必须是 [项目A, 项目B]")
        if not a or not b:
            raise CtxError("sharing.yaml: 共享关系包含空项目 id")
        if a == b:
            raise CtxError(f"sharing.yaml: 项目不能与自身共享: {a}")
        if not ID_RE.match(a) or not ID_RE.match(b):
            raise CtxError(f"sharing.yaml: 项目 id 不合法: [{a}, {b}]")
        key = tuple(sorted((a, b)))
        if key not in seen:
            seen.add(key)
            edges.append(list(key))
    return {"schemaVersion": int(raw.get("schemaVersion") or 1), "shares": edges}


def save_sharing(hub: Hub, shares: list) -> None:
    seen = set()
    edges = []
    for a, b in shares:
        key = tuple(sorted((str(a).strip().lower(), str(b).strip().lower())))
        if key[0] == key[1] or not all(ID_RE.match(x) for x in key):
            raise CtxError(f"共享关系不合法: {a} – {b}")
        if key not in seen:
            seen.add(key)
            edges.append(list(key))
    edges.sort()
    text = "# AgentHub 项目级共享关系（Hub 管理）。关系对称、不可传递，只按直接邻居生效。\n"
    text += yaml.safe_dump({"schemaVersion": 1, "shares": edges}, allow_unicode=True, sort_keys=False)
    write_text(_sharing_file(hub), text)


def peers_for(hub: Hub, project: str) -> list:
    try:
        data = load_sharing(hub)
    except CtxError:
        return []
    out = []
    for a, b in data["shares"]:
        if a == project and b not in out:
            out.append(b)
        elif b == project and a not in out:
            out.append(a)
    return out


def validate_sharing(hub: Hub) -> list:
    issues = []
    try:
        data = load_sharing(hub)
    except CtxError as exc:
        issues.append({"level": "error", "code": "sharing.yaml", "message": str(exc)})
        return issues
    known = {p.name for p, _ in hub.projects()}
    for a, b in data["shares"]:
        for x in (a, b):
            if x not in known:
                issues.append({"level": "warning", "code": "sharing.unknown", "message": f"sharing.yaml 引用了未登记项目: {x}"})
    return issues


def cmd_sharing(hub: Hub, args) -> int:
    data = load_sharing(hub)
    shares = [tuple(x) for x in data["shares"]]
    known = {p.name for p, _ in hub.projects()}
    changed = False
    for pair in (getattr(args, "link", None) or []):
        a, b = str(pair[0]).strip().lower(), str(pair[1]).strip().lower()
        if a == b:
            raise CtxError("项目不能与自身共享")
        for x in (a, b):
            if x not in known:
                raise CtxError(f"未知项目: {x}")
        key = tuple(sorted((a, b)))
        if key not in shares:
            shares.append(key)
            changed = True
    for pair in (getattr(args, "unlink", None) or []):
        a, b = str(pair[0]).strip().lower(), str(pair[1]).strip().lower()
        key = tuple(sorted((a, b)))
        if key in shares:
            shares.remove(key)
            changed = True
    if changed:
        save_sharing(hub, shares)
        data = load_sharing(hub)
        shares = [tuple(x) for x in data["shares"]]
    by_project = {}
    for a, b in shares:
        by_project.setdefault(a, []).append(b)
        by_project.setdefault(b, []).append(a)
    result = {
        "ok": True, "schemaVersion": data["schemaVersion"],
        "shares": [list(x) for x in shares],
        "byProject": {k: sorted(v) for k, v in sorted(by_project.items())},
        "issues": validate_sharing(hub),
    }
    if getattr(args, "project", None):
        pid = str(args.project).strip().lower()
        result["project"] = pid
        result["peers"] = sorted(by_project.get(pid, []))
    if args.json:
        print(dumps(result))
    else:
        print("共享关系（对称、不可传递，仅直接邻居）：")
        if not shares:
            print("  (尚未配置项目间共享关系)")
        for a, b in shares:
            print(f"  {a} – {b}")
        if getattr(args, "project", None):
            print(f"{args.project} 的共享邻居: {', '.join(result['peers']) or '(无)'}")
        for issue in result["issues"]:
            print(f"  [{issue['level']}] {issue['code']}: {issue['message']}")
    return 0


def cmd_migrate_knowledge(hub: Hub, args) -> int:
    pids = [args.project] if getattr(args, "project", None) else [p.name for p, _ in hub.projects()]
    changed = []
    scanned = 0
    for pid in pids:
        try:
            pdir, _ = hub.load_project(pid)
        except CtxError:
            raise
        for sub, f in _knowledge_files(pdir):
            rec = _knowledge_record(sub, f)
            if not rec:
                continue
            scanned += 1
            fm = dict(rec["frontmatter"])
            dirty = False
            if not str(fm.get("origin") or "").strip():
                fm["origin"] = pid
                dirty = True
            if fm.get("visibility") not in KNOWLEDGE_VISIBILITIES:
                fm["visibility"] = args.visibility
                dirty = True
            if "topics" not in fm:
                fm["topics"] = []
                dirty = True
            if not fm.get("revision"):
                fm["revision"] = 1
                dirty = True
            if not dirty:
                continue
            changed.append({"project": pid, "id": rec["id"]})
            if not args.dry_run:
                _archive_knowledge_version(pdir, rec)
                _write_knowledge(rec["path"], fm, rec["body"])
    result = {"ok": True, "dryRun": bool(args.dry_run), "scanned": scanned, "changed": changed}
    if args.json:
        print(dumps(result))
    else:
        verb = "would migrate" if args.dry_run else "migrated"
        print(f"{verb} {len(changed)} of {scanned} entries")
        for item in changed:
            print(f"  {item['project']}: {item['id']}")
    return 0


def _dumps_json_line(value) -> str:
    return json.dumps(value, ensure_ascii=False)


# --------------------------------------------------------------------------- new project


def detect_stack(root: Path) -> list:
    tags = []
    flags = set()
    saw_sln = False
    saw_csproj = False
    skip = {".git", ".hg", ".svn", "node_modules", "bin", "obj", "packages", "vendor",
            "dist", "build", ".vs", ".idea", "__pycache__", ".dsh", ".agents"}
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d.lower() not in skip]
        for f in fn:
            low = f.lower()
            if low.endswith(".sln"):
                saw_sln = True
            elif low.endswith(".csproj"):
                saw_csproj = True
            elif low == "package.json":
                flags.add("nodejs")
            elif low == "tsconfig.json":
                flags.add("typescript")
            elif low in ("pyproject.toml", "requirements.txt", "setup.py"):
                flags.add("python")
            elif low == "go.mod":
                flags.add("go")
            elif low == "cargo.toml":
                flags.add("rust")
            elif low == "pom.xml":
                flags.add("java-maven")
            elif low == "build.gradle":
                flags.add("java-gradle")
    if saw_sln or saw_csproj:
        tags += ["csharp", "dotnet"]
        if saw_csproj:
            try:
                for p in root.rglob("*.csproj"):
                    head = p.read_text(encoding="utf-8-sig", errors="replace")[:8000]
                    if "TargetFrameworkVersion>v4" in head or "TargetFramework>net4" in head:
                        tags.append("dotnet-framework")
                        break
            except Exception:
                pass
    for t in ("typescript", "nodejs", "python", "go", "rust", "java-maven", "java-gradle"):
        if t in flags:
            tags.append(t)
    out = []
    for t in tags:
        if t not in out:
            out.append(t)
    return out


def cmd_new(hub: Hub, args) -> int:
    pid = str(args.project).strip()
    if not ID_RE.match(pid):
        raise CtxError(f"项目 id 不合法（要求 [a-z0-9][a-z0-9-]*）: {pid!r}")
    root = Path(args.root).expanduser()
    if not root.is_dir():
        raise CtxError(f"--root 不存在或不是目录: {root}")
    root = root.resolve()
    pdir = hub.projects_dir / pid
    if pdir.exists():
        raise CtxError(f"项目包已存在，pctx new 不覆盖: {pdir}")
    tmpl = hub.templates_dir / "project"
    if not (tmpl / "project.yaml").is_file():
        raise CtxError(f"模板不存在: {tmpl}")

    adapters = [x.strip() for x in str(args.adapters).split(",") if x.strip()]
    for aid in adapters:
        if not (hub.adapters_dir / f"{aid}.yaml").is_file():
            raise CtxError(f"未知适配器: {aid}")
    if args.stack:
        stack = [x.strip() for x in str(args.stack).split(",") if x.strip()]
    else:
        stack = detect_stack(root)
    name = (args.name or root.name).strip()
    desc = (args.description or "待补：一句话说明这个项目。").strip()
    today = datetime.date.today().isoformat()

    repl = {
        "project_id": pid,
        "project_name": name,
        "project_name_yaml": json.dumps(name, ensure_ascii=False),
        "description": desc,
        "description_yaml": json.dumps(desc, ensure_ascii=False),
        "root": root.as_posix(),
        "root_yaml": json.dumps(root.as_posix(), ensure_ascii=False),
        "stack_text": ", ".join(stack) if stack else "（未识别）",
        "stack_yaml": json.dumps(stack, ensure_ascii=False),
        "adapters_yaml": json.dumps(adapters, ensure_ascii=False),
        "date": today,
        "hub_path": hub.root.as_posix(),
    }

    copied = 0
    for src in sorted(tmpl.rglob("*")):
        if not src.is_file():
            continue
        rel = src.relative_to(tmpl)
        parts = list(rel.parts)
        if len(parts) >= 2 and parts[0] == "skills" and parts[1] == "__context__":
            parts[1] = f"{pid}-context"
        dest = pdir.joinpath(*parts)
        txt = src.read_text(encoding="utf-8")
        for k, v in repl.items():
            txt = txt.replace("{{" + k + "}}", v)
        leftover = re.findall(r"\{\{[A-Za-z0-9_]+\}\}", txt)
        if leftover:
            raise CtxError(f"模板占位符未替换: {rel} {leftover}")
        write_text(dest, txt)
        copied += 1

    issues = validate_project(hub, pid)
    errors = [i for i in issues if i["level"] == "error"]
    actions = []
    if not args.no_render and not errors:
        try:
            actions = render_project(hub, pid, None)
        except CtxError as exc:
            issues.append({"level": "error", "code": "render", "message": str(exc)})
            errors.append(issues[-1])

    ok = not any(i["level"] == "error" for i in issues)
    if args.json:
        print(dumps({
            "ok": ok, "project": pid, "package": str(pdir), "root": str(root),
            "stack": stack, "adapters": adapters, "files": copied,
            "issues": issues, "actions": actions,
        }))
    else:
        print(f"created: {pdir} ({copied} files; stack={stack or '未识别'})")
        if issues:
            _print_issues(pid, issues)
        else:
            print("validate: OK")
        for a in actions:
            tail = f" -> {a['target']}" if "target" in a else ""
            print(f"{a['status']}: {a['kind']} {a['path']}{tail}")
        print("next: fill project.yaml commands/runtime/safety; then pctx validate <id>; edit card.md & entry skill; add docs/scenarios.")
        print(f"card: {pdir / 'card.md'}")
    return 0 if ok else 1


# --------------------------------------------------------------------------- cli


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="pctx",
        description="AgentHub 项目上下文 CLI (v0.6)：不调用 LLM、不访问网络；读命令只读，写命令显式说明。",
    )
    p.add_argument("--hub", help="Hub 根目录（默认 PCTX_HOME 或脚本所在 Hub）")
    p.add_argument("--json", action="store_true", help="以 JSON 输出（支持的命令见 specs/02-pctx-cli.md）")
    sub = p.add_subparsers(dest="command", metavar="<command>")

    sub.add_parser("capabilities", help="输出 pctx/Seed 的能力、契约版本与特征列表")
    sub.add_parser("list", help="列出 Hub 中的项目")
    s = sub.add_parser("show", help="显示项目清单（YAML）")
    s.add_argument("project")
    s = sub.add_parser("resolve", help="解析路径所属项目")
    s.add_argument("path", nargs="?")
    s = sub.add_parser("card", help="显示项目卡")
    s.add_argument("project")
    sub.add_parser("adapters", help="列出适配器定义")
    s = sub.add_parser("search", help="在项目包内搜索资料")
    s.add_argument("project")
    s.add_argument("query", nargs="+")
    s.add_argument("--max", type=int, default=80)
    s = sub.add_parser("validate", help="校验项目包结构")
    s.add_argument("project", nargs="?")
    s = sub.add_parser("doctor", help="校验结构 + 检查适配入口")
    s.add_argument("project", nargs="?")
    s = sub.add_parser("render", help="渲染适配入口（会写文件）")
    s.add_argument("project")
    s.add_argument("--adapter", action="append", help="只渲染指定的适配器 id（可多次）")
    s = sub.add_parser("new", help="从 templates/project 生成新项目包并渲染适配入口（P3）")
    s.add_argument("project", help="项目 id（[a-z0-9][a-z0-9-]*）")
    s.add_argument("--root", required=True, help="项目代码根目录（绝对路径）")
    s.add_argument("--name", help="项目显示名（默认用目录名）")
    s.add_argument("--description", help="一句话说明")
    s.add_argument("--stack", help="逗号分隔的技术栈标签（默认自动识别）")
    s.add_argument("--adapters", default="generic,dsh", help="逗号分隔的适配器 id（默认 generic,dsh）")
    s.add_argument("--no-render", action="store_true", help="只生成包，不写 AGENTS.md / skills 链接")
    s = sub.add_parser("remember", help="写入一条经验条目（默认 candidate → knowledge/inbox）")
    s.add_argument("project")
    s.add_argument("--title", required=True)
    s.add_argument("--kind", required=True, help="类别；建议 procedure/pitfall/decision/requirement/suspected-risk，也可自定义文本")
    s.add_argument("--triggers", default="", help="逗号分隔的触发词")
    s.add_argument("--status", choices=KNOWLEDGE_STATUSES, default="candidate")
    s.add_argument("--confidence", choices=KNOWLEDGE_CONFIDENCES, default="medium", help="置信等级（固定选项）")
    s.add_argument("--source", action="append", default=[], help="出处（可多次）：session:... / evidence:... / user")
    s.add_argument("--body", default="")
    s.add_argument("--body-file", default=None)
    s.add_argument("--id", default=None)
    s.add_argument("--topics", default="", help="逗号分隔的领域标签（如 pump,rf）")
    s.add_argument("--visibility", choices=KNOWLEDGE_VISIBILITIES, default="shared", help="shared=对共享邻居可见；private=仅本项目")
    s.add_argument("--origin", default=None, help="所属项目 id（默认当前项目）")
    s.add_argument("--allow-duplicate", action="store_true", help="跳过近似查重，强制写入")
    s.add_argument("--needs-review", action="store_true", help="配合 --status verified：AI 新建条目同时标 needs_review（知识整理生成主题总纲用）")
    s.add_argument("--review-note", default="", help="配合 --needs-review 的待复核说明")
    s = sub.add_parser("recall", help="按关键词召回经验条目（entries + inbox）")
    s.add_argument("project")
    s.add_argument("query", nargs="*")
    s.add_argument("--limit", type=int, default=8)
    s.add_argument("--status", choices=KNOWLEDGE_STATUSES, default=None)
    s.add_argument("--min-score", type=float, default=None, help="只返回匹配分数 >= 该值的条目")
    s.add_argument("--include-shared", action="store_true", help="同时召回 Hub 共享关系里直接邻居的 shared 条目（本项目优先）")
    s = sub.add_parser("get", help="读取单条知识（JSON 含完整 body/source/frontmatter 派生字段）")
    s.add_argument("project")
    s.add_argument("id")
    s = sub.add_parser("edit", help="编辑已有知识条目（保留 status；内容变化时归档旧版并递增 revision）")
    s.add_argument("project")
    s.add_argument("id")
    s.add_argument("--title")
    s.add_argument("--kind", help="类别；可自定义文本")
    s.add_argument("--confidence", choices=KNOWLEDGE_CONFIDENCES, help="置信等级（固定选项）")
    s.add_argument("--triggers", help="逗号分隔的标签/触发词")
    s.add_argument("--topics", help="逗号分隔的领域标签")
    s.add_argument("--visibility", choices=KNOWLEDGE_VISIBILITIES)
    s.add_argument("--body")
    s.add_argument("--body-file")
    s.add_argument("--source-add", action="append", default=[], help="追加上出来源（可多次）")
    s.add_argument("--by", choices=("user", "ai"), default="user", help="ai 修改 verified 条目会自动标 needs_review")
    s.add_argument("--reason", default="", help="修订 / 复核说明")
    s.add_argument("--reviewed", action="store_true", help="标记为已复核（清除 needs_review）")
    s = sub.add_parser("promote", help="candidate -> verified（inbox -> entries）")
    s.add_argument("project")
    s.add_argument("id")
    s.add_argument("--by", choices=("user", "test", "review"), default="user")
    s = sub.add_parser("reject", help="丢弃 inbox 中的 candidate（写 rejected.jsonl 审计）")
    s.add_argument("project")
    s.add_argument("id")
    s = sub.add_parser("stale", help="把条目标记为 stale")
    s.add_argument("project")
    s.add_argument("id")
    s = sub.add_parser("merge", help="把 source 条目合并进 target，source 标为 superseded")
    s.add_argument("project")
    s.add_argument("target")
    s.add_argument("sources", nargs="+")
    s = sub.add_parser("supersede", help="把条目软删除并指向取代它的条目")
    s.add_argument("project")
    s.add_argument("id")
    s.add_argument("--by", required=True, help="取代它的条目 id")
    s.add_argument("--reason", default="")
    s = sub.add_parser("link", help="建立 related / conflict 关联")
    s.add_argument("project")
    s.add_argument("id")
    s.add_argument("--related", action="append", default=[], help="相关条目 id（可多次）")
    s.add_argument("--conflict", action="append", default=[], help="与哪些条目冲突（进入待复核）")
    s.add_argument("--remove", action="store_true", help="移除关联")
    s.add_argument("--note", default="")
    s = sub.add_parser("review", help="清除 needs_review，标记已复核")
    s.add_argument("project")
    s.add_argument("id")
    s.add_argument("--note", default="")
    s = sub.add_parser("sharing", help="查看/修改 Hub 级项目共享关系（对称、不可传递）")
    s.add_argument("--project", default=None, help="只显示该项目的共享邻居")
    s.add_argument("--link", nargs=2, action="append", default=[], metavar=("A", "B"))
    s.add_argument("--unlink", nargs=2, action="append", default=[], metavar=("A", "B"))
    s = sub.add_parser("migrate-knowledge", help="为旧知识条目回填 origin/visibility/revision/topics 字段")
    s.add_argument("project", nargs="?")
    s.add_argument("--visibility", choices=KNOWLEDGE_VISIBILITIES, default="shared")
    s.add_argument("--dry-run", action="store_true")
    return p


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 0
    handlers = {
        "capabilities": cmd_capabilities,
        "list": cmd_list,
        "show": cmd_show,
        "resolve": cmd_resolve,
        "card": cmd_card,
        "adapters": cmd_adapters,
        "search": cmd_search,
        "validate": cmd_validate,
        "doctor": cmd_doctor,
        "render": cmd_render,
        "new": cmd_new,
        "remember": cmd_remember,
        "recall": cmd_recall,
        "get": cmd_get,
        "edit": cmd_edit,
        "promote": cmd_promote,
        "reject": cmd_reject,
        "stale": cmd_stale,
        "merge": cmd_merge,
        "supersede": cmd_supersede,
        "link": cmd_link,
        "review": cmd_review,
        "sharing": cmd_sharing,
        "migrate-knowledge": cmd_migrate_knowledge,
    }
    try:
        hub = Hub(find_hub(args.hub))
        return handlers[args.command](hub, args)
    except CtxError as exc:
        print(f"pctx: {exc}", file=sys.stderr)
        return 2
    except BrokenPipeError:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
