"""CLI entrypoint for skydive-agent (`serve` | `smoke`)."""
from __future__ import annotations

import argparse
import asyncio
import io
import json
import uvicorn
from PIL import Image, ImageDraw

from .agent.runtime import SkyDiveRuntime
from .api.server import create_app
from .config import load_config


def _make_synthetic_screen(label: str = "Desktop Ready") -> bytes:
    im = Image.new("RGB", (896, 560), (245, 247, 250))
    draw = ImageDraw.Draw(im)
    draw.rectangle([20, 20, 876, 80], fill=(35, 42, 56))
    draw.text((40, 42), f"Skydive-Agent Test Screen: {label}", fill=(255, 255, 255))
    draw.rectangle([60, 140, 420, 210], outline=(40, 120, 240), width=3, fill=(255, 255, 255))
    draw.text((80, 165), "Search Box (x=240, y=175)", fill=(30, 30, 30))
    draw.rectangle([450, 140, 620, 210], fill=(40, 120, 240))
    draw.text((495, 165), "Search Button", fill=(255, 255, 255))
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=70)
    return buf.getvalue()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="skydive-agent", description="Skydive-Agent 7x24 local streaming agent")
    sub = parser.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("serve", help="Start the 7x24 HTTP + WebSocket server")
    s.add_argument("--config", default="config.toml")
    s.add_argument("--host")
    s.add_argument("--port", type=int)
    s.add_argument("--dialect", choices=["qwen4", "deepseek"])
    s.add_argument("--llm-base-url")
    s.add_argument("--model")
    s.add_argument("--dry-run", action="store_true", help="Force dry-run executor")
    s.add_argument("--live", action="store_true", help="Force real macOS executor")

    sm = sub.add_parser("smoke", help="Run a live end-to-end smoke test against the configured OpenAI-compatible Vision LLM server")
    sm.add_argument("--config", default="config.toml")
    sm.add_argument("--text", default="Click the Search Box and type hello world")
    sm.add_argument("--max-steps", type=int, default=2)

    args = parser.parse_args(argv)

    if args.cmd == "serve":
        from pathlib import Path

        cfg_arg = args.config if (args.config != "config.toml" or Path(args.config).is_file()) else None
        cfg = load_config(cfg_arg)
        if args.host:
            cfg.server.host = args.host
        if args.port:
            cfg.server.port = args.port
        if args.dialect:
            cfg.llm.dialect = args.dialect
        if args.llm_base_url:
            cfg.llm.base_url = args.llm_base_url.rstrip("/")
        if args.model:
            cfg.llm.model = args.model
        if args.dry_run:
            cfg.agent.dry_run = True
        elif args.live:
            cfg.agent.dry_run = False
        uvicorn.run(create_app(cfg), host=cfg.server.host, port=cfg.server.port)
        return

    if args.cmd == "smoke":
        cfg = load_config(args.config)
        cfg.agent.max_steps_per_task = args.max_steps
        cfg.agent.dry_run = True
        cfg.agent.auto_capture_screen = False

        async def _smoke() -> None:
            rt = SkyDiveRuntime(cfg)
            rt.update_frame(_make_synthetic_screen("Initial"), 896, 560, label="initial")
            rt.on_event(lambda ev: print(f"[{ev.type}] {json.dumps(ev.data, ensure_ascii=False)}", flush=True))
            res = await rt.submit_text(args.text, wait=True)
            print("\n=== SMOKE SUMMARY ===")
            print(json.dumps(res, ensure_ascii=False, indent=2))
            await rt.aclose()

        asyncio.run(_smoke())


if __name__ == "__main__":
    main()
