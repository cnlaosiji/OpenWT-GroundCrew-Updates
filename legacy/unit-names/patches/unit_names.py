"""Patch a single broken CSV record in an installed OpenWT 1.0.1 language archive."""
import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile

BASE = "5c1fc2fbac67076fd79f5d9a722e125be7ff7da18f7c1eff513519769f30a752"
UPSTREAM_FIXED = "be15ffaacb9e57b61870bb11f876b73ed8015ff2848d4ecd6d28c41c53dd7d39"
FIXED_BUILD = "2.63.0.32-9501ac2dfa2269b3"
LEGACY_BUILDS = {"2.63.0.32-187c05985299eb5c", "2.63.0.32-550262407c1d96ad"}
MEMBER = b"lang/units.csv"
NAME = "lang.vromfs.bin"
START = b'"cn_ztz_99b_2";'
NEXT = b'"cn_ztz_99a_shop";'
CLOSE = b'";;'
REPO = Path(__file__).resolve().parents[1]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def repair(data):
    """Preserve the exact bytes of valid records, including quoted line breaks."""
    lines = data.split(b"\r\n")
    matches = [n for n, line in enumerate(lines) if line.startswith(START)]
    require(len(matches) == 1, "Expected exactly one ZTZ99B type record")
    n = matches[0]
    require(n+1 < len(lines) and lines[n+1].startswith(NEXT), "Unexpected row order")
    if lines[n].endswith(CLOSE):
        return data
    require(lines[n].count(b'"') % 2 == 1, "Unexpected quoting")
    lines[n] += CLOSE
    return b"\r\n".join(lines)


def inspect_csv(data):
    reader = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), delimiter=";", strict=True)
    header = next(reader)
    require(len(header) == 24 and header[10] == "<Chinese>", "Unexpected CSV header")
    rows = 0
    names = {}
    for row in reader:
        require(len(row) == len(header), f"Column mismatch near line {reader.line_num}")
        rows += 1
        if row[0].endswith("_shop"):
            names[row[0][:-5]] = row[10].replace("\u200b", "")
    examples = ("cn_ztz_99b", "cn_ztz_99a", "cn_qn506", "cn_al_khalid_1", "cn_mbt2000_sm",
                "cn_pgz_625_fb10", "cn_fk_2000", "jp_m42_duster", "jp_type_5_chi_ri",
                "jp_m24_chaffee", "jp_type_90b_sm", "jp_st_a1", "jp_st_a2")
    require(rows == 16374 and len(names) >= 3600, "Missing records")
    require(all(names.get(k) and names[k] != k for k in examples), "Missing display name")
    return dict(records=rows, columns=len(header), shopKeys=len(names),
                examples={k: names[k] for k in examples})


def atomic(path, data, expected=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    try:
        require(sha(tmp.read_bytes()) == sha(data), "Staging verification failed")
        if expected is None:
            # Windows rename refuses to overwrite an existing backup.
            tmp.rename(path)
        else:
            require(sha(path.read_bytes()) == expected, "Archive changed during operation")
            os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def run(root, action):
    target = root/"client"/NAME
    require(target.resolve() == target and target.stat().st_nlink == 1, "Unexpected link")
    build = json.loads((root/"manifests/client.json").read_bytes())
    require(build["clientBuild"] == "2.63.0.32", "此客户端未验证，停止写入。")
    if build["openwtVersion"] == "1.0.2":
        require(build.get("buildId") == FIXED_BUILD, "此 1.0.2 构建未验证，禁止安装或恢复旧语言包。")
        receipt = json.loads((root/"manifests/published.json").read_bytes())
        digest = sha(target.read_bytes())
        require(receipt.get("buildId") == FIXED_BUILD and
                receipt["core"][NAME] == digest == UPSTREAM_FIXED,
                "新版语言包或发行凭据不匹配，请修复本体。禁止用 1.0.1 语言包替换。")
        require(action != "rollback", "此版本已内置修复，不能回退单个语言包。请用升级工具整体恢复。")
        print(json.dumps(dict(action=action, before=digest, after=digest, buildId=FIXED_BUILD,
                              installed=False, retired=True, builtIn=True, changed=False,
                              message="OpenWT 1.0.2 已内置载具名称修复，旧补丁已退役，无需安装。"),
                         ensure_ascii=False, indent=2))
        return
    require(build["openwtVersion"] == "1.0.1" and build.get("buildId") in LEGACY_BUILDS,
            "未知构建，已阻止安装或恢复旧语言包。")
    backup = REPO/".local"/"original"/BASE/NAME
    raw = target.read_bytes()
    before = sha(raw)
    original = raw if before == BASE else backup.read_bytes()
    require(sha(original) == BASE, "Unrecognized backup")
    sys.path[:0] = [str(root/"tools"), str(root/"backend"), str(root)]
    import mod_native_builder as builder
    vrom = builder.vrom

    def parse(blob):
        a = vrom.parse_archive_bytes(blob)
        require(not a.warnings and not vrom.checksum_problems(a), "Invalid VROMFS")
        return a, builder.members(a)

    archive, table = parse(original)
    old = table[MEMBER]
    fixed = repair(old)
    require(len(fixed) == len(old)+3 and repair(fixed) == fixed, "Incorrect edit")
    report = inspect_csv(fixed)
    table[MEMBER] = fixed
    with tempfile.TemporaryDirectory() as td:
        out = Path(td)/NAME
        builder.repack(archive, table, out)
        patched = out.read_bytes()
    rebuilt, check = parse(patched)
    require(check == table and len(table) == 58, "Archive members changed")
    for attr in ("magic", "platform", "pack_type", "version", "ext_flags", "ext_extra", "extra"):
        require(getattr(archive.outer, attr) == getattr(rebuilt.outer, attr), "Header changed")
    require(raw == original or raw == patched, "Other modifications detected. Refusing overwrite.")
    desired = original if action == "rollback" else patched
    if action == "deploy" and not backup.exists():
        atomic(backup, original)
    if action in ("deploy", "rollback") and raw != desired:
        require(sha(backup.read_bytes()) == BASE, "Backup mismatch")
        require(not (root/".wop-launcher/standalone/pending.json").exists(), "请先完成新版启动器的恢复流程。")
        for item in ("offline263-active.request", "mod-mount-live", "release-263.lock", "update-txn", "standalone-patch-txn"):
            require(not (root/"work"/item).exists(), "Game or upgrade in progress")
        atomic(target, desired, before)
    live = target.read_bytes()
    if action != "check":
        require(live == desired, "Installed file verification failed")
    report.update(action=action, before=before, after=sha(live), original=BASE,
                  patched=sha(patched), installed=live == patched, unchangedMembers=len(table)-1)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if action == "verify":
        require(live == patched, "Patch not installed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("check","deploy","verify","rollback"))
    parser.add_argument("game", type=Path)
    args = parser.parse_args()
    run(args.game.resolve(), args.action)
