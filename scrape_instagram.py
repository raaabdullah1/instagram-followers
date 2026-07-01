import re
import time
import urllib.parse
from pathlib import Path

import pandas as pd
import requests

INPUT_PATH = Path("/Volumes/Personal/insta-followers/ugc.xlsx")
OUTPUT_PATH = Path("/Volumes/Personal/insta-followers/instagram_results.xlsx")
DELAY_SECONDS = 3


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
    if not username or username in (
        "p", "reel", "reels", "tv", "stories", "explore", "direct",
        "accounts", "api", "graphql", "static", "web", "developer",
        "about", "help", "blog", "press", "jobs", "legal", "terms",
        "privacy", "directory", "emails", "advertising", "business",
        "creator", "shopping",
    ):
        return None
    return username


def get_profile_info(username: str, session: requests.Session):
    url = "https://i.instagram.com/api/v1/users/web_profile_info/"
    try:
        resp = session.get(url, params={"username": username}, timeout=20)
        resp.raise_for_status()
        data = resp.json()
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


def main():
    df = pd.read_excel(INPUT_PATH)
    url_col = None
    for col in df.columns:
        if col.lower() in {"url", "links", "link", "urls"}:
            url_col = col
            break
    if url_col is None:
        raise ValueError(f"No URL column found in {INPUT_PATH}. Columns: {df.columns.tolist()}")

    session = requests.Session()
    session.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (iPhone; CPU iPhone OS 14_6 like Mac OS X) "
            "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/14.0 "
            "Mobile/15E148 Safari/604.1"
        ),
        "Accept": "application/json",
        "X-IG-App-ID": "936619743392459",
        "Referer": "https://www.instagram.com/",
    })

    results = []
    for idx, raw_url in enumerate(df[url_col], start=1):
        username = extract_username(raw_url)
        print(f"[{idx}/{len(df)}] {raw_url} -> username={username}")
        if username is None:
            results.append({
                "Username": "Error",
                "Full Name": "Error",
                "Followers": "Error",
                "Original URL": raw_url,
            })
            continue
        info = get_profile_info(username, session)
        results.append({
            "Username": info["username"],
            "Full Name": info["full_name"],
            "Followers": info["followers"],
            "Original URL": raw_url,
        })
        if info["error"]:
            print(f"  Failed: {info['error']}")
        else:
            print(f"  OK: {info['full_name']} | {info['followers']} followers")
        if idx < len(df):
            time.sleep(DELAY_SECONDS)

    out_df = pd.DataFrame(results)
    out_df.to_excel(OUTPUT_PATH, index=False)
    print(f"Saved results to {OUTPUT_PATH}")
    success = (out_df["Followers"] != "Error").sum()
    print(f"Success: {success}/{len(out_df)} profiles")


if __name__ == "__main__":
    main()
