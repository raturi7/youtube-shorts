"""List the biggest Twitch streamers live right now, so you can pick 10,
check each one's clipping policy, and add them to config.yaml.

    TWITCH_CLIENT_ID=... TWITCH_CLIENT_SECRET=... python scripts/suggest_top_streamers.py --language en
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bot.sources.twitch import HELIX, helix_session  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--language", default=None, help="e.g. en, hi")
ap.add_argument("--top", type=int, default=10)
args = ap.parse_args()

s = helix_session()
params = {"first": 100}
if args.language:
    params["language"] = args.language
streams = s.get(f"{HELIX}/streams", params=params, timeout=30).json()["data"]

print(f"{'#':>2}  {'login':<22}{'viewers':>9}  game")
for i, st in enumerate(streams[:args.top], 1):
    print(f"{i:>2}  {st['user_login']:<22}{st['viewer_count']:>9,}  {st['game_name']}")
print("\nCheck each streamer's clipping rules before setting clip_permission: true.")
