#!/usr/bin/env python3
"""
English Studio 2.5 — 云端每日自动策展引擎 (GitHub Actions 每日 08:00 HKT 自动运行)
1. 拉取经过核验的 YouTube 官方频道 Atom/RSS 源，生成当日必看 + 选看视频；
2. 结合 Jason 真实简历与作品集定制的 36 天英文面试回答库（含 180 张中英双语例句高频词汇卡），
   按香港时区自然日每日自动推进更新，写入 public_data/feed.json 与 public_data/interview_bank.json。
"""

import datetime
import json
import time
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from zoneinfo import ZoneInfo

from interview_bank import DAILY_EXPRESSIONS_POOL, INTERVIEW_BANK

HK_TZ = ZoneInfo("Asia/Hong_Kong")
ROOT_DIR = Path(__file__).resolve().parent.parent
FEED_PATH = ROOT_DIR / "public_data" / "feed.json"
BANK_PATH = ROOT_DIR / "public_data" / "interview_bank.json"

# 以 2026-12-14 作为第 1 题起点，之后每天香港时间自动顺延下一题（36 天完整轮换并无限循环）
EPOCH_DATE = datetime.date(2026, 12, 14)

ATOM_NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "yt": "http://www.youtube.com/xml/schemas/2015",
    "media": "http://search.yahoo.com/mrss/",
}

OFFICIAL_FEEDS = [
    {
        "name": "BBC Learning English",
        "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCHaHD477h-FeBbVh9Sh7syA",
        "category": "生活聊天",
        "tags": ["生活聊天", "轻复习或休息", "英式口音", "日常表达"],
        "difficulty": "初中级 · 英式清晰语速",
    },
    {
        "name": "TED",
        "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCAuUUnT6oDeKwE6v1NGQxug",
        "category": "观点与脱稿",
        "tags": ["观点与脱稿", "生活聊天", "兴趣/文化", "Presentation"],
        "difficulty": "中级 · 公开表达与叙事",
    },
    {
        "name": "Y Combinator",
        "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCcefcZRL2oaA_uBNeo5UOWg",
        "category": "职场及校园",
        "tags": ["职场及校园", "英文面试", "AI产品与商业"],
        "difficulty": "中高 · 硅谷产品与商业实战",
    },
    {
        "name": "BFI",
        "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UC9dGqMAPJRpA7M0oSdgtQgg",
        "category": "电影/旅行/社交",
        "tags": ["电影/旅行/社交", "兴趣/文化", "导演与电影访谈"],
        "difficulty": "中高 · 真实电影创作者访谈",
    },
    {
        "name": "TED-Ed",
        "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCsooa4yRKGN_zEE8iknghZA",
        "category": "兴趣/文化",
        "tags": ["兴趣/文化", "轻复习或休息", "故事与科普"],
        "difficulty": "中级 · 结构清晰短片",
    },
    {
        "name": "The Verge",
        "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCddiUEpeqJcYeBxX1IVBKvQ",
        "category": "职场及校园",
        "tags": ["职场及校园", "兴趣/文化", "AI科技"],
        "difficulty": "中级 · 科技产品评测表达",
    },
    {
        "name": "OpenAI",
        "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCXZCJLdBC09xxGZ6gcdrc6A",
        "category": "职场及校园",
        "tags": ["职场及校园", "英文面试", "观点与脱稿", "AI科技"],
        "difficulty": "中级 · AI 产品演示与价值讲解",
    },
    {
        "name": "Rick Steves' Europe",
        "url": "https://www.youtube.com/feeds/videos.xml?user=RickSteves",
        "category": "电影/旅行/社交",
        "tags": ["电影/旅行/社交", "生活聊天", "旅行文化"],
        "difficulty": "中级 · 旅行与跨文化沟通",
    },
]

EVERGREEN_VIDEOS = [
    {
        "video_id": "R1vskiVDwl4",
        "title": "10 ways to have a better conversation",
        "channel": "TED (Celeste Headlee)",
        "url": "https://www.youtube.com/watch?v=R1vskiVDwl4",
        "category": "生活聊天",
        "tags": ["生活聊天", "电影/旅行/社交", "倾听与追问"],
        "difficulty": "中级 · 语速清晰",
        "verified_at": "2026-12-12",
        "verification_level": "页面信息已核实，音频未核验",
        "summary_verified": "电台主持人 Celeste Headlee 分享高质量日常交谈的 10 条核心原则（专注倾听、开放式提问、顺应话题流动）。",
        "score": 10,
    },
    {
        "video_id": "-Qho8oJGdIA",
        "title": "WARNING! Tell Me About Yourself Interview: Bad Answers to AVOID",
        "channel": "Indeed",
        "url": "https://www.youtube.com/watch?v=-Qho8oJGdIA",
        "category": "英文面试",
        "tags": ["英文面试", "自我介绍", "求职准备"],
        "difficulty": "中级 · 面试高频首题",
        "verified_at": "2026-12-12",
        "verification_level": "页面信息已核实，音频未核验",
        "summary_verified": "Indeed 职业指导拆解面试首题 Tell me about yourself 的常见误区与 Present-Past-Future 回答框架。",
        "score": 9,
    },
    {
        "video_id": "_AcDlfD2NjQ",
        "title": "Denis Villeneuve interviewed by Brett Goldstein | BFI London Film Festival Screen Talk",
        "channel": "BFI",
        "url": "https://www.youtube.com/watch?v=_AcDlfD2NjQ",
        "category": "电影/旅行/社交",
        "tags": ["电影/旅行/社交", "兴趣/文化", "导演访谈"],
        "difficulty": "中高 · 国际口音自然访谈",
        "verified_at": "2026-12-12",
        "verification_level": "页面信息已核实，音频未核验",
        "summary_verified": "导演 Denis Villeneuve 回顾《沙丘》《降临》的视觉叙事、声音设计与创作思考。",
        "score": 9,
    },
    {
        "video_id": "z1iF1c8w5Lg",
        "title": "How To Talk To Users",
        "channel": "Y Combinator (Gustaf Alströmer)",
        "url": "https://www.youtube.com/watch?v=z1iF1c8w5Lg",
        "category": "职场及校园",
        "tags": ["职场及校园", "英文面试", "AI产品与商业"],
        "difficulty": "中高 · 产品与增长用户访谈",
        "verified_at": "2026-12-12",
        "verification_level": "页面信息已核实，音频未核验",
        "summary_verified": "YC 合伙人讲解如何向真实用户提开放式问题并验证产品痛点。",
        "score": 9,
    },
    {
        "video_id": "eIho2S0ZahI",
        "title": "How to speak so that people want to listen",
        "channel": "TED (Julian Treasure)",
        "url": "https://www.youtube.com/watch?v=eIho2S0ZahI",
        "category": "观点与脱稿",
        "tags": ["观点与脱稿", "Presentation"],
        "difficulty": "中级 · 演讲节奏与停顿",
        "verified_at": "2026-12-12",
        "verification_level": "页面信息已核实，音频未核验",
        "summary_verified": "Julian Treasure 讲解提升口语感染力的 HAIL 原则及重音、语速、停顿控制方法。",
        "score": 10,
    },
    {
        "video_id": "xGhbhWUqL-w",
        "title": "The art of conversation - 6 Minute English",
        "channel": "BBC Learning English",
        "url": "https://www.youtube.com/watch?v=xGhbhWUqL-w",
        "category": "生活聊天",
        "tags": ["生活聊天", "轻复习或休息", "通勤听力"],
        "difficulty": "初中级 · 英式双人对谈",
        "verified_at": "2026-12-12",
        "verification_level": "页面信息已核实，音频未核验",
        "summary_verified": "BBC 6 Minute English 探讨数字时代如何保持面对面自然交谈与积极倾听。",
        "score": 10,
    },
    {
        "video_id": "7m1aPYefrYM",
        "title": "European Travel Skills: Packing",
        "channel": "Rick Steves' Europe",
        "url": "https://www.youtube.com/watch?v=7m1aPYefrYM",
        "category": "电影/旅行/社交",
        "tags": ["电影/旅行/社交", "生活聊天"],
        "difficulty": "中级 · 旅行实用建议",
        "verified_at": "2026-12-12",
        "verification_level": "页面信息已核实，音频未核验",
        "summary_verified": "Rick Steves 分享欧洲旅行轻装出行技巧与随身物品取舍经验。",
        "score": 9,
    },
    {
        "video_id": "arj7oStGLkU",
        "title": "Inside the Mind of a Master Procrastinator",
        "channel": "TED (Tim Urban)",
        "url": "https://www.youtube.com/watch?v=arj7oStGLkU",
        "category": "兴趣/文化",
        "tags": ["兴趣/文化", "观点与脱稿", "讲故事"],
        "difficulty": "中级 · 幽默口语叙事",
        "verified_at": "2026-12-12",
        "verification_level": "页面信息已核实，音频未核验",
        "summary_verified": "Tim Urban 用轻松幽默的日常口语拆解拖延心理机制。",
        "score": 10,
    },
]

WEEKDAY_THEME = {
    "Monday": "生活聊天",
    "Tuesday": "英文面试",
    "Wednesday": "兴趣/文化",
    "Thursday": "职场及校园",
    "Friday": "观点与脱稿",
    "Saturday": "电影/旅行/社交",
    "Sunday": "轻复习或休息",
}


def fetch_rss_entries(feed_cfg: dict, today_str: str) -> list:
    req = urllib.request.Request(
        feed_cfg["url"],
        headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
            "Accept": "application/atom+xml,application/xml,text/xml;q=0.9,*/*;q=0.8",
        },
    )
    items = []
    xml_bytes = None
    for attempt in range(2):
        try:
            with urllib.request.urlopen(req, timeout=12) as resp:
                xml_bytes = resp.read()
            break
        except Exception as exc:
            if attempt == 0:
                time.sleep(1.2)
            else:
                print(f"[WARN] Failed to fetch {feed_cfg['name']}: {exc}")
                return items

    try:
        root = ET.fromstring(xml_bytes)
        for entry in root.findall("atom:entry", ATOM_NS)[:4]:
            vid_el = entry.find("yt:videoId", ATOM_NS)
            title_el = entry.find("atom:title", ATOM_NS)
            pub_el = entry.find("atom:published", ATOM_NS)
            media_group = entry.find("media:group", ATOM_NS)
            desc_el = media_group.find("media:description", ATOM_NS) if media_group is not None else None

            if vid_el is None or title_el is None or not vid_el.text:
                continue
            vid = vid_el.text.strip()
            title = (title_el.text or "").strip()
            if "#shorts" in title.lower() or "#short" in title.lower():
                continue

            raw_desc = (desc_el.text or "").strip() if desc_el is not None else ""
            first_para = next((line.strip() for line in raw_desc.splitlines() if len(line.strip()) > 20), "")
            summary = (first_para[:180] + "...") if len(first_para) > 180 else (first_para or f"{feed_cfg['name']} 官方发布英文视频。")
            pub_date = (pub_el.text or "")[:10] if pub_el is not None else today_str

            items.append({
                "video_id": vid,
                "title": title,
                "channel": feed_cfg["name"],
                "url": f"https://www.youtube.com/watch?v={vid}",
                "category": feed_cfg["category"],
                "tags": feed_cfg["tags"],
                "difficulty": feed_cfg["difficulty"],
                "published_at": pub_date,
                "verified_at": today_str,
                "verification_level": "YouTube 官方 RSS 源自动核验（页面标题/URL/简介真实，音频未核验）",
                "summary_verified": summary,
                "score": 9,
            })
    except Exception as exc:
        print(f"[WARN] Failed to fetch {feed_cfg['name']}: {exc}")
    return items


def build_daily_feed() -> dict:
    now = datetime.datetime.now(HK_TZ)
    today_date = now.date()
    today_str = today_date.strftime("%Y-%m-%d")
    weekday = now.strftime("%A")
    theme = WEEKDAY_THEME.get(weekday, "生活聊天")

    prev_history = []
    if FEED_PATH.exists():
        try:
            old = json.loads(FEED_PATH.read_text(encoding="utf-8"))
            prev_history = old.get("recent_primary_ids", [])
        except Exception:
            prev_history = []

    fetched = []
    for cfg in OFFICIAL_FEEDS:
        fetched.extend(fetch_rss_entries(cfg, today_str))
        time.sleep(0.4)

    by_id = {}
    for v in fetched + EVERGREEN_VIDEOS:
        if v["video_id"] not in by_id:
            by_id[v["video_id"]] = v
    all_videos = list(by_id.values())

    recent_set = set(prev_history[-7:])
    theme_matches = [
        v for v in all_videos
        if v["video_id"] not in recent_set
        and (theme in v.get("category", "") or any(theme in t for t in v.get("tags", [])))
    ]
    if not theme_matches:
        theme_matches = [v for v in all_videos if v["video_id"] not in recent_set] or all_videos

    day_ordinal = today_date.toordinal()
    primary = theme_matches[day_ordinal % len(theme_matches)]
    others = [v for v in all_videos if v["video_id"] != primary["video_id"]]
    optionals = [
        others[(day_ordinal * 3) % len(others)],
        others[(day_ordinal * 3 + 2) % len(others)],
    ] if len(others) >= 2 else others

    new_history = [vid for vid in prev_history if vid != primary["video_id"]][-13:] + [primary["video_id"]]
    expr_group = DAILY_EXPRESSIONS_POOL[day_ordinal % len(DAILY_EXPRESSIONS_POOL)]

    # 按香港自然日自动推进今日专属英文面试段落 + 5 张配套双语词汇卡
    days_since_epoch = max(0, (today_date - EPOCH_DATE).days)
    interview_idx = days_since_epoch % len(INTERVIEW_BANK)
    daily_interview = INTERVIEW_BANK[interview_idx]

    FEED_PATH.parent.mkdir(parents=True, exist_ok=True)
    BANK_PATH.write_text(
        json.dumps(
            {
                "epoch_date": EPOCH_DATE.isoformat(),
                "total_questions": len(INTERVIEW_BANK),
                "total_vocab": sum(len(x["vocab"]) for x in INTERVIEW_BANK),
                "items": INTERVIEW_BANK,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    payload = {
        "generated_at_hk": now.isoformat(),
        "date_hk": today_str,
        "weekday": weekday,
        "theme": theme,
        "epoch_date": EPOCH_DATE.isoformat(),
        "auto_fetched_count": len(fetched),
        "total_pool_count": len(all_videos),
        "interview_bank_count": len(INTERVIEW_BANK),
        "recent_primary_ids": new_history,
        "today_card": {
            "date": today_str,
            "weekday": weekday,
            "theme": theme,
            "daily_interview": daily_interview,
            "interview_index": interview_idx,
            "primary_video": primary,
            "optional_videos": optionals,
            "daily_expressions": expr_group,
        },
        "videos": all_videos[:36],
    }

    FEED_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"[OK] Generated {FEED_PATH} & {BANK_PATH} for {today_str} ({theme}): "
        f"interview=#{daily_interview['day_num']} ({daily_interview['id']}), "
        f"fetched={len(fetched)}, pool={len(all_videos)}, primary={primary['video_id']}"
    )
    return payload


if __name__ == "__main__":
    build_daily_feed()
