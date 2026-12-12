import argparse
import json
import random
from pathlib import Path

from genesis.environment.actions import Action, sample
from genesis.environment.minecraft import Minecraft
from genesis.monitoring.preview import save_preview


def main():
    parser = argparse.ArgumentParser(description="Genesis 실시간 화면 및 무작위 조작 검사")
    parser.add_argument("--random", action="store_true", help="이동, 시점 및 클릭 입력 활성화")
    parser.add_argument("--client", action="store_true", help="실험용 월드 대신 일반 개발용 클라이언트 사용")
    parser.add_argument("--count", type=int, default=10)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    config = json.loads((root / "configs/default.json").read_text(encoding="utf8"))
    rng = random.Random(args.seed)
    folder = root / "logs"
    folder.mkdir(exist_ok=True)
    with Minecraft(config, root, lab=not args.client) as game:
        for step in range(args.count):
            action = sample(rng, config) if args.random else Action(ticks=config["action_ticks"])
            frame, stats = game.step(action)
            save_preview(folder / "latest.png", frame)
            print(step, action.values(), stats, flush=True)
            if stats.reward.dead:
                break


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("입력 중단")
