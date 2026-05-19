"""YouTube Data API v3 클라이언트.

OAuth 인증, 영상 업로드, 재생목록 관리 헬퍼.
MCP 서버(server.py)에서 호출.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",
    "https://www.googleapis.com/auth/youtube.force-ssl",
]

_MCP_DIR = Path(__file__).resolve().parent


def _log(msg: str) -> None:
    print(f"[mcp-youtube-upload] {msg}", file=sys.stderr, flush=True)


def _client_secret_path() -> Path:
    override = os.environ.get("YOUTUBE_CLIENT_SECRET")
    return Path(override) if override else _MCP_DIR / "client_secret.json"


def _token_path() -> Path:
    override = os.environ.get("YOUTUBE_TOKEN_FILE")
    return Path(override) if override else _MCP_DIR / "token.json"


def get_service():
    """OAuth 인증 후 YouTube API 서비스 객체 반환.

    토큰이 없거나 만료/refresh 실패 시 브라우저 인증 플로우 진입.
    """
    token_file = _token_path()
    client_secret = _client_secret_path()

    creds: Credentials | None = None
    if token_file.exists():
        creds = Credentials.from_authorized_user_file(str(token_file), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not client_secret.exists():
                raise FileNotFoundError(
                    f"client_secret.json이 없습니다: {client_secret}\n"
                    "Google Cloud Console에서 OAuth 2.0 데스크톱 앱 클라이언트 ID를 생성해 저장하세요.\n"
                    "또는 YOUTUBE_CLIENT_SECRET 환경변수로 경로를 지정하세요."
                )
            _log("브라우저 인증 진행 중... (한 번만 필요)")
            flow = InstalledAppFlow.from_client_secrets_file(str(client_secret), SCOPES)
            creds = flow.run_local_server(port=0)

        token_file.parent.mkdir(parents=True, exist_ok=True)
        token_file.write_text(creds.to_json(), encoding="utf-8")
        _log(f"토큰 저장: {token_file}")

    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def upload_video_file(
    youtube,
    video_path: str,
    title: str,
    description: str = "",
    tags: list[str] | None = None,
    privacy: str = "unlisted",
    category_id: str = "10",
    made_for_kids: bool = False,
) -> dict[str, Any]:
    """mp4 파일을 YouTube에 업로드. resumable 업로드로 진행률을 stderr에 출력."""
    path = Path(video_path)
    if not path.exists():
        raise FileNotFoundError(f"영상 파일이 없습니다: {path}")

    body = {
        "snippet": {
            "title": title,
            "description": description,
            "tags": tags or [],
            "categoryId": category_id,
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": made_for_kids,
        },
    }

    media = MediaFileUpload(
        str(path),
        mimetype="video/mp4",
        resumable=True,
        chunksize=1024 * 1024,
    )

    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=media,
    )

    response = None
    last_progress = -1
    while response is None:
        status, response = request.next_chunk()
        if status:
            progress = int(status.progress() * 100)
            if progress != last_progress:
                _log(f"업로드 {progress}%")
                last_progress = progress

    video_id = response["id"]
    return {
        "video_id": video_id,
        "url": f"https://youtu.be/{video_id}",
    }


def list_playlists(youtube) -> dict[str, str]:
    """내 채널의 재생목록 전체 (이름 → ID). 50개 초과면 페이징."""
    result: dict[str, str] = {}
    page_token: str | None = None
    while True:
        resp = youtube.playlists().list(
            part="snippet",
            mine=True,
            maxResults=50,
            pageToken=page_token,
        ).execute()
        for item in resp.get("items", []):
            result[item["snippet"]["title"]] = item["id"]
        page_token = resp.get("nextPageToken")
        if not page_token:
            break
    return result


def get_or_create_playlist(
    youtube,
    name: str,
    privacy: str = "public",
    cache: dict[str, str] | None = None,
) -> str:
    """이름으로 재생목록 ID 조회. 없으면 생성."""
    if cache is None:
        cache = list_playlists(youtube)
    if name in cache:
        return cache[name]

    body = {
        "snippet": {
            "title": name,
            "description": f"{name}",
        },
        "status": {"privacyStatus": privacy},
    }
    resp = youtube.playlists().insert(part="snippet,status", body=body).execute()
    playlist_id = resp["id"]
    cache[name] = playlist_id
    _log(f"재생목록 생성: {name} ({privacy}) → {playlist_id}")
    return playlist_id


def add_video_to_playlist(youtube, playlist_id: str, video_id: str) -> None:
    body = {
        "snippet": {
            "playlistId": playlist_id,
            "resourceId": {
                "kind": "youtube#video",
                "videoId": video_id,
            },
        },
    }
    youtube.playlistItems().insert(part="snippet", body=body).execute()


def http_error_message(e: HttpError) -> str:
    try:
        return f"YouTube API {e.resp.status}: {e._get_reason()}"
    except Exception:
        return str(e)
