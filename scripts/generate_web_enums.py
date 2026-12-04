#!/usr/bin/env python3
"""Generate runtime TypeScript enums from upstream's flat enums-only proto file.

Avoids protobufjs-cli 1.1.3's JSDoc-dependent pbts output, which can contain only
a comment with newer tool installations. No upstream web UI behavior is changed.
"""
from pathlib import Path
import re

root = Path(__file__).resolve().parents[1]
source = root / "deps/gp2040/proto/enums.proto"
target = root / "deps/gp2040/www/src_gen/enums.ts"
text = re.sub(r"/\*.*?\*/|//[^\n]*", "", source.read_text(), flags=re.S)
output = ["// Generated from proto/enums.proto; do not edit.\n"]
enums = re.findall(r"\benum\s+(\w+)\s*\{([^{}]*)\}", text, re.S)
if len(enums) != len(re.findall(r"\benum\s+\w+", text)):
    raise SystemExit("Expected flat enum declarations; upstream schema has changed")
for name, body in enums:
    values = re.findall(r"^\s*(\w+)\s*=\s*(-?\d+)\s*;", body, re.M)
    if not values:
        raise SystemExit(f"Empty/unrecognized enum {name}")
    output.append(f"export enum {name} {{\n")
    output.extend(f"  {key} = {value},\n" for key, value in values)
    output.append("}\n\n")
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text("".join(output))
print(f"Generated {len(enums)} runtime enums in {target}")

