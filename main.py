import argparse
import json
import logging
from pathlib import Path

from genesis.environment.connection import monitor
from genesis.monitoring.gpu import diagnose


def main():
    parser = argparse.ArgumentParser(description="Genesis 환경 진단")
    parser.add_argument("command", choices=["gpu", "probe"])
    parser.add_argument("--count", type=int, default=10)
    parser.add_argument("--allow-menu", action="store_true", help="월드 대기 응답도 통신 성공으로 처리")
    args = parser.parse_args()
    if args.command == "gpu":
        return diagnose()
    root = Path(__file__).resolve().parent
    config = json.loads((root / "configs/default.json").read_text(encoding="utf8"))
    if min(args.count, config["attempts"], config["timeout"], config["hz"]) <= 0:
        parser.error("횟수, 시간 및 주파수는 양수여야 합니다")
    (root / "logs").mkdir(exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s",
                        handlers=[logging.StreamHandler(),
                                  logging.FileHandler(root / "logs/probe.log", encoding="utf8")])
    ready = False
    for step, state in monitor(config, args.count):
        ready |= state is not None
        logging.info("스텝 %d %s", step, state or "싱글플레이 월드 대기")
    if not ready and not args.allow_menu:
        raise SystemExit("월드 상태를 수신하지 못했습니다")


if __name__ == "__main__":
    main()
