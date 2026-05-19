"""YouTube Upload MCP 서버.

Claude Code 등 MCP 클라이언트에서 호출 가능한 도구:
    upload_video(video_path, title, ...) → 영상 업로드 (+ 선택적 재생목록 추가)
    list_my_playlists()                  → 내 채널 재생목록 (이름 → ID)
    add_to_playlist(video_id, playlist_name, privacy?)
                                         → 기존 영상을 재생목록에 추가

OAuth 인증 파일:
    기본 경로 = 본 server.py와 같은 폴더의 client_secret.json / token.json
    환경변수 YOUTUBE_CLIENT_SECRET, YOUTUBE_TOKEN_FILE로 오버라이드 가능
"""

from __future__ import annotations

import logging
import sys

from googleapiclient.errors import HttpError
from mcp.server.fastmcp import FastMCP

from youtube_client import (
    add_video_to_playlist,
    get_or_create_playlist,
    get_service,
    http_error_message,
    list_playlists,
    upload_video_file,
)

# stdio stdout 보호: 3rd-party 로그는 stderr WARNING+ 만
logging.basicConfig(level=logging.WARNING, stream=sys.stderr)
for noisy in ("googleapiclient", "google_auth_oauthlib", "google.auth", "httpx", "urllib3"):
    logging.getLogger(noisy).setLevel(logging.WARNING)

mcp = FastMCP("youtube-upload")


@mcp.tool()
def upload_video(
    video_path: str,
    title: str,
    description: str = "",
    tags: list[str] | None = None,
    privacy: str = "unlisted",
    category_id: str = "10",
    playlist: str | None = None,
    playlist_privacy: str = "public",
    made_for_kids: bool = False,
) -> dict:
    """mp4 파일을 YouTube에 업로드한다.

    Args:
        video_path: 업로드할 mp4 파일의 절대 경로.
        title: 영상 제목.
        description: 영상 설명. 기본 빈 문자열.
        tags: 태그 리스트. 기본 없음.
        privacy: "public" | "unlisted" | "private". 기본 "unlisted".
        category_id: YouTube 카테고리 ID. 기본 "10" (Music).
        playlist: 추가할 재생목록 이름. 지정 시 없으면 생성.
        playlist_privacy: 재생목록 새로 생성 시 공개 설정. 기본 "public".
        made_for_kids: 어린이용 영상 여부. 기본 False.

    Returns:
        성공: {"status":"success","video_id":..,"url":..,"playlist_id":..?}
        실패: {"status":"error","message":..}
    """
    try:
        youtube = get_service()
        result = upload_video_file(
            youtube,
            video_path=video_path,
            title=title,
            description=description,
            tags=tags or [],
            privacy=privacy,
            category_id=category_id,
            made_for_kids=made_for_kids,
        )

        if playlist:
            playlist_id = get_or_create_playlist(youtube, playlist, playlist_privacy)
            add_video_to_playlist(youtube, playlist_id, result["video_id"])
            result["playlist_id"] = playlist_id
            result["playlist"] = playlist

        result["status"] = "success"
        return result
    except HttpError as e:
        return {"status": "error", "message": http_error_message(e)}
    except FileNotFoundError as e:
        return {"status": "error", "message": str(e)}
    except Exception as e:
        return {"status": "error", "message": f"{type(e).__name__}: {e}"}


@mcp.tool()
def list_my_playlists() -> dict:
    """내 채널의 재생목록 전체를 반환한다.

    Returns:
        성공: {"status":"success","playlists":{이름: ID, ...}}
        실패: {"status":"error","message":..}
    """
    try:
        youtube = get_service()
        return {"status": "success", "playlists": list_playlists(youtube)}
    except HttpError as e:
        return {"status": "error", "message": http_error_message(e)}
    except Exception as e:
        return {"status": "error", "message": f"{type(e).__name__}: {e}"}


@mcp.tool()
def add_to_playlist(
    video_id: str,
    playlist_name: str,
    privacy: str = "public",
) -> dict:
    """이미 업로드된 영상을 재생목록에 추가한다. 재생목록이 없으면 생성.

    Args:
        video_id: YouTube 영상 ID (youtu.be/<ID>의 ID 부분).
        playlist_name: 추가할 재생목록 이름.
        privacy: 재생목록을 새로 만들 때 공개 설정. 기본 "public".

    Returns:
        성공: {"status":"success","video_id":..,"playlist":..,"playlist_id":..}
        실패: {"status":"error","message":..}
    """
    try:
        youtube = get_service()
        playlist_id = get_or_create_playlist(youtube, playlist_name, privacy)
        add_video_to_playlist(youtube, playlist_id, video_id)
        return {
            "status": "success",
            "video_id": video_id,
            "playlist": playlist_name,
            "playlist_id": playlist_id,
        }
    except HttpError as e:
        return {"status": "error", "message": http_error_message(e)}
    except Exception as e:
        return {"status": "error", "message": f"{type(e).__name__}: {e}"}


def main() -> None:
    print("[mcp-youtube-upload] starting on stdio...", file=sys.stderr, flush=True)
    try:
        mcp.run()
    except Exception as e:
        print(f"[mcp-youtube-upload] error: {e}", file=sys.stderr, flush=True)
        raise


if __name__ == "__main__":
    main()
