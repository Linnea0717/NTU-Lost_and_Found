"""寄信（api.md 第 9 節）：排程 notify_tracks 寫入通知後，寄信給符合追蹤的會員。

    send_mails(track_notification_mails(rows))   # 回傳實際寄出的封數

設定 SMTP_HOST 時寄出，未設定時只寫 log（demo 以 log 與 notification 紀錄呈現）。
寄信在通知寫入並 commit 之後執行，任何寄信失敗都只寫 log、不拋出例外，不影響已寫入的通知。
"""

import logging
import smtplib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Any

from .config import get_settings

logger = logging.getLogger(__name__)

SMTP_TIMEOUT_SECONDS = 10


# @dataclass 依欄位自動產生建構子，例如 Mail(to, subject, body)；frozen=True 表示建立後不能修改
@dataclass(frozen=True)
class Mail:
    to: str
    subject: str
    body: str


def track_notification_mails(rows: Sequence[Mapping[str, Any]]) -> list[Mail]:
    """每位會員一封信，列出這次符合他追蹤的所有物品；依 rows 中第一次出現的順序。

    rows 的欄位：email、user_name、track_id、item_id、item_name、found_building_name、authority_name。
    """
    by_email: dict[str, list[Mapping[str, Any]]] = {}
    for row in rows:
        # setdefault：email 還沒有對應的 list 時先放入空 list，再把 row 加進去
        # （dict 依加入順序保存，信件順序即 rows 中第一次出現的順序）
        by_email.setdefault(row["email"], []).append(row)

    mails = []
    for email, matched in by_email.items():
        lines = [
            f"{matched[0]['user_name']} 您好：",
            "",
            "以下新登記的物品符合您的失物追蹤條件：",
            "",
        ]
        for row in matched:
            lines += [
                f"- {row['item_name']}（{row['item_id']}）",
                f"  拾獲地點：{row['found_building_name']}；保管單位：{row['authority_name']}"
                f"；符合追蹤：{row['track_id']}",
            ]
        lines += ["", "如為您遺失的物品，請攜帶身分證明至保管單位認領。", "", "臺大失物招領平台"]
        subject = f"臺大失物招領：有 {len(matched)} 件新登記的物品符合您的追蹤"
        mails.append(Mail(email, subject, "\n".join(lines)))
    return mails


def send_mails(mails: Sequence[Mail]) -> int:
    """寄出 mails，回傳成功寄出的封數；未設定 SMTP_HOST 時只寫 log，回傳 0。

    所有信共用一條 SMTP 連線。單封失敗（例如收件者被拒）略過、繼續寄下一封；
    連線或登入失敗時整批不寄。兩者都只寫 log。
    """
    if not mails:
        return 0
    settings = get_settings()
    if not settings.smtp_host:
        for mail in mails:
            logger.info("未設定 SMTP，不寄信。收件者：%s\n%s\n%s", mail.to, mail.subject, mail.body)
        return 0

    sender = settings.smtp_from or settings.smtp_user or ""
    sent = 0
    try:
        # with 區塊結束時自動送出 QUIT 並關閉連線
        with smtplib.SMTP(
            settings.smtp_host, settings.smtp_port, timeout=SMTP_TIMEOUT_SECONDS
        ) as smtp:
            if settings.smtp_starttls:
                smtp.starttls()
            if settings.smtp_user:
                smtp.login(settings.smtp_user, settings.smtp_password or "")
            for mail in mails:
                message = EmailMessage()
                message["From"] = sender
                message["To"] = mail.to
                message["Subject"] = mail.subject
                message.set_content(mail.body)
                try:
                    smtp.send_message(message)
                    sent += 1
                except smtplib.SMTPException:
                    logger.exception("寄信失敗，收件者：%s", mail.to)
    except (OSError, smtplib.SMTPException):
        # smtplib 的連線錯誤是 OSError（例如 ConnectionRefusedError、逾時）
        logger.exception("SMTP 連線失敗（%s:%d），%d 封未寄出", settings.smtp_host,
                         settings.smtp_port, len(mails) - sent)  # fmt: skip
    return sent
