import os
from google_auth_oauthlib.flow import Flow
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

os.environ.setdefault("OAUTHLIB_RELAX_TOKEN_SCOPE", "1")
SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.readonly"]
TOKEN_URI = "https://oauth2.googleapis.com/token"


def credentials_configured() -> bool:
    return bool(os.environ.get("YOUTUBE_CLIENT_ID") and os.environ.get("YOUTUBE_CLIENT_SECRET"))


def _flow(redirect_uri: str, code_verifier: str = None) -> Flow:
    config = {"web": {"client_id": os.environ["YOUTUBE_CLIENT_ID"], "client_secret": os.environ["YOUTUBE_CLIENT_SECRET"],
                      "auth_uri": "https://accounts.google.com/o/oauth2/auth", "token_uri": TOKEN_URI}}
    return Flow.from_client_config(config, scopes=SCOPES, redirect_uri=redirect_uri, code_verifier=code_verifier)


def authorization_url(redirect_uri: str, state: str) -> tuple:
    flow = _flow(redirect_uri)
    url, _ = flow.authorization_url(access_type="offline", prompt="consent", include_granted_scopes="true", state=state)
    return url, flow.code_verifier


def exchange_code(redirect_uri: str, code: str, code_verifier: str) -> dict:
    flow = _flow(redirect_uri, code_verifier)
    flow.fetch_token(code=code)
    creds = flow.credentials
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
    items = yt.channels().list(part="snippet", mine=True).execute().get("items", [])
    channel = items[0] if items else {}
    return {"refresh_token": creds.refresh_token, "channel_id": channel.get("id"),
            "channel_title": channel.get("snippet", {}).get("title")}


def upload_video(refresh_token: str, file_path: str, title: str, description: str, tags: list) -> str:
    creds = Credentials(token=None, refresh_token=refresh_token, token_uri=TOKEN_URI, scopes=SCOPES,
                        client_id=os.environ["YOUTUBE_CLIENT_ID"], client_secret=os.environ["YOUTUBE_CLIENT_SECRET"])
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
    body = {"snippet": {"title": title[:100], "description": description[:4900], "tags": tags[:15], "categoryId": "25"},
            "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False}}
    req = yt.videos().insert(part="snippet,status", body=body,
                             media_body=MediaFileUpload(file_path, mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True))
    response = None
    while response is None:
        _, response = req.next_chunk()
    return response["id"]
