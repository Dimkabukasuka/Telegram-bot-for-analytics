import argparse
import asyncio
import json
import sys
from pathlib import Path

import psycopg

from .db import get_connection


async def create_schema(conn: psycopg.AsyncConnection, schema_sql_path: Path) -> None:
    schema_sql = schema_sql_path.read_text(encoding="utf-8")
    await conn.execute(schema_sql)


async def load_data(json_path: Path) -> None:
    with json_path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    videos = data["videos"] if isinstance(data, dict) and "videos" in data else data

    conn = await get_connection()
    async with conn.transaction():
        await create_schema(conn, Path(__file__).with_name("schema.sql"))

        for video in videos:
            await conn.execute(
                """
                INSERT INTO videos (
                    id, creator_id, video_created_at,
                    views_count, likes_count, comments_count, reports_count,
                    created_at, updated_at
                ) VALUES (
                    %s, %s, %s,
                    %s, %s, %s, %s,
                    %s, %s
                )
                ON CONFLICT (id) DO NOTHING
                """,
                (
                    video["id"],
                    video["creator_id"],
                    video["video_created_at"],
                    int(video["views_count"]),
                    int(video["likes_count"]),
                    int(video["comments_count"]),
                    int(video["reports_count"]),
                    video["created_at"],
                    video["updated_at"],
                ),
            )

            for snapshot in video.get("snapshots", []):
                await conn.execute(
                    """
                    INSERT INTO video_snapshots (
                        id,
                        video_id,
                        views_count, likes_count, comments_count, reports_count,
                        delta_views_count, delta_likes_count, delta_comments_count, delta_reports_count,
                        created_at, updated_at
                    ) VALUES (
                        %s,
                        %s,
                        %s, %s, %s, %s,
                        %s, %s, %s, %s,
                        %s, %s
                    )
                    """,
                    (
                        snapshot["id"],
                        snapshot["video_id"],
                        snapshot["views_count"],
                        snapshot["likes_count"],
                        snapshot["comments_count"],
                        snapshot["reports_count"],
                        snapshot["delta_views_count"],
                        snapshot["delta_likes_count"],
                        snapshot["delta_comments_count"],
                        snapshot["delta_reports_count"],
                        snapshot["created_at"],
                        snapshot["updated_at"],
                    ),
                )


async def main_async(json_path: str) -> None:
    await load_data(Path(json_path))


def main() -> None:
    parser = argparse.ArgumentParser(description="Load JSON data into PostgreSQL")
    parser.add_argument("json_path", help="Path to JSON file with videos data")
    args = parser.parse_args()

    # На Windows psycopg не поддерживает ProactorEventLoop, переключаемся на Selector
    if sys.platform.startswith("win"):
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

    asyncio.run(main_async(args.json_path))


if __name__ == "__main__":
    main()
