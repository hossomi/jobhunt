import argparse
import json
import os
import sys
import tomllib
from pathlib import Path


def render(template_path, template_config_dict, data_dict, locale_dict, output_path):
    import typst

    inputs = {
        "data": json.dumps(data_dict),
        "config": json.dumps(template_config_dict),
        "locale": json.dumps(locale_dict),
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    compiler = typst.Compiler(str(template_path), sys_inputs=inputs)

    try:
        output_path.write_bytes(compiler.compile())
    except typst.TypstError as e:
        print(e.diagnostic)
        raise

    # Reuses the cached compilation: PNG export returns one image or a list of them per page.
    images = compiler.compile(format="png", ppi=1)
    pages = len(images) if isinstance(images, list) else 1

    return {
        "pdf": str(output_path),
        "pages": pages,
    }


def merge_dicts(dicts):
    merged = {}
    for d in dicts:
        if not d:
            continue

        for key, value in d.items():
            if key not in merged:
                merged[key] = merge_dicts([value]) if isinstance(value, dict) else value
            elif isinstance(merged[key], dict) and isinstance(value, dict):
                merged[key] = merge_dicts([merged[key], value])
    return merged


def snake_to_camel(s) -> str:
    first, *rest = s.lower().split("_")
    return first + "".join(word.capitalize() for word in rest)


def parse_env(prefix):
    prefix = prefix.rstrip("_") + "__"
    prefix_len = len(prefix)
    env = {}

    for env_key, env_value in os.environ.items():
        if not env_key.startswith(prefix):
            continue

        keys = env_key[prefix_len:].split("__")
        current_dict = env
        for i, key in enumerate(keys[:-1], start=1):
            current_key = snake_to_camel(key)
            current_dict = current_dict.setdefault(current_key, {})
            if not isinstance(current_dict, dict):
                raise TypeError(
                    f"Cannot set {env_key}: {prefix}{'__'.join(keys[:i])} is already set"
                )

        last_key = snake_to_camel(keys[-1])
        if isinstance(current_dict.get(last_key), dict):
            raise TypeError(f"Cannot set {env_key}: it has children")

        current_dict[last_key] = env_value

    return env


def parse_toml(path):
    if not path.is_file():
        return {}
    with open(path, "rb") as f:
        data = tomllib.load(f)
    return data if isinstance(data, dict) else {}


def parse_yaml(path):
    if not path.is_file():
        return {}

    import typst

    text = Path(path).read_text(encoding="utf-8")
    return json.loads(
        typst.eval(
            b"",
            "yaml(bytes(sys.inputs.text))",
            sys_inputs={"text": text},
            format="json",
        )
    )


def parse_args(argv):
    parser = argparse.ArgumentParser(
        description="Render a resume in YAML format to PDF.",
        epilog="render.py --check <resume>: only check that YAML files parse.",
    )
    parser.add_argument(
        "template",
        help="Typst template to render. Path relative to workspace.",
    )
    parser.add_argument(
        "data",
        help="YAML resume file.",
    )
    parser.add_argument(
        "output",
        help="PDF resume output file.",
    )
    parser.add_argument(
        "--locale",
        default="en",
        help="Locale code: the locale strings file <workspace>/locales/<locale>.yaml. Default: en.",
    )
    parser.add_argument(
        "--workspace",
        default=".jobhunt",
        help="Workspace directory with templates/ and locales/. Default: .jobhunt.",
    )

    return parser.parse_args(argv)


def check_files(paths):
    for path in paths:
        parse_yaml(Path(path))


def main():
    # Windows consoles default to a legacy code page that cannot print all characters.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

    argv = sys.argv[1:]
    if "--check" in argv:
        print("Checking resume files...")
        check_files([arg for arg in argv if arg != "--check"])
        return 0

    args = parse_args(argv)
    workspace = Path(args.workspace)

    data = merge_dicts(
        [
            parse_env("RESUME"),
            parse_toml(Path("jobhunt.local.toml")).get("resume"),
            parse_toml(Path("jobhunt.toml")).get("resume"),
            parse_yaml(Path(args.data)),
        ]
    )

    template_path = Path(workspace / "templates" / args.template)
    template_config = merge_dicts(
        [
            parse_env("TEMPLATE"),
            parse_toml(Path("jobhunt.local.toml")).get("template"),
            parse_toml(Path("jobhunt.toml")).get("template"),
        ]
    )

    locale = parse_yaml(Path(workspace / "locales" / f"{args.locale}.yaml"))

    report = render(template_path, template_config, data, locale, Path(args.output))

    print(json.dumps(report, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
