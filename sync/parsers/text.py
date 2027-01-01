"""Reduce an email to the new text its sender wrote."""

import html as entities
import re

from bs4 import BeautifulSoup

_CUTS = re.compile(
    r"^(On .{5,120}(\n.{0,120})?wrote:|_{10,}|-{3,} ?(Original|Forwarded) .*|\**CONFIDENTIALITY.*|From: .+\n(Sent|Date): )",
    re.M | re.I,
)


def clean(text: str, html: str) -> str:
    body = text if text.strip() else html
    if re.search(r"<(br|div|p|table|style|html)\b", body, re.I):
        soup = BeautifulSoup(re.sub(r"(?i)<br\s*/?>|</(p|div|li|tr|h\d)>", "\n", body), "html.parser")
        for tag in soup(["style", "script", "head"]):
            tag.decompose()
        body = soup.get_text()
    body = entities.unescape(body).replace("\xa0", " ").replace("\r", "")
    body = re.sub(r"[​-‏͏﻿]", "", body)
    cut = _CUTS.search(body)
    body = body[: cut.start()] if cut else body
    lines = [re.sub(r"[ \t]+", " ", l).strip() for l in body.split("\n") if not l.lstrip().startswith(">")]
    return re.sub(r"https?://\S+", "[link]", re.sub(r"\n{2,}", "\n", "\n".join(lines))).strip()
