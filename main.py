
import datetime
import os
import urllib.request
import urllib.error
import json
import re
from zoneinfo import ZoneInfo
from bs4 import BeautifulSoup

JST = ZoneInfo("Asia/Tokyo")

TARGET_KEYWORDS = [
    "明治安田J1",
    "U-21 Jリーグ",
    "ルヴァンカップ",
    "天皇杯"
]


def normalize_text(text):
    """空白や改行を統一する"""
    text = text.replace("\u3000", " ")
    return " ".join(text.split())


def check_today_match():

    # 必ず日本時間で日付を取得
    now = datetime.datetime.now(JST)
    today = now.date()

    year_month_str = today.strftime("%Y%m")
    url = f"https://www.frontale.co.jp/schedule/monthly.php?m={year_month_str}"

    print("================================")
    print(f"実行日時（日本時間）: {now}")
    print(f"確認対象日: {today}")
    print(f"アクセスURL: {url}")
    print("================================")

    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0",
            "Accept": "text/html"
        }
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            html = response.read().decode(
                "utf-8", errors="ignore"
            )

            print(f"Webページ取得成功: HTTP {response.status}")

    except Exception as e:
        print(f"Webページ取得失敗: {type(e).__name__}: {e}")
        raise

    soup = BeautifulSoup(html, "html.parser")

    rows = soup.find_all("tr")

    print(f"取得したテーブル行数: {len(rows)}")

    for row in rows:

        cells = row.find_all(
            ["td", "th"],
            recursive=False
        )

        if len(cells) < 3:
            continue

        # 1列目の日付を取得
        day_text = normalize_text(
            cells[0].get_text(" ", strip=True)
        )

        if not re.fullmatch(r"\d{1,2}", day_text):
            continue

        day_num = int(day_text)

        if day_num != today.day:
            continue

        # 今日の予定を取得
        schedule_text = normalize_text(
            " ".join(
                cell.get_text(" ", strip=True)
                for cell in cells[2:]
            )
        )

        print(f"今日のスケジュール: {schedule_text}")

        # 対象大会を確認
        matched_keywords = [
            keyword
            for keyword in TARGET_KEYWORDS
            if keyword in schedule_text
        ]

        if not matched_keywords:
            print("今日の予定に対象大会はありません。")
            continue

        # 試合開始時刻があることも確認
        if not re.search(r"\d{1,2}:\d{2}", schedule_text):
            print("試合開始時刻が確認できないためスキップします。")
            continue

        formatted_date = f"{today.month}月{today.day}日"

        match_info = (
            "【川崎フロンターレ 試合当日通知】\n\n"
            f"【日付】\n{formatted_date}\n\n"
            f"【試合詳細】\n{schedule_text}\n\n"
            f"【対象大会】\n{', '.join(matched_keywords)}\n\n"
            f"公式スケジュール:\n{url}"
        )

        print("本日の対象試合を検出しました！")
        print(match_info)

        return match_info

    print("本日の対象試合はありません。")
    return None


def send_line(match_body):

    access_token = os.environ.get("LINE_ACCESS_TOKEN")
    user_ids_env = os.environ.get("LINE_USER_ID")

    if not access_token:
        raise ValueError("LINE_ACCESS_TOKEN が設定されていません")

    if not user_ids_env:
        raise ValueError("LINE_USER_ID が設定されていません")

    user_ids = [
        uid.strip()
        for uid in user_ids_env.split(",")
        if uid.strip()
    ]

    if not user_ids:
        raise ValueError("送信先のLINE_USER_IDが空です")

    line_url = "https://api.line.me/v2/bot/message/push"

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {access_token}"
    }

    for user_id in user_ids:

        data = {
            "to": user_id,
            "messages": [
                {
                    "type": "text",
                    "text": match_body
                }
            ]
        }

        req = urllib.request.Request(
            line_url,
            data=json.dumps(
                data,
                ensure_ascii=False
            ).encode("utf-8"),
            headers=headers,
            method="POST"
        )

        try:
            with urllib.request.urlopen(
                req,
                timeout=30
            ) as response:

                print(
                    f"LINE送信成功: HTTP {response.status}"
                )

        except urllib.error.HTTPError as e:

            error_body = e.read().decode(
                "utf-8",
                errors="ignore"
            )

            print(f"LINE送信失敗: HTTP {e.code}")
            print(f"詳細: {error_body}")
            raise

        except Exception as e:

            print(
                f"LINE送信エラー: {type(e).__name__}: {e}"
            )
            raise


if __name__ == "__main__":

    print("川崎フロンターレ試合日程チェック開始")

    try:
        match_details = check_today_match()

        if match_details:
            send_line(match_details)
        else:
            print("通知対象の試合がないため送信しません。")

    except Exception as e:
        print(f"処理全体でエラー発生: {e}")
        raise

    print("処理終了")
