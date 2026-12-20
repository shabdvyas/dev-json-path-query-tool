# JSON Path Query Tool
# A JSONPath-lite engine: keys, indexes, wildcards, filters, descent.
import json
import re
from collections import Counter

TOKEN_RE = re.compile(r"""
    \.([A-Za-z_][\w-]*)          # .key
  | \['([^']+)'\]                # ['key']
  | \[(-?\d+)\]                  # [index]
  | \[\*\]                       # [*] wildcard
  | \.\.([A-Za-z_][\w-]*)        # ..key recursive
  | \[\?\(@\.([\w-]+)\s*(<=|>=|==|!=|<|>)\s*([^\]]+)\)\]  # filter
""", re.VERBOSE)

def tokenise(path):
    if not path.startswith("$"):
        raise ValueError("path must start with $")
    tokens, pos = [], 1
    while pos < len(path):
        match = TOKEN_RE.match(path, pos)
        if not match:
            raise ValueError(f"cannot parse path at: {path[pos:]}")
        pos = match.end()
        key, bracket_key, index, recursive, f_key, f_op, f_val = match.groups()
        if recursive:
            tokens.append(("recursive", recursive))
        elif key or bracket_key:
            tokens.append(("key", key or bracket_key))
        elif index is not None:
            tokens.append(("index", int(index)))
        elif f_key:
            tokens.append(("filter", (f_key, f_op, parse_literal(f_val))))
        else:
            tokens.append(("wildcard", None))
    return tokens

def parse_literal(text):
    text = text.strip().strip("'\"")
    for caster in (int, float):
        try:
            return caster(text)
        except ValueError:
            pass
    return {"true": True, "false": False}.get(text.lower(), text)

def compare(left, op, right):
    try:
        return {"<": left < right, ">": left > right, "<=": left <= right,
                ">=": left >= right, "==": left == right,
                "!=": left != right}[op]
    except TypeError:
        return False

def recursive_find(node, key, out):
    if isinstance(node, dict):
        for k, v in node.items():
            if k == key:
                out.append(v)
            recursive_find(v, key, out)
    elif isinstance(node, list):
        for item in node:
            recursive_find(item, key, out)

def query(document, path):
    current = [document]
    for kind, value in tokenise(path):
        nxt = []
        for node in current:
            if kind == "key" and isinstance(node, dict) and value in node:
                nxt.append(node[value])
            elif kind == "index" and isinstance(node, list):
                idx = value if value >= 0 else len(node) + value
                if 0 <= idx < len(node):
                    nxt.append(node[idx])
            elif kind == "wildcard":
                if isinstance(node, dict):
                    nxt.extend(node.values())
                elif isinstance(node, list):
                    nxt.extend(node)
            elif kind == "recursive":
                recursive_find(node, value, nxt)
            elif kind == "filter" and isinstance(node, list):
                f_key, f_op, f_val = value
                nxt.extend(item for item in node
                           if isinstance(item, dict)
                           and compare(item.get(f_key), f_op, f_val))
        current = nxt
    return current

def all_paths(node, prefix="$"):
    paths = [prefix]
    if isinstance(node, dict):
        for k, v in node.items():
            paths.extend(all_paths(v, f"{prefix}.{k}"))
    elif isinstance(node, list):
        for i, v in enumerate(node):
            paths.extend(all_paths(v, f"{prefix}[{i}]"))
    return paths

def type_stats(node, counter=None):
    counter = counter or Counter()
    counter[type(node).__name__] += 1
    if isinstance(node, dict):
        for v in node.values():
            type_stats(v, counter)
    elif isinstance(node, list):
        for v in node:
            type_stats(v, counter)
    return dict(counter)

DOC = {"store": {"name": "Shin Craft Motion",
                 "services": [
                     {"name": "Website", "price": 160},
                     {"name": "Reel Edit", "price": 199},
                     {"name": "Logo", "price": 99},
                     {"name": "App", "price": 499}]},
       "founder": {"name": "Shabd Vyas", "site": "shabdvyas.in"}}

def main():
    for path in ["$.store.name", "$.store.services[*].name",
                 "$.store.services[?(@.price<200)].name",
                 "$..name", "$.store.services[-1]"]:
        print(path, "->", query(DOC, path))
    print("\nPaths:", len(all_paths(DOC)))
    print("Types:", type_stats(DOC))
    print("JSON round-trip ok:", json.loads(json.dumps(DOC)) == DOC)

if __name__ == "__main__":
    main()
