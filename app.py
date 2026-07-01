import os
import re
import time
import urllib.parse

import requests
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)

INSTAGRAM_SESSION_ID = os.environ.get("INSTAGRAM_SESSION_ID", "").strip()

EXCLUDE_USERNAMES = {
    "p", "reel", "reels", "tv", "stories", "explore", "direct",
    "accounts", "api", "graphql", "static", "web", "developer",
    "about", "help", "blog", "press", "jobs", "legal", "terms",
    "privacy", "directory", "emails", "advertising", "business",
    "creator", "shopping",
}


def extract_username(url: str) -> str | None:
    if not isinstance(url, str) or not url.strip():
        return None
    url = url.strip()
    parsed = urllib.parse.urlparse(url)
    path = parsed.path.strip("/")
    if not path:
        return None
    username = path.split("/")[0]
    username = re.sub(r"[^A-Za-z0-9_.]", "", username)
    if not username or username in EXCLUDE_USERNAMES:
        return None
    return username


def get_session() -> requests.Session:
    session = requests.Session()
    session.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (Linux; Android 10; K) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/125.0.0.0 Mobile Safari/537.36"
        ),
        "Accept": "application/json",
        "X-IG-App-ID": "936619743392459",
        "Referer": "https://www.instagram.com/",
        "Origin": "https://www.instagram.com",
    })
    if INSTAGRAM_SESSION_ID:
        session.cookies.set("sessionid", INSTAGRAM_SESSION_ID, domain=".instagram.com")
    return session


def _fetch_with_session(username: str, session: requests.Session, timeout: int = 30) -> tuple[int, dict]:
    url = "https://i.instagram.com/api/v1/users/web_profile_info/"
    try:
        resp = session.get(url, params={"username": username}, timeout=timeout)
        if resp.status_code != 200:
            return resp.status_code, {"error": f"HTTP {resp.status_code}: {resp.text[:200]}"}
        try:
            return 200, resp.json()
        except Exception as e:
            return 200, {"error": f"Invalid JSON: {e}"}
    except requests.exceptions.Timeout:
        return 408, {"error": "Request timed out (Instagram is blocking this IP)"}
    except Exception as e:
        return 500, {"error": f"Request failed: {e}"}


def get_profile_info(username: str, session: requests.Session) -> dict:
    try:
        status, data = _fetch_with_session(username, session)

        # If blocked/rate-limited, try with a different mobile User-Agent
        if status in (401, 403, 429) or data.get("status") == "fail":
            alt_session = requests.Session()
            alt_session.headers.update({
                "User-Agent": (
                    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5_1 like Mac OS X) "
                    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4.1 "
                    "Mobile/15E148 Safari/604.1"
                ),
                "Accept": "application/json",
                "X-IG-App-ID": "936619743392459",
                "Referer": "https://www.instagram.com/",
                "Origin": "https://www.instagram.com",
            })
            time.sleep(0.5)
            status, data = _fetch_with_session(username, alt_session)

        if status != 200 or data.get("status") == "fail":
            error_msg = data.get("message") or data.get("error") or f"HTTP {status}"
            if not INSTAGRAM_SESSION_ID and (status in (401, 403, 429, 408) or "timed out" in error_msg.lower()):
                error_msg += " | Try adding INSTAGRAM_SESSION_ID (see instructions)"
            return {
                "username": username,
                "full_name": "Error",
                "followers": "Error",
                "error": error_msg,
            }

        user = data.get("data", {}).get("user", {})
        if user is None:
            return {
                "username": username,
                "full_name": "Error",
                "followers": "Error",
                "error": "Profile not found or private",
            }
        return {
            "username": username,
            "full_name": user.get("full_name", ""),
            "followers": user.get("edge_followed_by", {}).get("count", "Error"),
            "error": None,
        }
    except Exception as e:
        return {
            "username": username,
            "full_name": "Error",
            "followers": "Error",
            "error": str(e),
        }


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/debug")
def api_debug():
    url = request.args.get("url", "").strip()
    if not url:
        return jsonify({"error": "No URL provided"}), 400
    username = extract_username(url)
    if username is None:
        return jsonify({"error": "Could not extract username from URL"}), 400
    session = get_session()
    status, data = _fetch_with_session(username, session, timeout=30)
    return jsonify({
        "username": username,
        "status": status,
        "has_session_id": bool(INSTAGRAM_SESSION_ID),
        "response": data,
    })


@app.route("/api/profile")
def api_profile():
    url = request.args.get("url", "").strip()
    if not url:
        return jsonify({"error": "No URL provided"}), 400

    username = extract_username(url)
    if username is None:
        return jsonify({
            "username": "Error",
            "full_name": "Error",
            "followers": "Error",
            "error": "Could not extract username from URL",
        })

    session = get_session()
    info = get_profile_info(username, session)
    return jsonify(info)


if __name__ == "__main__":
    import os
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)
