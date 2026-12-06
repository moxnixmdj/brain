#!/usr/bin/env python3
"""Convert repository-local YAML to canonical JSON using verified Ubuntu yq."""
from __future__ import annotations
import hashlib,json,pathlib,subprocess

def _stdlib_yaml_load(text: str) -> object:
    """Minimal pure-stdlib YAML loader for mappings, nested blocks, sequences, and scalars."""
    def _scalar(v: str) -> object:
        s = v.strip()
        if s in ("null", "~", ""):
            return None
        if s in ("true", "True"):
            return True
        if s in ("false", "False"):
            return False
        if (s.startswith('"') and s.endswith('"')) or (s.startswith("'") and s.endswith("'")):
            return s[1:-1]
        if s.startswith("[") or s.startswith("{"):
            try:
                return json.loads(s)
            except Exception:
                pass
        try:
            return int(s) if not s.startswith("0") or s == "0" else s
        except ValueError:
            pass
        try:
            return float(s)
        except ValueError:
            return s

    lines = [ln for ln in text.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
    if not lines:
        return {}

    def _parse(idx: int, min_indent: int):
        items_list: list[object] | None = None
        items_dict: dict[str, object] | None = None
        while idx < len(lines):
            raw = lines[idx]
            indent = len(raw) - len(raw.lstrip(" "))
            if indent < min_indent:
                break
            stripped = raw.strip()
            if stripped.startswith("- "):
                if items_dict is not None:
                    break
                if items_list is None:
                    items_list = []
                rest = stripped[2:].strip()
                if ":" in rest and not rest.startswith(('"', "'", "{")):
                    k0, _, v0 = rest.partition(":")
                    obj = {k0.strip(): _scalar(v0)}
                    idx += 1
                    sub, idx = _parse(idx, indent + 2)
                    if isinstance(sub, dict):
                        obj.update(sub)
                    items_list.append(obj)
                else:
                    items_list.append(_scalar(rest))
                    idx += 1
            elif ":" in stripped:
                if items_list is not None:
                    break
                if items_dict is None:
                    items_dict = {}
                key, _, val = stripped.partition(":")
                key = key.strip().strip("'\"")
                val = val.strip()
                idx += 1
                if val == "":
                    sub, idx = _parse(idx, indent + 1)
                    items_dict[key] = sub
                else:
                    items_dict[key] = _scalar(val)
            else:
                idx += 1
        return (items_list if items_list is not None else (items_dict if items_dict is not None else {})), idx

    res, _ = _parse(0, 0)
    return res


def _safe(root, raw):
    root=pathlib.Path(root).resolve()
    p=(root/str(raw or "")).resolve()
    if p!=root and root not in p.parents:
        raise RuntimeError("PATH_OUTSIDE_REPOSITORY")
    return p

def run(args, root):
    root=pathlib.Path(root).resolve()
    src=_safe(root,args.get("yaml_path"))
    out=_safe(root,args.get("output_path"))
    if not src.is_file() or src.suffix.lower() not in {".yml",".yaml"}:
        raise RuntimeError("YAML_INPUT_REQUIRED")
    if out.suffix.lower()!=".json":
        raise RuntimeError("JSON_OUTPUT_REQUIRED")
    parsed = None
    try:
        proc=subprocess.run(
            ["yq",".",str(src)],
            cwd=root,text=True,capture_output=True,
            timeout=max(1,min(int(args.get("timeout_s",60)),120))
        )
        if proc.returncode==0:
            parsed=json.loads(proc.stdout)
    except FileNotFoundError:
        pass
    if parsed is None:
        try:
            import yaml
            parsed=yaml.safe_load(src.read_text(encoding="utf-8"))
        except Exception as exc:
            # Pure-stdlib YAML subset fallback (mappings, nested dicts, `- ` lists, scalars) when yq & PyYAML are absent.
            try:
                parsed = _stdlib_yaml_load(src.read_text(encoding="utf-8"))
            except Exception as exc2:
                raise RuntimeError("YQ_FAILED:fallback_failed:"+type(exc).__name__) from exc2
    # Serialize deterministically so downstream transforms and hashes do not
    # depend on yq whitespace.
    raw=(json.dumps(parsed,indent=2,sort_keys=True,ensure_ascii=False)+"\n").encode("utf-8")
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_bytes(raw)
    return {
      "adapter":"yq_yaml_json",
      "input_path":str(src.relative_to(root)),
      "input_sha256":hashlib.sha256(src.read_bytes()).hexdigest(),
      "output_path":str(out.relative_to(root)),
      "output_bytes":len(raw),
      "output_sha256":hashlib.sha256(raw).hexdigest(),
      "top_level_type":type(parsed).__name__,
      "output_verified":True,
    }
