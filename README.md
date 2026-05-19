# mcp_youtube_upload

YouTube Data API v3로 mp4 영상을 채널에 업로드하는 **MCP (Model Context Protocol) 서버**.

업로드 + 재생목록 추가/생성을 도구로 노출합니다. 디렉토리 스캔이나 스크립트 파싱 같은 도메인 로직은 포함하지 않습니다 (그건 호출 측 - Claude 또는 별도 자동화 스크립트 - 가 결정).

---

## 기능

- `upload_video` — mp4 1개 업로드 (resumable). 옵션으로 재생목록에 자동 추가/생성.
- `list_my_playlists` — 내 채널 재생목록 (이름 → ID) 조회.
- `add_to_playlist` — 이미 업로드된 영상을 재생목록에 추가 (없으면 생성).

---

## 요구사항

- Python 3.10+
- Google Cloud Console에서 발급한 **OAuth 2.0 데스크톱 앱 클라이언트 ID** (`client_secret.json`)

---

## 설치

```powershell
cd c:\onethelab\project\mcp_youtube_upload
pip install -r requirements.txt
```

---

## OAuth 설정

### 1. client_secret.json 발급

1. https://console.cloud.google.com 접속
2. 프로젝트 생성 또는 선택
3. **API 및 서비스 → 라이브러리** → `YouTube Data API v3` 활성화
4. **API 및 서비스 → 사용자 인증 정보** → "OAuth 2.0 클라이언트 ID 생성"
   - 애플리케이션 유형: **데스크톱 앱**
5. JSON 다운로드 → `c:\onethelab\project\mcp_youtube_upload\client_secret.json`로 저장

> 이미 `94_youtube_uploader/client_secret.json`이 있다면 **그대로 복사**해서 써도 됨. 또는 아래의 환경변수로 경로를 가리키면 재인증 없이 공유 가능.

### 2. 최초 인증

MCP 서버를 통해 첫 호출이 일어나면 자동으로 브라우저가 열리며 Google 계정 인증이 진행됩니다. 성공하면 `token.json`이 같은 폴더에 저장되고 이후 호출은 자동 갱신됩니다.

### 환경변수로 경로 오버라이드 (선택)

| 환경변수 | 기본값 |
|---|---|
| `YOUTUBE_CLIENT_SECRET` | `<server.py 폴더>/client_secret.json` |
| `YOUTUBE_TOKEN_FILE` | `<server.py 폴더>/token.json` |

---

## MCP 등록

### 방법 1. Claude Code CLI

```powershell
claude mcp add youtube-upload -- python "c:\onethelab\project\mcp_youtube_upload\server.py"
```

기존 인증 파일을 재사용하려면:
```powershell
claude mcp add youtube-upload `
  -e YOUTUBE_CLIENT_SECRET="c:\onethelab\AI_automation\music_gen\94_youtube_uploader\client_secret.json" `
  -e YOUTUBE_TOKEN_FILE="c:\onethelab\AI_automation\music_gen\94_youtube_uploader\token.json" `
  -- python "c:\onethelab\project\mcp_youtube_upload\server.py"
```

확인 / 삭제:
```powershell
claude mcp list
claude mcp remove youtube-upload
```

### 방법 2. 프로젝트 `.mcp.json`

```json
{
  "mcpServers": {
    "youtube-upload": {
      "command": "python",
      "args": ["c:\\onethelab\\project\\mcp_youtube_upload\\server.py"]
    }
  }
}
```

### 방법 3. Claude Desktop

`%APPDATA%\Claude\claude_desktop_config.json`:
```json
{
  "mcpServers": {
    "youtube-upload": {
      "command": "python",
      "args": ["c:\\onethelab\\project\\mcp_youtube_upload\\server.py"]
    }
  }
}
```
저장 후 Claude Desktop 재시작.

---

## Tool 사용법

### `upload_video`

| 파라미터 | 타입 | 기본값 | 설명 |
|---|---|---|---|
| `video_path` | str | — | 업로드할 mp4 절대 경로 |
| `title` | str | — | 영상 제목 |
| `description` | str | `""` | 영상 설명 |
| `tags` | list[str] | `[]` | 태그 |
| `privacy` | str | `"unlisted"` | `public` / `unlisted` / `private` |
| `category_id` | str | `"10"` | YouTube 카테고리 (10=Music, 22=People&Blogs, 등) |
| `playlist` | str? | `None` | 지정 시 재생목록에 추가 (없으면 생성) |
| `playlist_privacy` | str | `"public"` | 재생목록 새로 만들 때만 적용 |
| `made_for_kids` | bool | `False` | 어린이용 영상 여부 |

**반환값**:
- 성공: `{"status":"success","video_id":"...","url":"https://youtu.be/...","playlist_id":"..."?}`
- 실패: `{"status":"error","message":"..."}`

**예시 (Claude에서 자연어로):**
> "c:\onethelab\AI_automation\music_gen\07_Video\05_Gangnam_Lovers_Fight_v1.mp4 를 'Gangnam Lovers Fight V1' 제목으로 미공개 업로드하고 AiDeer Ready 재생목록에 넣어줘"

### `list_my_playlists`

반환: `{"status":"success","playlists":{"AiDeer Ready":"PL...","Baby Lullaby":"PL...", ...}}`

### `add_to_playlist`

| 파라미터 | 타입 | 기본값 | 설명 |
|---|---|---|---|
| `video_id` | str | — | YouTube 영상 ID |
| `playlist_name` | str | — | 추가할 재생목록 이름 (없으면 생성) |
| `privacy` | str | `"public"` | 재생목록 새로 만들 때만 적용 |

---

## 트러블슈팅

**`client_secret.json이 없습니다`**
- Google Cloud Console에서 OAuth 2.0 데스크톱 앱 클라이언트 ID 발급 → 같은 폴더에 저장
- 또는 `YOUTUBE_CLIENT_SECRET` 환경변수로 경로 지정

**`access_denied` / 인증 화면에서 막힘**
- Google Cloud Console → OAuth 동의 화면 → **테스트 사용자**에 본인 Gmail 추가
- 또는 동의 화면을 "프로덕션" 상태로 게시

**`quotaExceeded` 또는 일일 업로드 한도**
- YouTube Data API 기본 할당량은 일 10,000 units. 업로드 1건 ≈ 1,600 units (영상 길이/처리 무관).
- Google Cloud Console에서 quota 증액 신청 가능.

**MCP 서버가 Claude에 표시되지 않음**
- `claude mcp list`로 등록 확인
- Claude Code/Desktop 재시작
- `python "c:\onethelab\project\mcp_youtube_upload\server.py"`를 터미널에서 직접 실행해 임포트 오류가 없는지 확인

---

## 파일 구성

```
mcp_youtube_upload/
├── server.py            # MCP 서버 (FastMCP 도구 3개)
├── youtube_client.py    # OAuth + 업로드/재생목록 헬퍼
├── client_secret.json   # (사용자가 발급해 저장)
├── token.json           # (최초 인증 시 자동 생성, .gitignore 대상)
├── requirements.txt
├── README.md
└── goal.md
```
