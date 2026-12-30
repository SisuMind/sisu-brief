"""Portable RSS editions and opt-in, single-recipient SMTP delivery."""

import html
import smtplib
import ssl
import xml.etree.ElementTree as ET
from datetime import datetime
from email.message import EmailMessage
from email.utils import format_datetime

HOME = "https://sisumind.org/sisu-brief/"


def entries(report, lang, minimum=0):
    stories = report.get("digest", {}).get("stories", [])
    rows = list(stories)
    if not minimum:
        covered = {ref["url"] for story in stories for ref in story["references"]}
        rows.extend(
            item
            for item in report["items"]
            if not any(ref["url"] in covered for ref in item["references"])
        )
    for story in sorted(rows, key=lambda s: s["published_utc"], reverse=True):
        if "text" not in story:
            yield (
                story["references"][0]["source"] + " · " + story["published_utc"],
                "",
                story,
            )
            continue
        if story["score"] < minimum:
            continue
        copy = story["text"].get(lang, story["text"]["en"])
        label = {"zh": "AI 摘要", "en": "AI summary", "fi": "Tekoälytiivistelmä"}[lang]
        sources = [
            ref["source"]
            + (" · CC BY 4.0 " + ref["license"] if ref.get("license") else "")
            for ref in story["references"]
        ]
        body = f"{label} · {copy['summary']}\n" + " / ".join(sources)
        yield (copy.get("title") or copy["summary"], body, story)


def rss(report, lang):
    root = ET.Element("rss", version="2.0")
    channel = ET.SubElement(root, "channel")
    ET.SubElement(channel, "title").text = "Sisu Brief · " + report["title"]
    ET.SubElement(channel, "language").text = lang
    ET.SubElement(channel, "link").text = HOME
    ET.SubElement(channel, "description").text = (
        report["title"] + " · " + report["end_utc"]
    )
    for title, body, story in entries(report, lang):
        item = ET.SubElement(channel, "item")
        url = story["references"][0]["url"]
        ET.SubElement(item, "guid", isPermaLink="false").text = (
            url + "#" + story["published_utc"]
        )
        ET.SubElement(item, "title").text = title
        ET.SubElement(item, "link").text = url
        ET.SubElement(item, "description").text = html.escape(body)
        ET.SubElement(item, "pubDate").text = format_datetime(
            datetime.fromisoformat(story["published_utc"])
        )
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def compose(reports, env):
    channels = env.get("MAIL_CHANNELS", "").split(",")
    languages = (env.get("MAIL_LANGUAGES") or "zh,en").split(",")
    minimum = int(env.get("MAIL_MIN_SCORE") or "0")
    if not 0 <= minimum <= 100 or not set(languages) <= {"zh", "en", "fi"}:
        raise ValueError("Check mail preferences")
    sections = []
    for report in reports:
        if channels != [""] and report["channel"] not in channels:
            continue
        for lang in languages:
            if lang not in report["languages"]:
                continue
            rows = [
                f"{title}\n{analysis}\n{story['references'][0]['url']}"
                for title, analysis, story in entries(report, lang, minimum)
            ]
            if rows:
                sections.append(
                    report["title"] + " · " + lang + "\n\n" + "\n\n".join(rows[:6])
                )
            if not report.get("digest", {}).get("stories"):
                break
    if not sections:
        return None
    msg = EmailMessage()
    msg["From"] = env["MAIL_FROM"]
    msg["To"] = env["MAIL_TO"]
    if len(msg["To"].addresses) != 1 or len(msg["From"].addresses) != 1:
        raise ValueError("One address only")
    msg["Subject"] = "Sisu Brief · " + reports[0]["end_utc"] + " UTC cutoff"
    msg.set_content("\n\n".join(sections) + "\n\n" + HOME)
    return msg


def deliver(reports, env):
    message = compose(reports, env)
    if message is None:
        return
    with smtplib.SMTP_SSL(
        env["SMTP_HOST"], 465, context=ssl.create_default_context(), timeout=30
    ) as smtp:
        smtp.login(env["SMTP_USER"], env["SMTP_PASSWORD"])
        smtp.send_message(message)
